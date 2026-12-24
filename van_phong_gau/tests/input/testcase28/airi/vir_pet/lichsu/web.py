"""Bản GIẢ của vir_pet lichsu/web.py cho test: ghi lại lời gọi, thêm route giống bản thật
(/voice, /amthanh, /chandung, /game; không có AIRI dist thì thêm "/" chuyển sang /game)."""
from types import SimpleNamespace

from nicegui import app


def dung_server(goc, airi_dist=None):
    app.goi.append({"goc": str(goc), "airi_dist": airi_dist})
    for duong_dan in ("/voice", "/amthanh", "/chandung", "/game"):
        app.routes.append(SimpleNamespace(path=duong_dan, name="vir_pet"))
    if not airi_dist:
        app.routes.append(SimpleNamespace(path="/", name="ve_game"))
