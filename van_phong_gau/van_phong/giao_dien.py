"""
Giao diện NiceGUI của văn phòng: cảnh 3D các bé gấu bên trái, bảng Nhân vật / Nhiệm vụ / Lịch sử bên phải.

Phần này không có unittest (là lớp vẽ); mọi quyết định nằm ở du_lieu, nhan_vien, bo_tri đã có test.
Bé gấu dựng từ khối cầu. Đặt file .glb vào thư mục mo_hinh/ và khai MO_HINH_GAU=<tên file> thì dùng mô hình đó
thay khối cầu: NiceGUI báo click trên mesh con của glTF dưới tên của chính đối tượng glTF (find_object_with_id
trong nicegui/elements/scene/src/index.mjs đi ngược lên cha), nên bấm vào mô hình vẫn chọn đúng bé gấu.

Nhiều tab trình duyệt dùng chung một file SQLite; mỗi tab tự dò thay đổi 2 giây một lần để vẽ lại.
"""
import math
import time
from pathlib import Path

from nicegui import app, run, ui

from .bo_tri import bo_tri
from .du_lieu import TEN_TRANG_THAI, TRANG_THAI, LoiVanPhong
from .nhan_vien import lam_viec

MAU_TRANG_THAI = {"moi": "blue-grey", "dang_thuc_hien": "orange", "cho_duyet": "purple", "hoan_thanh": "green",
                  "huy": "grey"}
KIEU_NHAN = ("font-size: 12px; white-space: pre-line; text-align: center; background: rgba(255,255,255,.85);"
             " padding: 2px 6px; border-radius: 6px; color: #333")


