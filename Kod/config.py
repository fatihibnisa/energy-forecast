"""Loyiha uchun umumiy sozlamalar: fayl yo'llari, prognoz gorizontlari, ranglar."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent                # Kod papkasi
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"
PICTURES = ROOT.parent / "Visual" / "Rasmlar"

# ochiq manbalar
UCI_URL = ("https://archive.ics.uci.edu/static/public/235/"
           "individual+household+electric+power+consumption.zip")
WEATHER_URL = ("https://archive-api.open-meteo.com/v1/archive?latitude=48.78&longitude=2.29"
               "&start_date=2006-12-16&end_date=2010-11-26"
               "&hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"
               "&timezone=Europe%2FParis")
RAW_ZIP = RAW / "hpc.zip"
RAW_TXT = RAW / "household_power_consumption.txt"
WEATHER_JSON = RAW / "weather.json"

HORIZONS = [1, 24, 168]                 # prognoz gorizonti, soat: 1 soat, 1 kun, 1 hafta
HNAME = {1: "1 soat", 24: "1 kun", 168: "1 hafta"}
WINDOW = 168                            # modelga beriladigan tarix oynasi (soat)
TRAIN_END = "2009-06-30 23:00"          # o'qitish: 2006-12-16 .. 2009-06-30
VAL_END = "2009-12-31 23:00"            # validatsiya: 2009-07 .. 2009-12, test: 2010-01 .. 2010-11
PEAK_Q = 0.90                           # cho'qqi yuklama: o'qitish qismidagi 90-persentildan yuqori
SEED = 42

NAVY = "#0D1B2A"
BLUE = "#1B4F8A"
STEEL = "#415A77"
AMBER = "#FFB703"
CYAN = "#00B4D8"

for folder in (RAW, PROCESSED, RESULTS, MODELS):
    folder.mkdir(parents=True, exist_ok=True)
