"""
Tính vị trí bàn và chữ trạng thái của từng bé gấu cho cảnh 3D, tách khỏi NiceGUI để test được.

Mặt sàn là mặt phẳng x–y (trục z hướng lên, như mặc định của ui.scene). Boss ngồi hàng trước y = -3,
nhân viên xếp hàng 3 người từ y = 1, mỗi hàng cách nhau 3 đơn vị.
"""
from .du_lieu import TRANG_THAI

KHOANG_CACH = 3
SO_COT = 3
# chữ trạng thái -> hoạt ảnh gau.js chạy khi không có lệnh tay; Boss rảnh mà có báo cáo chờ thì doc_bao_cao
HANH_DONG = {"Đang làm việc": "go_phim", "Chờ Boss duyệt": "chong_cam", "Có việc mới": "vay_tay", "Rảnh": "nghi"}


def trang_thai_hien(so_viec):
    if so_viec["dang_thuc_hien"]:
        return "Đang làm việc"
    if so_viec["cho_duyet"]:
        return "Chờ Boss duyệt"
    if so_viec["moi"]:
        return "Có việc mới"
    return "Rảnh"


def bo_tri(nhan_vat, viec):
    """nhan_vat: danh sách như VanPhong.danh_sach_nhan_vat; viec: các dict có nhan_vat_id, trang_thai.
    Việc của nhân vật không có trong danh sách (đã xoá) bị bỏ qua."""
    dem = {nv["id"]: dict.fromkeys(TRANG_THAI, 0) for nv in nhan_vat}
    for v in viec:
        if v["nhan_vat_id"] in dem:
            dem[v["nhan_vat_id"]][v["trang_thai"]] += 1
    cho_duyet = sum(d["cho_duyet"] for d in dem.values())

    boss = sorted((nv for nv in nhan_vat if nv["la_boss"]), key=lambda nv: nv["id"])
    nhan_vien = sorted((nv for nv in nhan_vat if not nv["la_boss"]), key=lambda nv: nv["id"])
    ket_qua = []
    for i, nv in enumerate(boss):
        x = KHOANG_CACH * (i - (len(boss) - 1) / 2)
        tt = trang_thai_hien(dem[nv["id"]])
        hd = HANH_DONG[tt]
        if tt == "Rảnh" and cho_duyet:
            tt, hd = f"{cho_duyet} báo cáo chờ duyệt", "doc_bao_cao"
        ket_qua.append(_o(nv, x, -KHOANG_CACH, tt, hd, dem[nv["id"]]))
    for i, nv in enumerate(nhan_vien):
        hang, cot = divmod(i, SO_COT)
        tt = trang_thai_hien(dem[nv["id"]])
        ket_qua.append(_o(nv, (cot - 1) * KHOANG_CACH, 1 + hang * KHOANG_CACH, tt, HANH_DONG[tt], dem[nv["id"]]))
    return ket_qua


def _o(nv, x, y, trang_thai, hanh_dong, so_viec):
    x = int(x) if float(x).is_integer() else x
    return {"id": nv["id"], "ten": nv["ten"], "vai_tro": nv["vai_tro"], "mau": nv["mau"], "la_boss": nv["la_boss"],
            "x": x, "y": y, "trang_thai": trang_thai, "hanh_dong": hanh_dong, "so_viec": so_viec}
