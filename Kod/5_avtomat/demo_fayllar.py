"""Avtomatik tizimni sinash uchun demo fayllar: asl datasetning oxirgi 7 kuni (2010-11-20 .. 26)
har bir kun alohida faylga ajratiladi, xuddi hisoblagichdan har kuni yangi ma'lumot kelgandek.
Ishga tushirish (Kod papkasidan):  python 5_avtomat/demo_fayllar.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import pandas as pd

from config import RAW_TXT, ROOT

OUT = ROOT.parent / "Visual" / "Demo_yangi_malumotlar"
OUT.mkdir(parents=True, exist_ok=True)

raw = pd.read_csv(RAW_TXT, sep=";", dtype=str)
day = pd.to_datetime(raw["Date"], format="%d/%m/%Y")
for d in pd.date_range("2010-11-20", "2010-11-26"):
    part = raw[day == d].copy()
    if d.day == 22:
        # real hayotdagidek "iflos" fayl: hisoblagich uzilishi, takror yozuvlar va noto'g'ri qiymat
        part.iloc[600:660, 2:] = "?"
        part = pd.concat([part, part.iloc[100:103]])
        part.iloc[200, 2] = "-1.000"
    path = OUT / f"istemol_{d:%Y_%m_%d}.csv"
    part.to_csv(path, sep=";", index=False)
    print(path.name, len(part), "qator,", int((part["Global_active_power"] == "?").sum()), "ta '?'")
