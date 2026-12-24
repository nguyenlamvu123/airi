"""
Giao diện NiceGUI của văn phòng: cảnh 3D các bé gấu bên trái, bảng Nhân vật / Nhiệm vụ / Lịch sử bên phải.

Phần này không có unittest (là lớp vẽ); mọi quyết định nằm ở du_lieu, nhan_vien, tac_tu, bo_tri đã có test.
Bé gấu là đối tượng 3D tự viết (hinh_gau.Gau + gau.js): hoạt ảnh chạy trong trình duyệt, Python chỉ ra lệnh.
Gấu được giữ nguyên giữa các lần làm mới (chỉ đổi hành động, nhãn, vị trí) để hoạt ảnh và việc đi lại không
bị cắt ngang. Đặt file .glb vào mo_hinh/ và khai MO_HINH_GAU=<tên file> thì gau.js nạp mô hình đó; click trên
mesh con vẫn về đúng bé gấu (find_object_with_id trong nicegui/elements/scene/src/index.mjs đi ngược lên cha).

Khung "Nhân viên làm bằng" chọn ai làm việc khi bấm "Làm việc": OpenCode (mặc định), Claude Code, Claude API,
Giả lập. Nhân viên dựng lần đầu khi được dùng rồi giữ lại cho mọi tab.

Bức tường sau có ba cánh cửa (cua.py, hinh_cua.Cua + cua.js): bấm vào thì cửa mở rồi chuyển trang sang AIRI, trang
tuyển dụng, hoặc trò chơi lịch sử (/game, gắn vào cùng tiến trình). Cửa "chua_co" chỉ hiện gợi ý cách khai; cửa có
kiem_tra (địa chỉ trên máy này) được hỏi thử bằng con_song trước, chưa chạy thì hiện goi_y_khi_tat. Ba nút trên thanh
trên làm việc y như bấm cửa, phòng khi xoay camera không thấy cửa.

Nhiều tab trình duyệt dùng chung một file SQLite; mỗi tab tự dò thay đổi 2 giây một lần để vẽ lại.
"""
import math
import shutil
from pathlib import Path

from nicegui import app, run, ui

from .bo_tri import bo_tri
from .cua import con_song
from .du_lieu import TEN_TRANG_THAI, TRANG_THAI, LoiVanPhong
from .hinh_cua import Cua
from .hinh_gau import DI_TOI, HANH_DONG_TAY, Gau
from .nhan_vien import LOAI_NHAN_VIEN, chon_nhan_vien, lam_viec, thu_muc_viec_mac_dinh

MAU_TRANG_THAI = {"moi": "blue-grey", "dang_thuc_hien": "orange", "cho_duyet": "purple", "hoan_thanh": "green",
                  "huy": "grey"}
KIEU_NHAN = ("font-size: 12px; white-space: pre-line; text-align: center; background: rgba(255,255,255,.85);"
             " padding: 2px 6px; border-radius: 6px; color: #333")
TEN_LOAI = {"opencode": "OpenCode", "claudecode": "Claude Code", "claude": "Claude API",
            "gia_lap": "Giả lập (không tốn tiền)"}
LENH_CLI = {"opencode": "opencode", "claudecode": "claude"}
DIEM = {"sofa": [7.5, -1.0], "ca_phe": [-7.5, -1.2]}     # chỗ gấu đứng trước sofa / máy cà phê (toạ độ thế giới)
# cửa: (khoá trong cấu hình cửa, x trên tường sau, màu cánh, màu tấm sáng phía sau, biểu tượng nút)
CUA = (("airi", -4.5, "#7e57c2", "#f3e5f5", "face_3"), ("tuyen_dung", 0, "#1e88e5", "#e3f2fd", "work"),
       ("tro_choi", 4.5, "#8d6e63", "#f4ecdc", "castle"))
TUONG_Y = 7.5


def _nhan_loai(loai):
    ten = TEN_LOAI[loai]
    if loai in LENH_CLI and not shutil.which(LENH_CLI[loai]):
        ten += " (chưa cài)"
    return ten


def _ve_trang_tri(scene):
    with scene.group().move(7.5, -0.3, 0):                                     # sofa
        scene.box(2.6, 0.9, 0.45).move(0, 0, 0.225).material("#5c6bc0")
        scene.box(2.6, 0.3, 0.9).move(0, 0.45, 0.45).material("#3f51b5")
        for x in (-1.3, 1.3):
            scene.box(0.3, 0.9, 0.65).move(x, 0, 0.325).material("#3f51b5")
    with scene.group().move(-7.5, -0.3, 0):                                    # tủ + máy cà phê
        scene.box(1.2, 0.7, 0.9).move(0, 0, 0.45).material("#8d6e63")
        scene.box(0.5, 0.4, 0.6).move(0, 0, 1.2).material("#37474f")
        scene.cylinder(0.08, 0.07, 0.16, 16).rotate(math.pi / 2, 0, 0).move(0.12, -0.25, 0.98).material("#ffffff")
    for x, y in ((9, 4), (-9, 4)):                                             # chậu cây
        with scene.group().move(x, y, 0):
            scene.cylinder(0.35, 0.28, 0.6, 16).rotate(math.pi / 2, 0, 0).move(0, 0, 0.3).material("#a1887f")
            scene.sphere(0.6).move(0, 0, 1.1).material("#66bb6a")


