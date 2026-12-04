"""1-bosqich. Datasetni yuklab olish, o'qish va dastlabki tahlil.

Elektr iste'moli: UCI "Individual household electric power consumption" (daqiqalik, 2006-2010).
Ob-havo: Open-Meteo arxivi (soatlik, shu uy joylashgan Sceaux shahri uchun).
Ishga tushirish (Kod papkasidan):  python 1_dataset/dataset_tahlil.py
"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from config import (AMBER, BLUE, NAVY, PICTURES, RAW_TXT, RAW_ZIP, RESULTS, STEEL,
                    UCI_URL, WEATHER_JSON, WEATHER_URL)

OUT = PICTURES / "1_Dataset"
OUT.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")
DAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]


def download():
    if not RAW_ZIP.exists():
        print("Yuklanmoqda:", UCI_URL)
        urllib.request.urlretrieve(UCI_URL, RAW_ZIP)
    if not RAW_TXT.exists():
        with zipfile.ZipFile(RAW_ZIP) as z:
            z.extract(RAW_TXT.name, RAW_TXT.parent)
    if not WEATHER_JSON.exists():
        print("Ob-havo yuklanmoqda (Open-Meteo)")
        urllib.request.urlretrieve(WEATHER_URL, WEATHER_JSON)


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / name, dpi=130)
    plt.close()


def head_picture(df):
    sample = df.head(8)
    fig, ax = plt.subplots(figsize=(14, 3.2))
    ax.axis("off")
    table = ax.table(cellText=sample.values, colLabels=sample.columns, loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.5)
    for (row, _), cell in table.get_celld().items():
        if row == 0:
            cell.set_facecolor(NAVY)
            cell.set_text_props(color="white", weight="bold")
    ax.set_title("Datasetning dastlabki 8 qatori (daqiqalik o'lchovlar)")
    save("01_dataset_head.png")


def main():
    download()
    raw = pd.read_csv(RAW_TXT, sep=";", low_memory=False)
    head_picture(raw)

    print("=== Umumiy ma'lumot ===")
    print("Qatorlar soni (daqiqalik o'lchovlar):", len(raw))
    print("Ustunlar soni:", raw.shape[1])
    print("Fayl hajmi: %.1f MB" % (RAW_TXT.stat().st_size / 1024 ** 2))
    print("Davr:", raw["Date"].iloc[0], "-", raw["Date"].iloc[-1])

    # yo'qolgan qiymatlar faylda "?" belgisi bilan yozilgan
    question = int((raw["Global_active_power"] == "?").sum())
    df = pd.read_csv(RAW_TXT, sep=";", na_values="?", low_memory=False)
    df["ts"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
    df = df.set_index("ts").drop(columns=["Date", "Time"])
    nan_rows = int(df.isna().any(axis=1).sum())
    print("\n=== NaN (bo'sh) qiymatlar ===")
    print("'?' bilan yozilgan qatorlar:", question)
    print(df.isna().sum().to_string())
    print("NaN ulushi: %.2f%%" % (100 * nan_rows / len(df)))
    print("Takrorlangan vaqt belgilari:", int(df.index.duplicated().sum()))

    print("\n=== Asosiy ustun: Global_active_power (kW) ===")
    print(df["Global_active_power"].describe().round(3).to_string())

    weather = pd.DataFrame(json.load(open(WEATHER_JSON))["hourly"])
    weather["time"] = pd.to_datetime(weather["time"])
    weather = weather.set_index("time")
    weather.columns = ["temp", "humidity", "precip", "wind"]
    print("\n=== Ob-havo (soatlik) ===")
    print("Qatorlar:", len(weather), " NaN:", int(weather.isna().sum().sum()))

    hourly = df["Global_active_power"].resample("h").mean().to_frame("kW")
    hourly["hour"] = hourly.index.hour
    hourly["dow"] = hourly.index.day_of_week
    hourly["month"] = hourly.index.month
    daily = df["Global_active_power"].resample("D").mean() * 24      # kVt*soat / kun

    info = {
        "rows_minute": int(len(df)), "columns": int(raw.shape[1]),
        "file_mb": round(RAW_TXT.stat().st_size / 1024 ** 2, 1),
        "start": str(df.index[0]), "end": str(df.index[-1]),
        "nan_rows": nan_rows, "nan_share_pct": round(100 * nan_rows / len(df), 2),
        "duplicates": int(df.index.duplicated().sum()),
        "weather_rows": int(len(weather)), "weather_nan": int(weather.isna().sum().sum()),
        "mean_kw": round(float(df["Global_active_power"].mean()), 3),
        "max_kw": round(float(df["Global_active_power"].max()), 3),
    }
    stats = {
        "by_hour_kw": hourly.groupby("hour")["kW"].mean().round(3).to_dict(),
        "by_dow_kw": hourly.groupby("dow")["kW"].mean().round(3).to_dict(),
        "by_month_kw": hourly.groupby("month")["kW"].mean().round(3).to_dict(),
        "daily_kwh_mean": round(float(daily.mean()), 2),
    }
    with open(RESULTS / "dataset_info.json", "w") as f:
        json.dump(info, f, indent=2)
    with open(RESULTS / "eda_stats.json", "w") as f:
        json.dump(stats, f, indent=2)

    # ---- grafiklar ----
    plt.figure(figsize=(13, 4))
    daily.plot(color=BLUE, lw=0.6)
    daily.rolling(30).mean().plot(color=AMBER, lw=2, label="30 kunlik o'rtacha")
    plt.title("Kunlik elektr iste'moli (kVt·soat), 2006-2010")
    plt.ylabel("kVt·soat / kun")
    plt.legend()
    save("02_kunlik_istemol.png")

    hourly["kun turi"] = hourly["dow"].map(lambda d: "Dam olish" if d >= 5 else "Ish kuni")
    plt.figure(figsize=(8, 4.5))
    sns.lineplot(data=hourly, x="hour", y="kW", hue="kun turi", palette=[BLUE, AMBER], errorbar=None)
    plt.title("Sutka davomida o'rtacha iste'mol")
    plt.xlabel("Soat")
    plt.ylabel("O'rtacha quvvat, kW")
    save("03_sutkalik_profil.png")

    plt.figure(figsize=(9, 4.5))
    sns.boxplot(data=hourly, x="month", y="kW", color="#8EC5FF", showfliers=False)
    plt.title("Oylar bo'yicha soatlik iste'mol taqsimoti")
    plt.xlabel("Oy")
    plt.ylabel("kW")
    save("04_oylik_taqsimot.png")

    daily_w = pd.DataFrame({"kWh": daily, "temp": weather["temp"].resample("D").mean()}).dropna()
    plt.figure(figsize=(7, 4.5))
    sns.regplot(data=daily_w, x="temp", y="kWh", scatter_kws={"s": 8, "alpha": 0.4, "color": STEEL},
                line_kws={"color": AMBER}, lowess=True)
    plt.title("Havo harorati va kunlik iste'mol")
    plt.xlabel("O'rtacha harorat, °C")
    plt.ylabel("kVt·soat / kun")
    save("05_harorat_istemol.png")

    cols = ["Global_active_power", "Global_reactive_power", "Voltage", "Global_intensity",
            "Sub_metering_1", "Sub_metering_2", "Sub_metering_3"]
    plt.figure(figsize=(7.5, 6))
    sns.heatmap(df[cols].resample("h").mean().corr(), annot=True, fmt=".2f", cmap="Blues", square=True)
    plt.title("O'lchovlar orasidagi korrelyatsiya (soatlik)")
    save("06_korrelyatsiya.png")

    print("\nGrafiklar saqlandi:", OUT)


if __name__ == "__main__":
    main()
