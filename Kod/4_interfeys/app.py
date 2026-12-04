"""Elektr iste'moli prognozi va cho'qqi yuklama monitoringi - veb-server (FastAPI).
Ishga tushirish: run_site.bat  (yoki: uvicorn app:app --port 8002)
"""
import json
import shutil
import sys
import threading
import time
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
sys.path.append(str(ROOT))
sys.path.append(str(ROOT / "5_avtomat"))
import avtomat  # noqa: E402  (5-bosqich: avtomatik tozalash va prognoz)

DEMO = ROOT.parent / "Visual" / "Demo_yangi_malumotlar"
LOCK = threading.Lock()
MODELS = ["Naive", "Mavsumiy naive", "LightGBM", "XGBoost", "LSTM", "GRU"]


def read_json(name):
    with open(RES / name, encoding="utf-8") as f:
        return json.load(f)


predictions = pd.read_csv(RES / "predictions.csv", parse_dates=["origin", "time"])
metrics = pd.read_csv(RES / "metrics.csv")
peak = read_json("peak_alarm.json")
dataset = read_json("dataset_info.json")
cleaning = read_json("cleaning_info.json")
eda = read_json("eda_stats.json")

app = FastAPI(title="Elektr iste'moli prognozi")


def watcher():
    """Kod/data/yangi/ papkasini har 10 soniyada tekshiradi: yangi fayl bo'lsa - tozalaydi va prognoz qiladi."""
    while True:
        try:
            with LOCK:
                avtomat.check_inbox()
        except Exception as e:
            print("Kuzatuvchi xatosi:", e)
        time.sleep(10)


@app.on_event("startup")
def start_watcher():
    if not avtomat.LIVE.exists():
        with LOCK:
            avtomat.forecast()
    threading.Thread(target=watcher, daemon=True).start()


def live_state():
    data = json.loads(avtomat.LIVE.read_text(encoding="utf-8"))
    data["jurnal"] = json.loads(avtomat.LOG.read_text(encoding="utf-8"))[:15] if avtomat.LOG.exists() else []
    data["kutilmoqda"] = len([p for p in avtomat.INBOX.iterdir() if p.is_file()])
    done = {e["fayl"] for e in data["jurnal"] if e.get("holat") == "muvaffaqiyatli"}
    data["demo"] = [{"nom": p.name, "yuklangan": p.name in done} for p in sorted(DEMO.glob("*.csv"))] if DEMO.exists() else []
    return data


@app.get("/api/live")
def live():
    return live_state()


@app.post("/api/upload")
async def upload(request: Request, name: str = "yangi_malumot.csv"):
    """Saytdan yuklangan faylni qabul qiladi va darhol avtomatik ishlaydi."""
    safe = Path(name).name or "yangi_malumot.csv"
    path = avtomat.INBOX / safe
    path.write_bytes(await request.body())
    with LOCK:
        entry = avtomat.process(path)
    return {"natija": entry, **live_state()}


@app.post("/api/demo")
def demo(name: str):
    """Demo papkasidagi kunlik faylni "yangi ma'lumot" sifatida yuboradi."""
    src = DEMO / Path(name).name
    target = avtomat.INBOX / src.name
    shutil.copy(src, target)
    with LOCK:
        entry = avtomat.process(target)
    return {"natija": entry, **live_state()}


@app.post("/api/reset")
def reset():
    """Demo holatini boshiga qaytaradi: tarix 2010-11-19 gacha, jurnal tozalanadi."""
    with LOCK:
        for p in (avtomat.HISTORY, avtomat.LOG):
            p.unlink(missing_ok=True)
        avtomat.forecast()
    return live_state()


@app.get("/api/summary")
def summary():
    best = metrics.loc[metrics.groupby("gorizont")["MAE"].idxmin(), ["gorizont", "model", "MAE", "MAPE"]]
    return {
        "dataset": dataset, "cleaning": cleaning, "peak": peak,
        "best": best.to_dict("records"),
        "metrics": metrics[["model", "gorizont", "MAE", "RMSE", "MAPE"]].to_dict("records"),
        "profile": eda["by_hour_kw"], "by_month": eda["by_month_kw"],
        "test_start": str(predictions["time"].min().date()), "test_end": str(predictions["time"].max().date()),
    }


@app.get("/api/forecast")
def forecast(date: str = "2010-02-01", h: int = 24, days: int = 7):
    """Tanlangan sanadan boshlab `days` kun: haqiqiy qiymat va har bir modelning h soat oldingi prognozi."""
    start = pd.Timestamp(date)
    part = predictions[(predictions["h"] == h) & (predictions["time"] >= start)
                       & (predictions["time"] < start + pd.Timedelta(days=days))]
    return {"time": part["time"].dt.strftime("%Y-%m-%d %H:%M").tolist(),
            "actual": part["actual"].tolist(),
            "models": {m: part[m].tolist() for m in MODELS}}


@app.get("/api/peaks")
def peaks(date: str = "2010-02-06", days: int = 3):
    """Cho'qqi monitoringi: 24 soat oldin berilgan ogohlantirishlar va haqiqatda bo'lgan cho'qqilar."""
    start = pd.Timestamp(date)
    part = predictions[(predictions["h"] == 24) & (predictions["time"] >= start)
                       & (predictions["time"] < start + pd.Timedelta(days=days))]
    model = peak["model"]
    rows = [{"time": t.strftime("%Y-%m-%d %H:%M"), "forecast": round(f, 3), "actual": round(a, 3),
             "alarm": bool(f >= peak["alarm_kw"]), "real_peak": bool(a >= peak["peak_kw"])}
            for t, f, a in zip(part["time"], part[model], part["actual"])]
    return {"model": model, "peak_kw": peak["peak_kw"], "alarm_kw": peak["alarm_kw"], "rows": rows}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
