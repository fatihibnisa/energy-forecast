# Brauzer (Pyodide) uchun moslash: oqimlar yo'q, torch va shap kutubxonalari yo'q.
import json
import os
import sys
import threading
import traceback
import types
from urllib.parse import unquote

import anyio.to_thread


async def _run_sync(func, *args, **kwargs):
    return func(*args)


anyio.to_thread.run_sync = _run_sync
threading.Thread.start = lambda self: None          # papka kuzatuvchisi brauzerda kerak emas


class _Anything:
    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return _Anything()

    def __getattr__(self, name):
        return _Anything()


def _module(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    m.__getattr__ = lambda attr: _Anything()
    sys.modules[name] = m
    return m


functional = _module("torch.nn.functional")
nn = _module("torch.nn", Module=type("Module", (), {"__init__": lambda self, *a, **k: None}), functional=functional)
_module("torch", nn=nn, get_num_threads=lambda: 1, set_num_threads=lambda n: None, no_grad=lambda: (lambda f: f))


class TreeExplainer:
    """shap o'rniga: LightGBM ning o'z TreeSHAP hisobi (pred_contrib)."""

    def __init__(self, model, *a, **k):
        self.model = model
        self.expected_value = 0.0

    def shap_values(self, X):
        contrib = self.model.booster_.predict(X, pred_contrib=True)
        self.expected_value = float(contrib[0, -1])
        return contrib[:, :-1]


_module("shap", TreeExplainer=TreeExplainer)

os.chdir("/demo/Kod/4_interfeys")
sys.path.insert(0, "/demo/Kod/4_interfeys")
import app as site  # noqa: E402

if "generators" in sys.modules:                     # PyTorch talab qiladigan modellar demoda yo'q
    from fastapi import HTTPException

    def _no_torch(self, *a, **k):
        raise HTTPException(400, "Demo versiyada CTGAN va TVAE ishlamaydi (PyTorch kerak). Gauss kopulasi yoki DP modelini tanlang.")

    for cls in ("CTGAN", "TVAE"):
        getattr(sys.modules["generators"], cls).fit = _no_torch


async def handle(method, path, query, body, ctype):
    data = body.to_bytes()
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
             "path": unquote(path), "raw_path": path.encode(), "query_string": query.encode(), "root_path": "",
             "headers": [(b"content-type", ctype.encode()), (b"content-length", str(len(data)).encode())],
             "server": ("demo", 80), "client": ("demo", 1)}
    sent = False
    out = {"status": 500, "headers": [], "body": bytearray()}

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": data, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            out["status"] = message["status"]
            out["headers"] = [[k.decode("latin-1"), v.decode("latin-1")] for k, v in message["headers"]]
        elif message["type"] == "http.response.body":
            out["body"] += message.get("body", b"")

    try:
        await site.app(scope, receive, send)
    except Exception as exc:                        # xato sahifada ko'rinsin
        traceback.print_exc()
        out = {"status": 500, "headers": [["content-type", "application/json"]],
               "body": json.dumps({"detail": str(exc), "xato": str(exc)}).encode()}
    return [out["status"], out["headers"], bytes(out["body"])]
