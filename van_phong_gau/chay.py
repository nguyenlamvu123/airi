"""
Chạy bản thử "Văn phòng gấu": một tiến trình NiceGUI, một file SQLite.

Call stack:

    chay.py
      -> VanPhong(du_lieu/van_phong.db).tao_mau()   (lần đầu: 2 bé gấu Boss + SEO)
      -> chon_nhan_vien(os.environ)                 (chỉ để kiểm env ngay lúc khởi động; sai thì dừng)
      -> cua.chuan_bi_cua(os.environ, GOC)          (cửa AIRI / trò chơi; gắn /game của vir_pet nếu có)
      -> giao_dien.dung_trang                       (đăng ký trang /; khung chọn nhân viên, mặc định NHAN_VIEN
                                                     hoặc opencode)
      -> nicegui.ui.run                             (uvicorn)

Cấu hình qua .env cạnh file này hoặc biến môi trường (đều tuỳ chọn), xem README.md.

Chạy:  .venv/bin/python chay.py      rồi mở http://127.0.0.1:8080
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from nicegui import ui

from van_phong.cua import chuan_bi_cua
from van_phong.du_lieu import VanPhong
from van_phong.giao_dien import dung_trang
from van_phong.nhan_vien import chon_nhan_vien

GOC = Path(__file__).resolve().parent

if __name__ in {"__main__", "__mp_main__"}:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    load_dotenv(GOC / ".env")
    vp = VanPhong(os.getenv("VAN_PHONG_DB") or GOC / "du_lieu" / "van_phong.db")
    vp.tao_mau()
    thu_muc_viec = Path(os.environ["THU_MUC_VIEC"]) if os.getenv("THU_MUC_VIEC") else None
    chon_nhan_vien(os.environ, thu_muc_viec)
    cua = chuan_bi_cua(os.environ, GOC)
    dung_trang(vp, dict(os.environ), thu_muc_viec, GOC / "mo_hinh", os.getenv("MO_HINH_GAU"), cua)
    ui.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8080")), title="Văn phòng gấu",
           reload=False, show=False)