def _sang_hon(mau, he_so=0.35):
    r, g, b = (int(mau[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{int(c + (255 - c) * he_so):02x}" for c in (r, g, b))


def _ve_gau_khoi_cau(scene, o, ten):
    """Bé gấu bằng khối cầu, mặt quay về phía -y (phía camera) để thấy mặt mọi bé."""
    huong = -1
    mau = o["mau"]
    scene.sphere(0.5).move(0, 0, 0.55).scale(1, 1, 1.1).material(mau).with_name(ten)        # thân
    scene.sphere(0.38).move(0, 0, 1.3).material(mau).with_name(ten)                          # đầu
    for x in (-0.28, 0.28):
        scene.sphere(0.13).move(x, 0, 1.6).material(mau).with_name(ten)                     # tai
    scene.sphere(0.15).move(0, huong * 0.32, 1.24).material(_sang_hon(mau)).with_name(ten)  # mõm
    if o["la_boss"]:
        scene.box(0.42, 0.05, 0.09).move(0, huong * 0.35, 1.38).material("#111111").with_name(ten)  # kính râm
    else:
        for x in (-0.13, 0.13):
            scene.sphere(0.045).move(x, huong * 0.34, 1.38).material("#111111").with_name(ten)  # mắt


def dung_trang(vp, nv, thu_muc_mo_hinh=None, mo_hinh_gau=None):
    """Đăng ký trang '/'. nv: nhân viên làm việc (NhanVienGiaLap | NhanVienClaude)."""
    url_glb = None
    if thu_muc_mo_hinh and mo_hinh_gau and (Path(thu_muc_mo_hinh) / mo_hinh_gau).is_file():
        app.add_static_files("/mo_hinh", thu_muc_mo_hinh)
        url_glb = f"/mo_hinh/{mo_hinh_gau}"
    nhan_nv = f"Claude · {nv.model} · effort {nv.effort}" if nv.ten == "claude" else "Giả lập (không gọi Claude)"

    @ui.page("/", title="Văn phòng gấu")
    def trang():
        trang_thai = {"chon": None, "dau_van": None}
        dang_lam = set()          # id việc đang chờ nhân viên trả báo cáo (trong tab này)
        nhom_gau = {}             # id nhân vật -> (group, x, y, có đang làm)

        def thu(ham, *a, bao=None, **kw):
            try:
                kq = ham(*a, **kw)
            except LoiVanPhong as e:
                ui.notify(str(e), type="negative", multi_line=True)
                return None
            if bao:
                ui.notify(bao, type="positive")
            lam_moi()
            return kq

        # ------------------------------------------------------------ hộp thoại
        with ui.dialog() as hop_giao, ui.card().classes("w-[28rem]"):
            ui.label("Giao việc").classes("text-lg font-bold")
            chon_nguoi = ui.select({}, label="Cho ai").classes("w-full")
            o_tieu_de = ui.input("Tiêu đề").classes("w-full")
            o_mo_ta = ui.textarea("Mô tả (tuỳ chọn)").classes("w-full")

            def giao():
                if thu(vp.giao_viec, chon_nguoi.value, o_tieu_de.value, o_mo_ta.value, bao="Đã giao việc"):
                    o_tieu_de.value, o_mo_ta.value = "", ""
                    hop_giao.close()
            with ui.row():
                ui.button("Giao", on_click=giao)
                ui.button("Thôi", on_click=hop_giao.close).props("flat")

        def mo_giao(nhan_vat_id=None):
            chon_nguoi.options = {n["id"]: f"{n['ten']} · {n['vai_tro']}" for n in vp.danh_sach_nhan_vat()}
            chon_nguoi.value = nhan_vat_id if nhan_vat_id in chon_nguoi.options else None
            chon_nguoi.update()
            hop_giao.open()

        with ui.dialog() as hop_tra, ui.card().classes("w-[28rem]"):
            nhan_tra = ui.label().classes("text-lg font-bold")
            o_ly_do = ui.textarea("Lý do trả lại").classes("w-full")
            viec_tra = {"id": None}

            def tra():
                if thu(vp.tra_lai, viec_tra["id"], o_ly_do.value, bao="Đã trả lại"):
                    o_ly_do.value = ""
                    hop_tra.close()
            with ui.row():
                ui.button("Trả lại", on_click=tra).props("color=purple")
                ui.button("Thôi", on_click=hop_tra.close).props("flat")

        def mo_tra(v):
            viec_tra["id"] = v["id"]
            nhan_tra.text = f"Trả lại {v['ma']}: {v['tieu_de']}"
            hop_tra.open()

        async def cho_lam(viec_id):
            if viec_id in dang_lam:
                return
            dang_lam.add(viec_id)
            lam_moi()
            try:
                v = await run.io_bound(lam_viec, vp, viec_id, nv)
                ui.notify(f"{v['ma']}: {v['ten_nhan_vat']} đã nộp báo cáo, chờ Boss duyệt", type="positive")
            except LoiVanPhong as e:
                ui.notify(str(e), type="negative", multi_line=True)
            finally:
                dang_lam.discard(viec_id)
                lam_moi()

        # ------------------------------------------------------------ khung trang
        with ui.header().classes("items-center bg-amber-900"):
            ui.label("🐻 Văn phòng gấu · bản thử").classes("text-xl font-bold")
            ui.space()
            ui.chip(f"Nhân viên: {nhan_nv}", icon="smart_toy").props("outline color=white")
            nhan_tien = ui.label()
            ui.button("Giao việc", icon="add_task", on_click=lambda: mo_giao(trang_thai["chon"])) \
                .props("color=white text-color=brown-10")

        with ui.row().classes("w-full no-wrap gap-4"):
            with ui.column().classes("w-3/5"):
                scene = ui.scene(grid=(24, 24), background_color="#f5efe6").classes("w-full h-[78vh]")
                ui.label("Bấm vào một bé gấu để xem thông tin · Chuột trái xoay · Lăn chuột zoom · Chuột phải kéo") \
                    .classes("text-xs text-gray-500")
            with ui.column().classes("w-2/5"):
                with ui.tabs().classes("w-full") as tabs:
                    tab_nv = ui.tab("Nhân vật")
                    tab_viec = ui.tab("Nhiệm vụ")
                    tab_ls = ui.tab("Lịch sử")
                with ui.tab_panels(tabs, value=tab_nv).classes("w-full"):
                    with ui.tab_panel(tab_nv):
                        khung_nv = ui.column().classes("w-full")
                        ui.separator()
                        # để ngoài khung_nv: khung đó vẽ lại khi dữ liệu đổi, chữ đang gõ sẽ mất
                        with ui.expansion("Thêm nhân vật", icon="person_add").classes("w-full"):
                            o_ten = ui.input("Tên").classes("w-full")
                            o_vai_tro = ui.input("Vai trò").classes("w-full")
                            o_mo_ta_nv = ui.input("Mô tả").classes("w-full")
                            o_mau = ui.color_input("Màu lông", value="#8b5a2b").classes("w-full")
                            o_boss = ui.checkbox("Là Boss")

                            def them():
                                if thu(vp.them_nhan_vat, o_ten.value, o_vai_tro.value, o_mau.value, o_mo_ta_nv.value,
                                       o_boss.value, bao="Đã thêm nhân vật"):
                                    o_ten.value, o_vai_tro.value, o_mo_ta_nv.value = "", "", ""
                            ui.button("Thêm", on_click=them)
                    with ui.tab_panel(tab_viec):
                        with ui.tabs().props("dense").classes("w-full") as tabs_viec:
                            for tt in TRANG_THAI:
                                ui.tab(tt, TEN_TRANG_THAI[tt])
                        tabs_viec.value = "moi"
                        khung_viec = ui.column().classes("w-full")
                        tabs_viec.on_value_change(lambda: ve_viec())
                    with ui.tab_panel(tab_ls):
                        khung_ls = ui.column().classes("w-full")

        # ------------------------------------------------------------ vẽ cảnh 3D
        def ve_canh(bo):
            scene.clear()
            nhom_gau.clear()
            with scene:
                for o in bo:
                    ten = f"nv:{o['id']}"
                    huong = -1                        # bàn đặt trước mặt, phía camera
                    with scene.group().move(o["x"], o["y"], 0) as g:
                        scene.box(1.6, 0.8, 0.75).move(0, huong * 0.95, 0.375).material("#a47148").with_name(ten)
                        scene.box(0.7, 0.05, 0.45).move(0, huong * 1.1, 0.98).material("#263238").with_name(ten)
                        if url_glb:
                            scene.gltf(url_glb).rotate(math.pi / 2, 0, 0).with_name(ten)   # glTF trục y lên -> z lên
                        else:
                            _ve_gau_khoi_cau(scene, o, ten)
                        if o["id"] == trang_thai["chon"]:
                            scene.ring(0.6, 0.75, 32).move(0, 0, 0.01).material("#ff6f00")
                        scene.text(f"{o['ten']}\n{o['trang_thai']}", KIEU_NHAN).move(0, 0, 2.35)
                    nhom_gau[o["id"]] = (g, o["x"], o["y"], o["so_viec"]["dang_thuc_hien"] > 0)

        def nhun_nhay():
            """Bé gấu đang làm việc nhấp nhô nhẹ, như đang gõ phím."""
            t = time.monotonic()
            for i, (g, x, y, dang) in nhom_gau.items():
                if dang:
                    g.move(x, y, 0.06 * abs(math.sin(t * 4 + i)))

        def khi_bam(e):
            for hit in e.hits:
                if (hit.object_name or "").startswith("nv:"):
                    trang_thai["chon"] = int(hit.object_name[3:])
                    tabs.value = tab_nv
                    lam_moi()
                    return

        scene.on_click(khi_bam)

        # ------------------------------------------------------------ bảng bên phải
        def ve_nhan_vat(bo):
            khung_nv.clear()
            with khung_nv:
                chon = next((o for o in bo if o["id"] == trang_thai["chon"]), None)
                if chon:
                    nv_day_du = vp.lay_nhan_vat(chon["id"])
                    with ui.card().classes("w-full"):
                        with ui.row().classes("items-center"):
                            ui.icon("circle").style(f"color: {chon['mau']}")
                            ui.label(chon["ten"]).classes("text-lg font-bold")
                            if chon["la_boss"]:
                                ui.badge("Boss", color="brown")
                        ui.label(chon["vai_tro"]).classes("text-gray-600")
                        if nv_day_du["mo_ta"]:
                            ui.label(nv_day_du["mo_ta"]).classes("text-sm")
                        ui.label(f"Trạng thái: {chon['trang_thai']}")
                        with ui.row().classes("gap-1"):
                            for tt in TRANG_THAI:
                                if chon["so_viec"][tt]:
                                    ui.badge(f"{TEN_TRANG_THAI[tt]}: {chon['so_viec'][tt]}", color=MAU_TRANG_THAI[tt])
                        with ui.row():
                            ui.button("Giao việc", icon="add_task", on_click=lambda c=chon: mo_giao(c["id"]))
                            ui.button("Xoá", icon="delete", on_click=lambda c=chon: xoa(c)).props("flat color=red")
                else:
                    ui.label("Chưa chọn bé gấu nào. Bấm vào một bé gấu trong cảnh.").classes("text-gray-500")

                ui.separator()
                ui.label("Cả văn phòng").classes("font-bold")
                for o in bo:
                    with ui.row().classes("items-center w-full"):
                        ui.icon("circle").style(f"color: {o['mau']}")
                        ui.label(f"{o['ten']} · {o['vai_tro']}").classes("grow")
                        ui.label(o["trang_thai"]).classes("text-xs text-gray-500")
                        ui.button(icon="visibility", on_click=lambda o=o: chon_nv(o["id"])).props("flat dense")


        def chon_nv(nhan_vat_id):
            trang_thai["chon"] = nhan_vat_id
            lam_moi()

        def xoa(o):
            try:
                vp.xoa_nhan_vat(o["id"])
            except LoiVanPhong as e:
                ui.notify(str(e), type="negative", multi_line=True)
                return
            ui.notify(f"Đã xoá {o['ten']}", type="positive")
            if trang_thai["chon"] == o["id"]:
                trang_thai["chon"] = None
            lam_moi()

        def ve_viec():
            khung_viec.clear()
            tt = tabs_viec.value
            ds = vp.danh_sach_viec(tt)
            with khung_viec:
                if not ds:
                    ui.label(f"Không có việc nào ở '{TEN_TRANG_THAI[tt]}'.").classes("text-gray-500")
                for v in reversed(ds):
                    with ui.card().classes("w-full"):
                        with ui.row().classes("items-center w-full"):
                            ui.label(v["ma"]).classes("font-mono text-xs")
                            ui.badge(TEN_TRANG_THAI[v["trang_thai"]], color=MAU_TRANG_THAI[v["trang_thai"]])
                            ui.space()
                            if v["chi_phi_usd"] is not None:
                                ui.label(f"${v['chi_phi_usd']:.4f}").classes("text-xs")
                        ui.label(v["tieu_de"]).classes("font-bold")
                        ui.label(f"{v['ten_nhan_vat']} · cập nhật {v['cap_nhat_luc'].replace('T', ' ')}"
                                 + (f" · {v['mo_hinh']}" if v["mo_hinh"] else "")).classes("text-xs text-gray-500")
                        if v["mo_ta"]:
                            ui.label(v["mo_ta"]).classes("text-sm")
                        if v["bao_cao"]:
                            with ui.expansion("Báo cáo", value=v["trang_thai"] == "cho_duyet").classes("w-full"):
                                ui.markdown(v["bao_cao"])
                        with ui.row():
                            if v["id"] in dang_lam:
                                ui.spinner(size="sm")
                                ui.label("Nhân viên đang làm…").classes("text-sm")
                            elif v["trang_thai"] in ("moi", "dang_thuc_hien"):
                                ui.button("Làm việc", icon="play_arrow",
                                          on_click=lambda v=v: cho_lam(v["id"])).props("dense")
                            if v["trang_thai"] == "cho_duyet":
                                ui.button("Duyệt", icon="check", on_click=lambda v=v: thu(
                                    vp.duyet, v["id"], bao=f"Đã duyệt {v['ma']}")).props("dense color=green")
                                ui.button("Trả lại", icon="undo", on_click=lambda v=v: mo_tra(v)) \
                                    .props("dense color=purple")
                            if v["trang_thai"] in ("moi", "dang_thuc_hien", "cho_duyet") and v["id"] not in dang_lam:
                                ui.button("Huỷ", on_click=lambda v=v: thu(vp.huy, v["id"], bao=f"Đã huỷ {v['ma']}")) \
                                    .props("dense flat color=grey")

        def ve_lich_su():
            khung_ls.clear()
            ten_viec = {v["id"]: f"{v['ma']} {v['tieu_de']}" for v in vp.danh_sach_viec()}
            hang = [{"id": r["id"], "luc": r["luc"].replace("T", " "), "viec": ten_viec.get(r["viec_id"], r["viec_id"]),
                     "doi": f"{TEN_TRANG_THAI.get(r['tu'], '—')} → {TEN_TRANG_THAI[r['den']]}", "ghi_chu": r["ghi_chu"]}
                    for r in reversed(vp.lich_su()[-200:])]
            with khung_ls:
                ui.table(rows=hang, columns=[
                    {"name": "luc", "label": "Lúc", "field": "luc", "align": "left"},
                    {"name": "viec", "label": "Việc", "field": "viec", "align": "left"},
                    {"name": "doi", "label": "Đổi", "field": "doi", "align": "left"},
                    {"name": "ghi_chu", "label": "Ghi chú", "field": "ghi_chu", "align": "left"},
                ]).props("dense flat").classes("w-full")

        def dau_van():
            ls = vp.lich_su()
            return (ls[-1]["id"] if ls else 0, tuple((n["id"], n["ten"]) for n in vp.danh_sach_nhan_vat()))

        def lam_moi():
            ds_viec = vp.danh_sach_viec()
            bo = bo_tri(vp.danh_sach_nhan_vat(), ds_viec)
            if trang_thai["chon"] is None and bo:
                trang_thai["chon"] = bo[0]["id"]
            tong = sum(v["chi_phi_usd"] or 0 for v in ds_viec)
            nhan_tien.text = f"Tổng chi phí: ${tong:.4f}"
            ve_canh(bo)
            ve_nhan_vat(bo)
            ve_viec()
            ve_lich_su()
            trang_thai["dau_van"] = dau_van()

        def do_thay_doi():
            if dau_van() != trang_thai["dau_van"]:
                lam_moi()

        scene.move_camera(x=0, y=-8.5, z=6.5, look_at_x=0, look_at_y=0.5, look_at_z=0.8, duration=0)
        lam_moi()
        ui.timer(2.0, do_thay_doi)
        ui.timer(0.2, nhun_nhay)