def dung_trang(vp, env, thu_muc_viec=None, thu_muc_mo_hinh=None, mo_hinh_gau=None, cua=None):
    """Đăng ký trang '/'. env: biến môi trường cho chon_nhan_vien (NHAN_VIEN là lựa chọn mặc định của khung).
    cua: kết quả cua.chuan_bi_cua ({"airi": ..., "tro_choi": ...}); None = không vẽ cửa."""
    cua = cua or {}
    url_glb = ""
    if thu_muc_mo_hinh and mo_hinh_gau and (Path(thu_muc_mo_hinh) / mo_hinh_gau).is_file():
        app.add_static_files("/mo_hinh", thu_muc_mo_hinh)
        url_glb = f"/mo_hinh/{mo_hinh_gau}"
    thu_muc_viec = Path(thu_muc_viec or thu_muc_viec_mac_dinh())
    mac_dinh = (env.get("NHAN_VIEN") or "").strip().lower() or "opencode"
    da_tao = {}

    def lay_nhan_vien(loai):
        if loai not in da_tao:
            da_tao[loai] = chon_nhan_vien({**env, "NHAN_VIEN": loai}, thu_muc_viec)
        return da_tao[loai]

    @ui.page("/", title="Văn phòng gấu")
    def trang():
        trang_thai = {"chon": None, "dau_van": None, "tu_song": True}
        # nút bấm nằm trong khung được vẽ lại; sau await phải báo vào ngữ cảnh của cả trang, không phải của nút
        trang_nay = ui.context.client
        dang_lam = set()          # id việc đang chờ nhân viên trả báo cáo (trong tab này)
        gau_map = {}              # id nhân vật -> {nhom, gau, nhan, vong, x, y, mau, la_boss, chu}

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
            loai = chon_loai.value
            try:
                nv = lay_nhan_vien(loai)
            except Exception as e:          # env sai, hoặc SDK không dựng được client: hiện lên, không làm sập trang
                ui.notify(f"Không dựng được nhân viên {TEN_LOAI[loai]}: {e}", type="negative", multi_line=True)
                return
            dang_lam.add(viec_id)
            lam_moi()
            try:
                v = await run.io_bound(lam_viec, vp, viec_id, nv)
                with trang_nay:
                    ui.notify(f"{v['ma']}: {v['ten_nhan_vat']} ({TEN_LOAI[loai]}) đã nộp báo cáo, chờ Boss duyệt",
                              type="positive")
            except LoiVanPhong as e:
                with trang_nay:
                    ui.notify(str(e), type="negative", multi_line=True)
            finally:
                dang_lam.discard(viec_id)
                with trang_nay:
                    lam_moi()

        def duyet(v):
            if thu(vp.duyet, v["id"], bao=f"Đã duyệt {v['ma']}") and v["nhan_vat_id"] in gau_map:
                gau_map[v["nhan_vat_id"]]["gau"].lam("nhay_mung", 3)

        cua_3d = {}

        async def qua_cua(ten):
            c = cua[ten]
            if c["kieu"] == "chua_co":
                ui.notify(f"Cửa {c['nhan']}: {c['goi_y']}", type="warning", multi_line=True)
                return
            if c.get("kiem_tra") and not await run.io_bound(con_song, c["url"]):
                with trang_nay:
                    ui.notify(f"Cửa {c['nhan']}: {c['goi_y_khi_tat']}", type="warning", multi_line=True)
                return
            with trang_nay:
                cua_3d[ten].mo()
                ui.notify(f"Mở cửa {c['nhan']}…")
                ui.timer(0.9, lambda: ui.navigate.to(c["url"]), once=True)   # chờ cánh cửa mở xong

        def bat_tu_song(e):
            trang_thai["tu_song"] = e.value
            for g in gau_map.values():
                g["gau"].dat_tu_song(e.value)

        # ------------------------------------------------------------ khung trang
        with ui.header().classes("items-center bg-amber-900 gap-4"):
            ui.label("🐻 Văn phòng gấu · bản thử").classes("text-xl font-bold")
            ui.space()
            chon_loai = ui.select({loai: _nhan_loai(loai) for loai in LOAI_NHAN_VIEN},
                                  value=mac_dinh if mac_dinh in LOAI_NHAN_VIEN else "opencode",
                                  label="Nhân viên làm bằng").props("dark dense outlined").classes("w-60")
            ui.switch("Tự sinh hoạt", value=True, on_change=bat_tu_song).props("dark color=amber")
            for ten, _x, _mau, _sau, bieu_tuong in CUA:
                if ten in cua:
                    ui.button(icon=bieu_tuong, on_click=lambda ten=ten: qua_cua(ten)).props("flat round color=white") \
                        .tooltip(f"Cửa {cua[ten]['nhan']}")
            nhan_tien = ui.label()
            ui.button("Giao việc", icon="add_task", on_click=lambda: mo_giao(trang_thai["chon"])) \
                .props("color=white text-color=brown-10")

        with ui.row().classes("w-full no-wrap gap-4"):
            with ui.column().classes("w-3/5"):
                scene = ui.scene(grid=(24, 24), background_color="#f5efe6", fps=30).classes("w-full h-[78vh]")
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

        with scene:
            _ve_trang_tri(scene)
            if cua:
                scene.box(22, 0.2, 3.2).move(0, TUONG_Y + 0.25, 1.6).material("#efe4d2")      # tường sau
            for ten, x, mau, mau_sau, _bieu_tuong in CUA:
                if ten not in cua:
                    continue
                c = cua[ten]
                with Cua(mau, mau_sau).move(x, TUONG_Y, 0).with_name(f"cua:{ten}") as cua_3d[ten]:
                    scene.text(f"🚪 {c['nhan']}" + ("\n(chưa có)" if c["kieu"] == "chua_co" else ""), KIEU_NHAN) \
                        .move(0, 0, 2.95)

        # ------------------------------------------------------------ cảnh 3D: giữ gấu, chỉ cập nhật phần đổi
        def tao_gau(o):
            ten, chu = f"nv:{o['id']}", f"{o['ten']}\n{o['trang_thai']}"
            with scene:
                with scene.group().move(o["x"], o["y"], 0) as nhom:
                    scene.box(1.6, 0.8, 0.75).move(0, -0.95, 0.375).material("#a47148").with_name(ten)   # bàn
                    scene.box(0.7, 0.05, 0.45).move(0, -1.1, 0.98).material("#263238").with_name(ten)    # màn hình
                    gau = Gau(o["mau"], o["la_boss"], o["hanh_dong"], url_glb, DIEM, trang_thai["tu_song"]) \
                        .with_name(ten)
                    with gau:                       # con của gấu: đi theo gấu khi gấu đi lại
                        vong = scene.ring(0.6, 0.75, 32).move(0, 0, 0.02).material("#ff6f00").with_name(ten)
                        vong.visible(o["id"] == trang_thai["chon"])
                        nhan = scene.text(chu, KIEU_NHAN).move(0, 0, 2.35)
            return {"nhom": nhom, "gau": gau, "nhan": nhan, "vong": vong, "x": o["x"], "y": o["y"],
                    "mau": o["mau"], "la_boss": o["la_boss"], "chu": chu}

        def ve_canh(bo):
            con = set()
            for o in bo:
                con.add(o["id"])
                g = gau_map.get(o["id"])
                if g and (g["mau"], g["la_boss"]) != (o["mau"], o["la_boss"]):
                    g["nhom"].delete()
                    g = None
                if g is None:
                    gau_map[o["id"]] = tao_gau(o)
                    continue
                if (g["x"], g["y"]) != (o["x"], o["y"]):
                    g["nhom"].move(o["x"], o["y"], 0)
                    g["x"], g["y"] = o["x"], o["y"]
                g["gau"].dat_hanh_dong(o["hanh_dong"])
                chu = f"{o['ten']}\n{o['trang_thai']}"
                if chu != g["chu"]:
                    g["nhan"].delete()
                    with scene, g["gau"]:
                        g["nhan"] = scene.text(chu, KIEU_NHAN).move(0, 0, 2.35)
                    g["chu"] = chu
                g["vong"].visible(o["id"] == trang_thai["chon"])
            for nhan_vat_id in set(gau_map) - con:
                gau_map.pop(nhan_vat_id)["nhom"].delete()

        async def khi_bam(e):
            for hit in e.hits:
                if (hit.object_name or "").startswith("cua:"):
                    await qua_cua(hit.object_name[4:])
                    return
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
                    gau = gau_map[chon["id"]]["gau"]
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
                        with ui.expansion("Hành động", icon="pets", value=True).classes("w-full"):
                            with ui.row().classes("gap-1"):
                                for hd, nhan, giay in HANH_DONG_TAY:
                                    ui.button(nhan, on_click=lambda hd=hd, giay=giay, g=gau: g.lam(hd, giay)) \
                                        .props("dense flat no-caps")
                            with ui.row().classes("gap-1"):
                                for diem, nhan, hd, giay in DI_TOI:
                                    ui.button(nhan, icon="directions_walk",
                                              on_click=lambda d=diem, hd=hd, giay=giay, g=gau: g.di_toi(d, hd, giay)) \
                                        .props("dense outline no-caps")
                                ui.button("Về bàn làm việc", icon="chair", on_click=lambda g=gau: g.ve_ban()) \
                                    .props("dense outline no-caps")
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
                        if (v["mo_hinh"] or "").startswith(("claude-code", "opencode")):
                            ui.label(f"Thư mục: {thu_muc_viec / v['ma']}").classes("text-xs font-mono text-gray-500")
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
                                ui.button("Duyệt", icon="check", on_click=lambda v=v: duyet(v)).props("dense color=green")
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

        scene.move_camera(x=0, y=-11, z=8.5, look_at_x=0, look_at_y=1.5, look_at_z=0.8, duration=0)
        lam_moi()
        ui.timer(2.0, do_thay_doi)
