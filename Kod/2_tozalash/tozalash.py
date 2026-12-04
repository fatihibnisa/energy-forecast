"""2-bosqich. Ma'lumotlarni tozalash, birlashtirish va o'qitishga tayyorlash.

Qadamlar:
  1) "?" -> NaN, daqiqalik ma'lumotni soatlikka agregatsiya qilish
  2) qisqa bo'shliqlarni (<= 6 soat) interpolyatsiya, uzun bo'shliqlarni chiqarib tashlash
  3) ob-havo va kalendar (Fransiya bayramlari) belgilari bilan birlashtirish
  4) lag va sirpanuvchi oyna belgilari, 1 soat / 1 kun / 1 hafta keyingi maqsadlar
  5) vaqt bo'yicha train / validation / test ga ajratish
  6) normalizatsiya (StandardScaler faqat train qismida o'rganiladi)
Ishga tushirish (Kod papkasidan):  python 2_tozalash/tozalash.py
"""
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import holidays
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.preprocessing import StandardScaler

from config import (AMBER, BLUE, HORIZONS, MODELS, NAVY, PEAK_Q, PICTURES, PROCESSED,
                    RAW_TXT, RESULTS, STEEL, TRAIN_END, VAL_END, WEATHER_JSON, WINDOW)

OUT = PICTURES / "2_Tozalash"
OUT.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")

# maqsad vaqti uchun beriladigan belgilar (ob-havo prognozi va kalendar oldindan ma'lum deb olinadi)
COVARIATES = ["temp", "humidity", "precip", "wind", "weekend", "holiday",
              "hour_sin", "hour_cos", "dow_sin", "dow_cos", "doy_sin", "doy_cos"]
LAGS = [0, 1, 2, 3, 5, 11, 23, 24, 47, 48, 71, 72, 167]


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / name, dpi=130)
    plt.close()


def to_hourly(df):
    power = df["Global_active_power"].resample("h")
    hourly = pd.DataFrame({"y": power.mean().where(power.count() >= 30)})   # kamida 30 daqiqa bo'lsa
    hourly["voltage"] = df["Voltage"].resample("h").mean()
    for col, name in [("Sub_metering_1", "sub_kitchen"), ("Sub_metering_2", "sub_laundry"),
                      ("Sub_metering_3", "sub_heater")]:
        hourly[name] = df[col].resample("h").mean()
    return hourly


def add_weather_calendar(hourly):
    weather = pd.DataFrame(json.load(open(WEATHER_JSON))["hourly"])
    weather["time"] = pd.to_datetime(weather["time"])
    weather = weather.set_index("time")
    weather.columns = ["temp", "humidity", "precip", "wind"]
    hourly = hourly.join(weather, how="left")

    fr_holidays = holidays.country_holidays("FR", years=range(2006, 2011))
    idx = hourly.index
    hourly["hour"] = idx.hour
    hourly["dow"] = idx.day_of_week
    hourly["month"] = idx.month
    hourly["weekend"] = (hourly["dow"] >= 5).astype(int)
    hourly["holiday"] = [int(d in fr_holidays) for d in idx.date]
    # davriy belgilarni sin/cos bilan kodlash: 23-soat va 0-soat bir-biriga yaqin bo'ladi
    hourly["hour_sin"] = np.sin(2 * np.pi * hourly["hour"] / 24)
    hourly["hour_cos"] = np.cos(2 * np.pi * hourly["hour"] / 24)
    hourly["dow_sin"] = np.sin(2 * np.pi * hourly["dow"] / 7)
    hourly["dow_cos"] = np.cos(2 * np.pi * hourly["dow"] / 7)
    hourly["doy_sin"] = np.sin(2 * np.pi * idx.day_of_year / 365.25)
    hourly["doy_cos"] = np.cos(2 * np.pi * idx.day_of_year / 365.25)
    return hourly


def build_table(hourly):
    """Har bir t soat uchun: o'tmish belgilari + maqsad vaqtidagi ob-havo/kalendar + 3 ta maqsad."""
    y = hourly["y"]
    feats = {f"lag{l}": y.shift(l) for l in LAGS}
    for w in (24, 168):
        feats[f"mean{w}"] = y.rolling(w).mean()
        feats[f"std{w}"] = y.rolling(w).std()
    feats["max24"] = y.rolling(24).max()
    table = pd.DataFrame(feats, index=hourly.index)

    parts = [table]
    for h in HORIZONS:
        future = hourly[COVARIATES].shift(-h)
        future.columns = [f"{c}_h{h}" for c in COVARIATES]
        parts.append(future)
    table = pd.concat(parts, axis=1)
    for h in HORIZONS:
        table[f"y_h{h}"] = y.shift(-h)

    # faqat to'liq oynasi va barcha maqsadlari bor qatorlar qoldiriladi
    full_window = y.notna().rolling(WINDOW).sum() == WINDOW
    return table[full_window & table.notna().all(axis=1)]


