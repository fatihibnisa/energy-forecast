"""3-bosqich. Modellarni o'qitish, test qilish va cho'qqi yuklamani aniqlash.

2-bosqichda tayyorlangan train / validation / test jadvallaridan foydalanadi.
Ishga tushirish (Kod papkasidan):  python 3_model/model.py      (~15-30 daqiqa)
Natija: models/*, results/metrics.csv, results/predictions.csv, Visual/Rasmlar/3_Model/*.png
"""
import json
import sys
import warnings
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import f1_score, mean_absolute_error, mean_squared_error, precision_score, recall_score

from boosting import baselines, train_boosting
from config import AMBER, BLUE, CYAN, HNAME, HORIZONS, NAVY, PICTURES, PROCESSED, RESULTS
from neural import train_neural

OUT = PICTURES / "3_Model"
OUT.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")
ORDER = ["Naive", "Mavsumiy naive", "LightGBM", "XGBoost", "LSTM", "GRU"]


def load(name):
    return pd.read_csv(PROCESSED / f"{name}.csv", index_col=0, parse_dates=True)


def scores(y_true, y_pred):
    return {"MAE": mean_absolute_error(y_true, y_pred),
            "RMSE": mean_squared_error(y_true, y_pred) ** 0.5,
            "MAPE": float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100)}


def peak_alarm(val, test, preds_val, preds, model, peak_kw):
    """Cho'qqi ogohlantirishi: 24 soat oldin prognoz chegaradan oshsa signal beriladi.
    Signal chegarasi validatsiya qismida F1 bo'yicha tanlanadi."""
    actual_val = (val["y_h24"] >= peak_kw).astype(int)
    grid = np.arange(1.2, 3.01, 0.02)
    f1s = [f1_score(actual_val, (preds_val[(model, 24)] >= t).astype(int)) for t in grid]
    alarm_kw = float(grid[int(np.argmax(f1s))])
    actual = (test["y_h24"] >= peak_kw).astype(int)
    alarm = (preds[(model, 24)] >= alarm_kw).astype(int)
    return {"model": model, "peak_kw": peak_kw, "alarm_kw": round(alarm_kw, 2),
            "peaks_in_test": int(actual.sum()), "alarms": int(alarm.sum()),
            "precision": round(precision_score(actual, alarm), 3),
            "recall": round(recall_score(actual, alarm), 3),
            "f1": round(f1_score(actual, alarm), 3)}


