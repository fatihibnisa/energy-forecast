"""LSTM va GRU neyron tarmoqlari: oxirgi 168 soatdan keyingi 1, 24 va 168 soatni prognozlash."""
import os
import time

import numpy as np
import pandas as pd
import torch
from torch import nn

from config import HORIZONS, MODELS, PROCESSED, SEED, WINDOW

INPUTS = ["y", "temp", "humidity", "hour_sin", "hour_cos", "dow_sin", "dow_cos", "weekend", "holiday"]
torch.set_num_threads(os.cpu_count() or 4)


class Forecaster(nn.Module):
    def __init__(self, cell, n_inputs, hidden=64):
        super().__init__()
        rnn = nn.LSTM if cell == "LSTM" else nn.GRU
        self.rnn = rnn(n_inputs, hidden, num_layers=1, batch_first=True)
        self.head = nn.Linear(hidden, len(HORIZONS))

    def forward(self, x):
        out, _ = self.rnn(x)
        return self.head(out[:, -1])          # oxirgi qadamdagi holatdan 3 ta prognoz


def make_windows(train_index, val_index, test_index):
    """Har bir t uchun [t-167 .. t] oynasini va t+1, t+24, t+168 maqsadlarini tuzadi."""
    hourly = pd.read_csv(PROCESSED / "hourly.csv", index_col=0, parse_dates=True)
    train_part = hourly.loc[:train_index[-1]]
    mean, std = train_part[INPUTS].mean(), train_part[INPUTS].std().replace(0, 1)
    scaled = ((hourly[INPUTS] - mean) / std).fillna(0).to_numpy(np.float32)
    y = hourly["y"].to_numpy(np.float32)
    position = pd.Series(np.arange(len(hourly)), index=hourly.index)

    def build(index):
        pos = position.reindex(index).to_numpy()
        X = np.stack([scaled[p - WINDOW + 1:p + 1] for p in pos])
        Y = np.stack([y[pos + h] for h in HORIZONS], axis=1)
        return torch.tensor(X), torch.tensor((Y - mean["y"]) / std["y"], dtype=torch.float32)

    return build(train_index), build(val_index), build(test_index), (mean["y"], std["y"])


def fit(cell, data, epochs=12, patience=2, batch=256):
    torch.manual_seed(SEED)
    (X_tr, Y_tr), (X_va, Y_va) = data
    # o'qitishni tezlashtirish uchun har ikkinchi soatdagi oyna olinadi (qo'shni oynalar deyarli bir xil)
    X_tr, Y_tr = X_tr[::2], Y_tr[::2]
    model = Forecaster(cell, X_tr.shape[2])
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.MSELoss()
    history, best, best_state, wait = [], float("inf"), None, 0

    for epoch in range(epochs):
        model.train()
        order = torch.randperm(len(X_tr))
        total = 0.0
        for i in range(0, len(order), batch):
            idx = order[i:i + batch]
            optimizer.zero_grad()
            loss = loss_fn(model(X_tr[idx]), Y_tr[idx])
            loss.backward()
            optimizer.step()
            total += loss.item() * len(idx)
        model.eval()
        with torch.no_grad():
            val_loss = loss_fn(model(X_va), Y_va).item()
        history.append({"epoch": epoch + 1, "train": total / len(X_tr), "val": val_loss})
        print(f"  {cell} epoch {epoch + 1}: train {total / len(X_tr):.4f}  val {val_loss:.4f}")
        if val_loss < best:                      # erta to'xtatish (early stopping)
            best, best_state, wait = val_loss, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            wait += 1
            if wait >= patience:
                break
    model.load_state_dict(best_state)
    return model, history


def train_neural(train, val, test):
    tr, va, te, (mean_y, std_y) = make_windows(train.index, val.index, test.index)
    preds, preds_val, histories, info = {}, {}, {}, {}
    for cell in ["LSTM", "GRU"]:
        start = time.time()
        model, history = fit(cell, (tr, va))
        model.eval()
        with torch.no_grad():
            out = model(te[0]).numpy() * std_y + mean_y
            out_val = model(va[0]).numpy() * std_y + mean_y
        for i, h in enumerate(HORIZONS):
            preds[(cell, h)] = out[:, i]
            preds_val[(cell, h)] = out_val[:, i]
            info[(cell, h)] = {"epochs": len(history), "sec": round(time.time() - start, 1)}
        histories[cell] = history
        torch.save(model.state_dict(), MODELS / f"{cell.lower()}.pt")
    return preds, preds_val, histories, info
