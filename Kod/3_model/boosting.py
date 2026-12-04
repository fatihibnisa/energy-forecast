"""Gradiyent bustingi modellari (LightGBM, XGBoost) va bazaviy prognozlar."""
import time

import joblib
import pandas as pd
from lightgbm import LGBMRegressor, early_stopping
from xgboost import XGBRegressor

from config import HORIZONS, MODELS, PROCESSED, SEED


def feature_columns(columns, h):
    base = [c for c in columns if c.startswith(("lag", "mean", "std", "max24"))]
    future = [c for c in columns if c.endswith(f"_h{h}") and not c.startswith("y_")]
    return base + future


def baselines(index):
    """Naive: oxirgi ma'lum qiymat. Mavsumiy naive: o'tgan haftaning shu soati."""
    y = pd.read_csv(PROCESSED / "hourly.csv", index_col=0, parse_dates=True)["y"]
    preds = {}
    for h in HORIZONS:
        preds[("Naive", h)] = y.reindex(index).values
        preds[("Mavsumiy naive", h)] = y.shift(168 - h).reindex(index).values
    return preds


def train_boosting(train, val, test):
    preds, preds_val, info = {}, {}, {}
    for h in HORIZONS:
        cols = feature_columns(train.columns, h)
        target = f"y_h{h}"

        start = time.time()
        lgbm = LGBMRegressor(n_estimators=2000, learning_rate=0.03, num_leaves=63, subsample=0.8,
                             subsample_freq=1, colsample_bytree=0.8, random_state=SEED, verbose=-1)
        lgbm.fit(train[cols], train[target], eval_set=[(val[cols], val[target])],
                 callbacks=[early_stopping(100, verbose=False)])
        preds[("LightGBM", h)] = lgbm.predict(test[cols])
        preds_val[("LightGBM", h)] = lgbm.predict(val[cols])
        info[("LightGBM", h)] = {"iters": lgbm.best_iteration_, "sec": round(time.time() - start, 1)}
        joblib.dump({"model": lgbm, "features": cols}, MODELS / f"lightgbm_h{h}.joblib")

        start = time.time()
        xgb = XGBRegressor(n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8,
                           colsample_bytree=0.8, tree_method="hist", early_stopping_rounds=100,
                           random_state=SEED, n_jobs=-1)
        xgb.fit(train[cols], train[target], eval_set=[(val[cols], val[target])], verbose=False)
        preds[("XGBoost", h)] = xgb.predict(test[cols])
        preds_val[("XGBoost", h)] = xgb.predict(val[cols])
        info[("XGBoost", h)] = {"iters": int(xgb.best_iteration), "sec": round(time.time() - start, 1)}
        joblib.dump({"model": xgb, "features": cols}, MODELS / f"xgboost_h{h}.joblib")
        print(f"  h={h}: LightGBM {info[('LightGBM', h)]}, XGBoost {info[('XGBoost', h)]}")

        if h == 24:
            importance = pd.Series(lgbm.feature_importances_, index=cols).sort_values(ascending=False)
            importance.to_csv(PROCESSED.parent.parent / "results" / "importance_lgbm_h24.csv", header=["gain"])
    return preds, preds_val, info