def plots(metrics, test, preds, histories, peak):
    mae = metrics.pivot(index="model", columns="gorizont", values="MAE").loc[ORDER]
    mae.columns = [HNAME[h] for h in mae.columns]
    mae.plot.bar(figsize=(10, 4.8), color=[CYAN, BLUE, NAVY], rot=0)
    plt.title("Modellar xatosi (MAE, kW) - test to'plami, 2010-yil")
    plt.ylabel("MAE, kW")
    plt.tight_layout()
    plt.savefig(OUT / "01_modellar_mae.png", dpi=130)
    plt.close()

    week = (test.index >= "2010-02-01") & (test.index < "2010-02-08")
    for h, name in [(1, "02_prognoz_1soat.png"), (24, "03_prognoz_1kun.png")]:
        target_time = test.index[week] + pd.Timedelta(hours=h)
        plt.figure(figsize=(13, 4.2))
        plt.plot(target_time, test.loc[week, f"y_h{h}"], color="black", lw=1.6, label="Haqiqiy")
        for model, color in [("LightGBM", BLUE), ("LSTM", AMBER), ("GRU", CYAN)]:
            plt.plot(target_time, preds[(model, h)][week], color=color, lw=1.1, label=model)
        plt.title(f"{HNAME[h]} oldingi prognoz va haqiqiy iste'mol (2010-yil fevral)")
        plt.ylabel("kW")
        plt.legend()
        plt.tight_layout()
        plt.savefig(OUT / name, dpi=130)
        plt.close()

    importance = pd.read_csv(RESULTS / "importance_lgbm_h24.csv", index_col=0)["gain"].head(15)[::-1]
    plt.figure(figsize=(8, 5.5))
    plt.barh(importance.index, importance.values, color=BLUE)
    plt.title("LightGBM (1 kun): eng muhim 15 ta belgi")
    plt.tight_layout()
    plt.savefig(OUT / "04_belgilar_muhimligi.png", dpi=130)
    plt.close()

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for i, cell in enumerate(["LSTM", "GRU"]):
        h = pd.DataFrame(histories[cell])
        ax[i].plot(h["epoch"], h["train"], color=BLUE, marker="o", label="O'qitish")
        ax[i].plot(h["epoch"], h["val"], color=AMBER, marker="o", label="Validatsiya")
        ax[i].set(title=f"{cell}: o'qitish jarayoni", xlabel="Epoxa", ylabel="MSE (normallashgan)")
        ax[i].legend()
    plt.tight_layout()
    plt.savefig(OUT / "05_lstm_gru_oqitish.png", dpi=130)
    plt.close()

    days = (test.index >= "2010-02-05") & (test.index < "2010-02-08")
    target_time = test.index[days] + pd.Timedelta(hours=24)
    forecast = preds[(peak["model"], 24)][days]
    plt.figure(figsize=(13, 4.2))
    plt.plot(target_time, test.loc[days, "y_h24"], color="black", lw=1.4, label="Haqiqiy iste'mol")
    plt.plot(target_time, forecast, color=BLUE, lw=1.2, label=f"{peak['model']} prognozi (24 soat oldin)")
    plt.axhline(peak["peak_kw"], color="red", ls="--", lw=1, label=f"Cho'qqi chegarasi {peak['peak_kw']:.2f} kW")
    alarms = forecast >= peak["alarm_kw"]
    plt.scatter(target_time[alarms], forecast[alarms], color=AMBER, s=25, zorder=3, label="Ogohlantirish")
    plt.title("Cho'qqi yuklamani 24 soat oldin aniqlash (2010-yil 6-8-fevral)")
    plt.ylabel("kW")
    plt.legend(loc="upper left")
    plt.tight_layout()
    plt.savefig(OUT / "06_choqqi_ogohlantirish.png", dpi=130)
    plt.close()


def main():
    train, val, test = load("train"), load("val"), load("test")
    print(f"train {train.shape}, validation {val.shape}, test {test.shape}")

    preds = baselines(test.index)
    print("Gradiyent bustingi o'qitilmoqda...")
    boost, boost_val, info = train_boosting(train, val, test)
    print("LSTM va GRU o'qitilmoqda...")
    neural, neural_val, histories, neural_info = train_neural(train, val, test)
    preds.update(boost)
    preds.update(neural)
    preds_val = {**boost_val, **neural_val}
    info.update(neural_info)

    rows = []
    for (model, h), p in preds.items():
        row = {"model": model, "gorizont": h, **scores(test[f"y_h{h}"].values, p)}
        row.update(info.get((model, h), {}))
        rows.append(row)
    metrics = pd.DataFrame(rows).sort_values(["gorizont", "MAE"]).round(4)
    metrics.to_csv(RESULTS / "metrics.csv", index=False)
    print(metrics[["model", "gorizont", "MAE", "RMSE", "MAPE"]].to_string(index=False))
    pd.DataFrame([{"cell": c, **r} for c, hist in histories.items() for r in hist]).to_csv(
        RESULTS / "nn_history.csv", index=False)

    best24 = metrics[metrics["gorizont"] == 24].iloc[0]["model"]
    peak_kw = json.load(open(RESULTS / "cleaning_info.json"))["peak_kw"]
    peak = peak_alarm(val, test, preds_val, preds, best24, peak_kw)
    with open(RESULTS / "peak_alarm.json", "w") as f:
        json.dump(peak, f, indent=2)
    print("Cho'qqi ogohlantirishi:", peak)

    # sayt uchun: har bir prognoz maqsad vaqti bilan saqlanadi
    frames = []
    for h in HORIZONS:
        frame = pd.DataFrame({"origin": test.index, "h": h,
                              "time": test.index + pd.Timedelta(hours=h),
                              "actual": test[f"y_h{h}"].values})
        for model in ORDER:
            frame[model] = preds[(model, h)]
        frames.append(frame)
    pd.concat(frames).round(4).to_csv(RESULTS / "predictions.csv", index=False)

    plots(metrics, test, preds, histories, peak)
    print("Tayyor.")


if __name__ == "__main__":
    main()
