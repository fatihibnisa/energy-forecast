"""5-bosqich. Avtomatik ishlash: yangi ma'lumot -> tozalash -> tarixga qo'shish -> prognoz.

Yangi fayl Kod/data/yangi/ papkasiga tashlanadi (yoki saytdan yuklanadi). Tizim uni:
  1) o'qiydi ("?" va bo'sh qiymatlar NaN, takrorlar va noto'g'ri qiymatlar olib tashlanadi),
  2) soatlikka agregatsiya qiladi va qisqa bo'shliqlarni interpolyatsiya qiladi,
  3) iste'mol tarixiga qo'shadi,
  4) ob-havoni oladi (Open-Meteo; internet bo'lmasa - mavsumiy o'rtacha),
  5) saqlangan LightGBM modellari bilan keyingi 1 soat, 24 soat va 7 kun prognozini chiqaradi.
Qo'lda ishga tushirish (Kod papkasidan):  python 5_avtomat/avtomat.py
"""
import json
import shutil
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import holidays
import joblib
import numpy as np
import pandas as pd

from config import HORIZONS, MODELS, PROCESSED, RESULTS, ROOT, WEATHER_JSON

INBOX = ROOT / "data" / "yangi"
DONE = INBOX / "ishlangan"
HISTORY = PROCESSED / "jonli_tarix.csv"
WEATHER_CACHE = PROCESSED / "ob_havo_qoshimcha.csv"
LIVE = RESULTS / "jonli_prognoz.json"
LOG = RESULTS / "jonli_jurnal.json"
COVARIATES = ["temp", "humidity", "precip", "wind", "weekend", "holiday",
              "hour_sin", "hour_cos", "dow_sin", "dow_cos", "doy_sin", "doy_cos"]
LAGS = [0, 1, 2, 3, 5, 11, 23, 24, 47, 48, 71, 72, 167]
LAT, LON = 48.78, 2.29
for folder in (INBOX, DONE):
    folder.mkdir(parents=True, exist_ok=True)


# ---------------- 1-2. o'qish va tozalash ----------------
def read_new_file(path):
    """UCI formatidagi (Date;Time;Global_active_power...) yoki oddiy (vaqt, kW) faylni o'qiydi."""
    raw = pd.read_csv(path, sep=None, engine="python", na_values=["?", "", "NA", "nan"])
    cols = {c.lower(): c for c in raw.columns}
    if "date" in cols and "time" in cols:
        ts = pd.to_datetime(raw[cols["date"]] + " " + raw[cols["time"]], dayfirst=True, errors="coerce")
        power = pd.to_numeric(raw[cols.get("global_active_power", raw.columns[2])], errors="coerce")
    else:
        ts = pd.to_datetime(raw.iloc[:, 0], errors="coerce")
        power = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    return pd.Series(power.values, index=ts, name="y"), len(raw)


def clean(series, n_rows):
    report = {"qatorlar": int(n_rows), "vaqti_notogri": int(series.index.isna().sum())}
    series = series[series.index.notna()]
    report["takrorlar"] = int(series.index.duplicated().sum())
    series = series[~series.index.duplicated(keep="last")].sort_index()
    report["nan"] = int(series.isna().sum())
    bad = (series < 0) | (series > 15)                 # fizik jihatdan mumkin bo'lmagan quvvat
    report["notogri_qiymat"] = int(bad.sum())
    series[bad] = np.nan

    step = series.index.to_series().diff().median()
    if step is not pd.NaT and step < pd.Timedelta("1h"):          # daqiqalik -> soatlik
        grp = series.resample("h")
        hourly = grp.mean().where(grp.count() >= 30)
    else:
        hourly = series.resample("h").mean()
    report["soatlar"] = int(len(hourly))
    report["bosh_soat_oldin"] = int(hourly.isna().sum())
    hourly = hourly.interpolate(limit=6, limit_area="inside")
    report["bosh_soat_keyin"] = int(hourly.isna().sum())
    report["davr"] = [str(hourly.index.min()), str(hourly.index.max())]
    return hourly, report


# ---------------- 3. tarix ----------------
def load_history():
    if not HISTORY.exists():                         # birinchi ishga tushishda test davri oxiridan boshlanadi
        base = pd.read_csv(PROCESSED / "hourly.csv", index_col=0, parse_dates=True)["y"]
        base.loc[:"2010-11-19 23:00"].iloc[-60 * 24:].to_frame("y").to_csv(HISTORY)
    return pd.read_csv(HISTORY, index_col=0, parse_dates=True)["y"]


