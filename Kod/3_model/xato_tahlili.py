"""Eng yaxshi model xatolarining tahlili: sutka soatlari, oylar va iste'mol darajasi bo'yicha.
model.py dan keyin ishga tushiriladi:  python 3_model/xato_tahlili.py
"""
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import AMBER, BLUE, CYAN, PICTURES, RESULTS

OUT = PICTURES / "3_Model"


def main():
    pred = pd.read_csv(RESULTS / "predictions.csv", parse_dates=["time"])
    day = pred[pred["h"] == 24].copy()
    day["xato"] = (day["actual"] - day["LightGBM"]).abs()
    day["soat"] = day["time"].dt.hour
    day["oy"] = day["time"].dt.month
    day["daraja"] = pd.qcut(day["actual"], 4, labels=["past", "o'rta-past", "o'rta-yuqori", "yuqori"])

    by_hour = day.groupby("soat").agg(mae=("xato", "mean"), actual=("actual", "mean")).round(3)
    by_month = day.groupby("oy").agg(mae=("xato", "mean"), actual=("actual", "mean")).round(3)
    by_level = day.groupby("daraja", observed=True).agg(mae=("xato", "mean"), actual=("actual", "mean")).round(3)
    bias = float((day["LightGBM"] - day["actual"]).mean())

    summary = {"by_hour": by_hour.to_dict(), "by_month": by_month.to_dict(),
               "by_level": by_level.to_dict(), "bias_kw": round(bias, 3)}
    with open(RESULTS / "error_analysis.json", "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("Soatlar bo'yicha MAE:\n", by_hour["mae"].to_string())
    print("Oylar bo'yicha MAE:\n", by_month["mae"].to_string())
    print("Iste'mol darajasi bo'yicha MAE:\n", by_level["mae"].to_string())
    print("O'rtacha siljish (prognoz - haqiqiy):", round(bias, 3), "kW")

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.3))
    ax[0].bar(by_hour.index, by_hour["mae"], color=BLUE, label="MAE")
    ax[0].plot(by_hour.index, by_hour["actual"], color=AMBER, marker="o", label="O'rtacha iste'mol")
    ax[0].set(title="Sutka soatlari bo'yicha xato (LightGBM, 1 kun)", xlabel="Soat", ylabel="kW")
    ax[0].legend()
    ax[1].bar(by_month.index, by_month["mae"], color=CYAN, label="MAE")
    ax[1].plot(by_month.index, by_month["actual"], color=AMBER, marker="o", label="O'rtacha iste'mol")
    ax[1].set(title="Oylar bo'yicha xato (2010-yil)", xlabel="Oy", ylabel="kW")
    ax[1].legend()
    plt.tight_layout()
    plt.savefig(OUT / "07_xato_tahlili.png", dpi=130)
    plt.close()


if __name__ == "__main__":
    main()
