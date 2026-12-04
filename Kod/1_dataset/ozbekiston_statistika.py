"""O'zbekiston energetika tizimi bo'yicha ochiq statistika grafiklari (hujjatning 1-bobi uchun).

Manbalar (Energetika vazirligi ma'lumotlari, OAV orqali e'lon qilingan):
  - Yuz.uz, 07.01.2026: "In 2016-2025, electricity supply in Uzbekistan increased by 55 percent"
    https://yuz.uz/en/news/20162025-yillarda-ozbekistonda-elektr-energiyasi-taminoti-55-foizga-oshdi
  - UzDaily.uz, 29.03.2025: "Uzbekistan commissions 2.8 GW of new power plants in 2024"
    https://www.uzdaily.uz/en/uzbekistan-commissions-28-gw-of-new-power-plants-in-2024/
Ishga tushirish (Kod papkasidan):  python 1_dataset/ozbekiston_statistika.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import AMBER, BLUE, CYAN, NAVY, PICTURES, STEEL

# iste'molchilarga yetkazib berilgan elektr energiyasi, mlrd kVt*soat (Yuz.uz)
SUPPLY = {2016: 45.7, 2017: 47.4, 2018: 50.5, 2019: 52.7, 2020: 55.8,
          2021: 59.1, 2022: 62.6, 2023: 66.1, 2024: 67.5, 2025: 71.0}
# 2024-yilda ishga tushirilgan quvvatlar, MVt (UzDaily.uz)
NEW_CAPACITY = {"Quyosh": 1000.0, "Issiqlik": 965.2, "Shamol": 800.0, "Gidro": 22.7}


def main():
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5), gridspec_kw={"width_ratios": [1.6, 1]})
    years, values = list(SUPPLY), list(SUPPLY.values())
    bars = ax[0].bar(years, values, color=BLUE)
    bars[-1].set_color(AMBER)
    for x, v in zip(years, values):
        ax[0].text(x, v + 0.8, f"{v:.1f}", ha="center", fontsize=9)
    ax[0].set(title="Iste'molchilarga yetkazilgan elektr energiyasi, mlrd kVt·soat",
              ylim=(0, 80), xticks=years)
    ax[0].grid(axis="x", visible=False)

    names, mw = list(NEW_CAPACITY), list(NEW_CAPACITY.values())
    ax[1].barh(names[::-1], mw[::-1], color=[CYAN, STEEL, NAVY, AMBER][::-1])
    for i, v in enumerate(mw[::-1]):
        ax[1].text(v + 15, i, f"{v:,.0f} MVt".replace(",", " "), va="center", fontsize=9)
    ax[1].set(title="2024-yilda ishga tushirilgan quvvatlar (jami 2 788 MVt)", xlim=(0, 1250))
    plt.tight_layout()
    out = PICTURES / "1_Dataset" / "07_ozbekiston_energetika.png"
    plt.savefig(out, dpi=130)
    print("Saqlandi:", out)


if __name__ == "__main__":
    main()
