"""
Hai cánh cửa của văn phòng: một dẫn tới AIRI, một dẫn tới trò chơi lịch sử "Loạn thế phân tranh".

    cửa AIRI       AIRI_URL, mặc định AIRI web chính thức. AIRI web (apps/stage-web) dùng createWebHistory() và
                   không đặt base nên phải chạy ở gốc tên miền của nó; vì thế cửa chỉ dẫn tới một địa chỉ,
                   văn phòng không tự phát AIRI.
    cửa trò chơi   GAME_URL (trò chơi chạy ở nơi khác, vd server riêng của vir_pet) > GAME_DIR (thư mục repo
                   vir_pet) > thư mục vir_pet nằm cạnh van_phong_gau (bản checkout chính của airi có sẵn).
                   Có thư mục thì gắn trang /game vào CHÍNH tiến trình văn phòng (một tiến trình, một cổng).

Trước kia trò chơi nằm trong AIRI web (iframe /game?embed=airi, nhánh feat/history-game-web); giờ nó đứng riêng
sau cánh cửa: gọi dung_server(thư mục, None), trang /game tự phát giọng đọc.

Call stack (chay.py, trước ui.run):

    chuan_bi_cua(env, goc)
      -> cau_hinh_cua(env, goc)          {"airi": {...}, "tro_choi": {...}}; khai sai -> ValueError
      -> gan_tro_choi(thu_muc)           chỉ khi tro_choi.kieu == "trong"; lỗi -> cửa thành "chua_co"
"""
import importlib
import logging
import sys
from pathlib import Path

log = logging.getLogger("van_phong.cua")

AIRI_MAC_DINH = "https://airi.moeru.ai"
FILE_TRO_CHOI = ("lichsu/web.py", "noidung/chuong.json")
GOI_Y = "khai GAME_DIR=<thư mục vir_pet> hoặc GAME_URL=<địa chỉ trò chơi> trong .env"


def _thieu(thu_muc):
    return [f for f in FILE_TRO_CHOI if not (Path(thu_muc) / f).is_file()]


def _tro_choi(kieu, url=None, **them):
    return {"nhan": "Trò chơi lịch sử", "kieu": kieu, "url": url, **them}


def cau_hinh_cua(env, goc):
    """goc: thư mục van_phong_gau. Mỗi cửa: {nhan, kieu ("url" | "trong" | "chua_co"), url, thu_muc?, goi_y?}."""
    airi = (env.get("AIRI_URL") or "").strip() or AIRI_MAC_DINH
    if not airi.startswith(("http://", "https://")):
        raise ValueError(f"AIRI_URL phải bắt đầu bằng http:// hoặc https://, nhận '{airi}'")
    ket_qua = {"airi": {"nhan": "AIRI", "kieu": "url", "url": airi}}

    game_url = (env.get("GAME_URL") or "").strip()
    game_dir = (env.get("GAME_DIR") or "").strip()
    if game_url:
        if not game_url.startswith(("http://", "https://", "/")):
            raise ValueError(f"GAME_URL phải bắt đầu bằng http://, https:// hoặc /, nhận '{game_url}'")
        ket_qua["tro_choi"] = _tro_choi("url", game_url)
    elif game_dir:
        thieu = _thieu(game_dir)
        if thieu:
            raise ValueError(f"GAME_DIR={game_dir} không phải thư mục trò chơi vir_pet (thiếu {', '.join(thieu)})")
        ket_qua["tro_choi"] = _tro_choi("trong", "/game", thu_muc=str(Path(game_dir).resolve()))
    else:
        canh_ben = Path(goc).resolve().parent / "vir_pet"
        thieu = _thieu(canh_ben) if canh_ben.is_dir() else None
        if thieu is None:
            ket_qua["tro_choi"] = _tro_choi("chua_co", goi_y=f"chưa có trò chơi: {GOI_Y}")
        elif thieu:
            ket_qua["tro_choi"] = _tro_choi("chua_co", goi_y=f"chưa có trò chơi: {canh_ben} thiếu "
                                                             f"{', '.join(thieu)}; {GOI_Y}")
        else:
            ket_qua["tro_choi"] = _tro_choi("trong", "/game", thu_muc=str(canh_ben))
    return ket_qua


def gan_tro_choi(thu_muc):
    """Nạp gói lichsu của vir_pet rồi đăng ký /game, /voice, /amthanh, /chandung vào app NiceGUI đang chạy văn phòng.
    dung_server(goc, None) tự thêm route "/" chuyển sang /game; "/" là văn phòng nên bỏ route đó.
    Trả danh sách đường dẫn đã gắn."""
    import nicegui                                   # đọc nicegui.app lúc gọi (test thay bằng app giả)
    app = nicegui.app
    thu_muc = str(Path(thu_muc).resolve())
    for ten in [m for m in sys.modules if m == "lichsu" or m.startswith("lichsu.")]:
        del sys.modules[ten]                         # gói lichsu khác (lần nạp trước) không được che bản này
    sys.path.insert(0, thu_muc)
    try:
        web = importlib.import_module("lichsu.web")
    finally:
        sys.path.remove(thu_muc)                     # import con trong gói đi theo __path__, không cần sys.path
    truoc = {id(r) for r in app.routes}
    web.dung_server(Path(thu_muc), None)
    them = [r for r in app.routes if id(r) not in truoc]
    for r in them:
        if getattr(r, "path", None) == "/":
            app.routes.remove(r)
    return [r.path for r in them if getattr(r, "path", None) != "/"]


def chuan_bi_cua(env, goc):
    """cau_hinh_cua rồi gắn trò chơi nếu có thư mục. Gắn lỗi thì chỉ đóng cửa trò chơi, văn phòng vẫn chạy."""
    cua = cau_hinh_cua(env, goc)
    tc = cua["tro_choi"]
    if tc["kieu"] == "trong":
        try:
            duong_dan = gan_tro_choi(tc["thu_muc"])
            log.info("[cửa] đã gắn trò chơi từ %s: %s", tc["thu_muc"], ", ".join(duong_dan))
        except Exception as e:                       # repo khác, lỗi gì cũng chỉ được đóng một cánh cửa
            log.warning("[cửa] không nạp được trò chơi từ %s: %s", tc["thu_muc"], e)
            cua["tro_choi"] = _tro_choi("chua_co", goi_y=f"không nạp được trò chơi từ {tc['thu_muc']}: "
                                                          f"{type(e).__name__}: {e}")
    return cua