def add_to_history(hourly):
    hist = load_history()
    hist = pd.concat([hist[~hist.index.isin(hourly.index)], hourly]).sort_index()
    hist = hist.iloc[-120 * 24:]                     # oxirgi 120 kun saqlanadi
    hist.to_frame("y").to_csv(HISTORY)
    return hist


# ---------------- 4. ob-havo va kalendar ----------------
def weather_for(index):
    base = pd.DataFrame(json.load(open(WEATHER_JSON))["hourly"])
    base["time"] = pd.to_datetime(base["time"])
    base = base.set_index("time")
    base.columns = ["temp", "humidity", "precip", "wind"]
    if WEATHER_CACHE.exists():
        extra = pd.read_csv(WEATHER_CACHE, index_col=0, parse_dates=True)
        base = pd.concat([base, extra[~extra.index.isin(base.index)]])
    missing = index.difference(base.index)
    source = "arxiv"
    if len(missing):
        fetched = fetch_weather(missing.min(), missing.max())
        if fetched is not None:
            base = pd.concat([base, fetched[~fetched.index.isin(base.index)]])
            cache = fetched
            if WEATHER_CACHE.exists():
                cache = pd.concat([pd.read_csv(WEATHER_CACHE, index_col=0, parse_dates=True), fetched])
            cache[~cache.index.duplicated(keep="last")].to_csv(WEATHER_CACHE)
            source = "Open-Meteo"
    w = base.reindex(index)
    if w.isna().any().any():                         # internet yo'q: oy va soat bo'yicha mavsumiy o'rtacha
        clim = base.groupby([base.index.month, base.index.hour]).mean()
        keys = list(zip(index.month, index.hour))
        w = w.fillna(pd.DataFrame(clim.loc[keys].values, index=index, columns=base.columns))
        source = "mavsumiy o'rtacha (internet yo'q)"
    return w, source


def fetch_weather(start, end):
    old = end < pd.Timestamp.now() - pd.Timedelta(days=5)
    host = "archive-api.open-meteo.com/v1/archive" if old else "api.open-meteo.com/v1/forecast"
    url = (f"https://{host}?latitude={LAT}&longitude={LON}&start_date={start:%Y-%m-%d}&end_date={end:%Y-%m-%d}"
           "&hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&timezone=Europe%2FParis")
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            d = pd.DataFrame(json.load(r)["hourly"])
        d["time"] = pd.to_datetime(d["time"])
        d = d.set_index("time")
        d.columns = ["temp", "humidity", "precip", "wind"]
        return d
    except Exception:
        return None


def calendar(frame):
    fr = holidays.country_holidays("FR", years=sorted(set(frame.index.year)))
    idx = frame.index
    frame["weekend"] = (idx.day_of_week >= 5).astype(int)
    frame["holiday"] = [int(d in fr) for d in idx.date]
    frame["hour_sin"], frame["hour_cos"] = np.sin(2 * np.pi * idx.hour / 24), np.cos(2 * np.pi * idx.hour / 24)
    frame["dow_sin"], frame["dow_cos"] = np.sin(2 * np.pi * idx.day_of_week / 7), np.cos(2 * np.pi * idx.day_of_week / 7)
    frame["doy_sin"], frame["doy_cos"] = np.sin(2 * np.pi * idx.day_of_year / 365.25), np.cos(2 * np.pi * idx.day_of_year / 365.25)
    return frame


# ---------------- 5. prognoz ----------------
def features(full):
    """2-bosqichdagi build_table bilan bir xil belgilar (maqsadlarsiz)."""
    y = full["y"]
    f = {f"lag{l}": y.shift(l) for l in LAGS}
    for w in (24, 168):
        f[f"mean{w}"] = y.rolling(w).mean()
        f[f"std{w}"] = y.rolling(w).std()
    f["max24"] = y.rolling(24).max()
    parts = [pd.DataFrame(f, index=full.index)]
    for h in HORIZONS:
        c = full[COVARIATES].shift(-h)
        c.columns = [f"{n}_h{h}" for n in COVARIATES]
        parts.append(c)
    return pd.concat(parts, axis=1)


def fill_gaps(hist):
    """Prognoz kirishi uchun uzun bo'shliqlarni o'tgan haftaning shu soati bilan to'ldiradi
    (sutkalik va haftalik shakl saqlanadi). Tarix faylining o'zi o'zgarmaydi."""
    y = hist.asfreq("h")
    gaps = int(y.isna().sum())
    for _ in range(4):
        if not y.isna().any():
            break
        y = y.fillna(y.shift(168))
    return y.interpolate(limit_direction="both"), gaps