def main():
    df = pd.read_csv(RAW_TXT, sep=";", na_values="?", low_memory=False)
    df["ts"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
    df = df.set_index("ts").drop(columns=["Date", "Time"])
    nan_minutes = int(df["Global_active_power"].isna().sum())
    print("Daqiqalik qatorlar:", len(df), " NaN:", nan_minutes)

    hourly = to_hourly(df)
    nan_hours_before = int(hourly["y"].isna().sum())
    hourly["y"] = hourly["y"].interpolate(limit=6, limit_area="inside")
    nan_hours_after = int(hourly["y"].isna().sum())
    print(f"Soatlik qatorlar: {len(hourly)}, NaN soatlar: {nan_hours_before} -> interpolyatsiyadan keyin {nan_hours_after}")

    hourly = add_weather_calendar(hourly)
    hourly.to_csv(PROCESSED / "hourly.csv")

    table = build_table(hourly)
    train = table[table.index <= TRAIN_END]
    val = table[(table.index > TRAIN_END) & (table.index <= VAL_END)]
    test = table[table.index > VAL_END]
    print(f"Jadval: {table.shape}  train: {len(train)}  validation: {len(val)}  test: {len(test)}")

    targets = [f"y_h{h}" for h in HORIZONS]
    features = [c for c in table.columns if c not in targets]
    scaler = StandardScaler().fit(train[features])
    for name, part in [("train", train), ("val", val), ("test", test)]:
        scaled = pd.DataFrame(scaler.transform(part[features]), index=part.index, columns=features)
        scaled[targets] = part[targets]
        scaled.to_csv(PROCESSED / f"{name}.csv")
    joblib.dump({"scaler": scaler, "features": features}, MODELS / "scaler.joblib")

    peak = float(train["lag0"].quantile(PEAK_Q))
    print(f"Cho'qqi yuklama chegarasi (train, {int(PEAK_Q * 100)}-persentil): {peak:.3f} kW")

    info = {
        "nan_minutes": nan_minutes, "hours_total": int(len(hourly)),
        "nan_hours_before": nan_hours_before, "nan_hours_after": nan_hours_after,
        "rows_table": int(len(table)), "n_features": len(features),
        "train": int(len(train)), "val": int(len(val)), "test": int(len(test)),
        "train_period": [str(train.index[0]), str(train.index[-1])],
        "val_period": [str(val.index[0]), str(val.index[-1])],
        "test_period": [str(test.index[0]), str(test.index[-1])],
        "peak_kw": round(peak, 3),
    }
    with open(RESULTS / "cleaning_info.json", "w") as f:
        json.dump(info, f, indent=2)

    # ---- grafiklar ----
    pd.DataFrame({"Interpolyatsiyadan oldin": [nan_hours_before],
                  "Interpolyatsiyadan keyin": [nan_hours_after]}, index=["NaN soatlar"]
                 ).plot.bar(color=[NAVY, AMBER], rot=0, figsize=(6, 4))
    plt.title("Soatlik qatordagi bo'sh qiymatlar")
    save("01_nan_oldin_keyin.png")

    week = hourly.loc["2007-04-28":"2007-05-05", "y"]
    raw_week = df["Global_active_power"].resample("h").mean().loc[week.index]
    plt.figure(figsize=(12, 4))
    plt.plot(week.index, week, color=AMBER, lw=2, label="Tozalangan (interpolyatsiya bilan)")
    plt.plot(raw_week.index, raw_week, color=NAVY, lw=1.2, label="Xom soatlik qator")
    plt.title("Bo'shliqni interpolyatsiya qilish misoli (2007-yil aprel-may)")
    plt.ylabel("kW")
    plt.legend()
    save("02_interpolyatsiya.png")

    fig, ax = plt.subplots(2, 2, figsize=(12, 6.5))
    for i, col in enumerate(["lag0", "temp_h24"]):
        sns.histplot(train[col], bins=40, color=STEEL, ax=ax[0, i])
        ax[0, i].set_title(f"{col}: normalizatsiyadan oldin")
        sns.histplot(scaler.transform(train[features])[:, features.index(col)], bins=40, color=BLUE, ax=ax[1, i])
        ax[1, i].set_title(f"{col}: StandardScaler dan keyin")
    save("03_normalizatsiya.png")

    plt.figure(figsize=(12, 3.5))
    daily = hourly["y"].resample("D").mean()
    plt.plot(daily.index, daily, color="#9DB4CC", lw=0.8)
    for part, color, label in [(train, BLUE, "O'qitish"), (val, AMBER, "Validatsiya"), (test, "#2A9D8F", "Test")]:
        plt.axvspan(part.index[0], part.index[-1], color=color, alpha=0.18, label=label)
    plt.title("Ma'lumotlarni vaqt bo'yicha ajratish")
    plt.ylabel("O'rtacha kW")
    plt.legend(loc="upper right")
    save("04_train_val_test.png")


if __name__ == "__main__":
    main()