def forecast():
    hist, gaps = fill_gaps(load_history())
    last = hist.index.max()
    future = pd.date_range(last + pd.Timedelta(hours=1), periods=max(HORIZONS), freq="h")
    full = pd.concat([hist.to_frame("y"), pd.DataFrame({"y": np.nan}, index=future)])
    full = full.asfreq("h")
    weather, source = weather_for(full.index)
    full = calendar(full.join(weather))

    sc = joblib.load(MODELS / "scaler.joblib")
    table = features(full)[sc["features"]]
    scaled = pd.DataFrame(sc["scaler"].transform(table.fillna(0)), index=table.index, columns=sc["features"])
    peak = json.load(open(RESULTS / "peak_alarm.json"))

    out = {}
    for h in HORIZONS:
        art = joblib.load(MODELS / f"lightgbm_h{h}.joblib")
        origins = full.index[(full.index > last - pd.Timedelta(hours=h)) & (full.index <= last)]
        ok = table.loc[origins, [c for c in table.columns if c.startswith(("lag", "mean", "std", "max"))]].notna().all(axis=1)
        origins = origins[ok.values]
        pred = art["model"].predict(scaled.loc[origins, art["features"]])
        out[h] = pd.Series(np.clip(pred, 0, None), index=origins + pd.Timedelta(hours=h))

    day = out[24].reindex(future[:24])
    week = out[168].reindex(future)
    num = lambda v: None if pd.isna(v) else round(float(v), 3)
    stamp = lambda idx: [t.strftime("%Y-%m-%d %H:%M") for t in idx]
    alarms = [{"time": t.strftime("%Y-%m-%d %H:%M"), "kw": num(v)} for t, v in day.items()
              if pd.notna(v) and v >= peak["alarm_kw"]]
    recent = load_history().reindex(pd.date_range(last - pd.Timedelta(hours=71), last, freq="h"))
    result = {
        "yangilandi": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "oxirgi_malumot": last.strftime("%Y-%m-%d %H:%M"),
        "tarix_soatlar": int(len(hist)), "toldirilgan_soatlar": gaps, "ob_havo_manbasi": source,
        "keyingi_soat": {"time": future[0].strftime("%Y-%m-%d %H:%M"), "kw": num(out[1].reindex(future[:1]).iloc[0])},
        "kun": {"time": stamp(day.index), "kw": [num(v) for v in day.values]},
        "hafta": {"time": stamp(week.index), "kw": [num(v) for v in week.values]},
        "otgan": {"time": stamp(recent.index), "kw": [num(v) for v in recent.values]},
        "choqqi_chegarasi": peak["peak_kw"], "ogohlantirish_chegarasi": peak["alarm_kw"], "ogohlantirishlar": alarms,
        "kun_maksimum": {"time": day.idxmax().strftime("%Y-%m-%d %H:%M"), "kw": round(float(day.max()), 3)},
        "kun_jami_kwh": round(float(day.sum()), 2),
    }
    LIVE.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


# ---------------- to'liq jarayon ----------------
def log(entry):
    items = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    items.insert(0, entry)
    LOG.write_text(json.dumps(items[:50], ensure_ascii=False, indent=1), encoding="utf-8")


def process(path):
    path = Path(path)
    try:
        series, n = read_new_file(path)
        hourly, report = clean(series, n)
        add_to_history(hourly.dropna())
        result = forecast()
        entry = {"fayl": path.name, "vaqt": result["yangilandi"], "holat": "muvaffaqiyatli", **report,
                 "tarixdagi_bosh_soatlar": result["toldirilgan_soatlar"],
                 "keyingi_soat_kw": result["keyingi_soat"]["kw"], "ogohlantirishlar": len(result["ogohlantirishlar"])}
    except Exception as e:
        entry = {"fayl": path.name, "vaqt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "holat": "xato", "xabar": str(e)[:200]}
    log(entry)
    target = DONE / path.name
    if target.exists():
        target = DONE / f"{path.stem}_{datetime.now():%H%M%S}{path.suffix}"
    shutil.move(str(path), target)
    print(entry)
    return entry


def check_inbox():
    """Yangi fayllar papkasini tekshiradi va topilganlarini ketma-ket ishlaydi."""
    files = sorted(p for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in (".csv", ".txt"))
    return [process(p) for p in files]


if __name__ == "__main__":
    done = check_inbox()
    if not done:
        print("Yangi fayl yo'q. Prognoz mavjud tarix bo'yicha yangilandi.")
        print(json.dumps(forecast()["keyingi_soat"], ensure_ascii=False))
