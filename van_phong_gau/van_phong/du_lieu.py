"""
Tầng dữ liệu của văn phòng: nhân vật (bé gấu), việc và lịch sử đổi trạng thái, lưu trong một file SQLite.

Vòng đời một việc:

    giao_viec            bat_dau               bao_cao            duyet
    ─────────> moi ──────────────> dang_thuc_hien ─────> cho_duyet ─────> hoan_thanh
                 \\                       ^                  |
                  \\                      └──── tra_lai ─────┘
                   └── huy (từ moi / dang_thuc_hien / cho_duyet) ──> huy

Mọi ràng buộc (đúng mũi tên, tên không trùng, không xoá người còn việc dở) nằm ở đây chứ không ở nút bấm,
vì hai tab trình duyệt có thể bấm chồng lên nhau. Mỗi hàm ghi trả về bản ghi sau khi ghi (dict, ghi JSON được).
Lỗi người dùng gây ra thì ném LoiVanPhong với thông điệp tiếng Việt để hiện thẳng lên giao diện.
"""
import re
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

TRANG_THAI = ("moi", "dang_thuc_hien", "cho_duyet", "hoan_thanh", "huy")
TEN_TRANG_THAI = {
    "moi": "Nhiệm vụ mới",
    "dang_thuc_hien": "Đang thực hiện",
    "cho_duyet": "Chờ duyệt",
    "hoan_thanh": "Hoàn thành",
    "huy": "Đã huỷ",
}
CHUA_KET_THUC = ("moi", "dang_thuc_hien", "cho_duyet")

# hành động -> (tên hiện trong lỗi, các trạng thái được phép đi, trạng thái đến)
CHUYEN = {
    "bat_dau": ("bắt đầu", ("moi",), "dang_thuc_hien"),
    "bao_cao": ("báo cáo", ("dang_thuc_hien",), "cho_duyet"),
    "duyet": ("duyệt", ("cho_duyet",), "hoan_thanh"),
    "tra_lai": ("trả lại", ("cho_duyet",), "dang_thuc_hien"),
    "huy": ("huỷ", CHUA_KET_THUC, "huy"),
}

MAU_HOP_LE = re.compile(r"^#[0-9a-fA-F]{6}$")

NHAN_VAT_MAU = (
    {"ten": "Boss", "vai_tro": "Trưởng phòng – điều phối nhóm", "mau": "#6b4423",
     "mo_ta": "Giao việc, theo dõi tiến độ, duyệt báo cáo.", "la_boss": True},
    {"ten": "SEO", "vai_tro": "Nhân viên SEO", "mau": "#f2f2f2",
     "mo_ta": "Nghiên cứu từ khoá, tối ưu nội dung web.", "la_boss": False},
)

LUOC_DO = """
CREATE TABLE IF NOT EXISTS nhan_vat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ten TEXT NOT NULL,
    vai_tro TEXT NOT NULL DEFAULT '',
    mau TEXT NOT NULL,
    mo_ta TEXT NOT NULL DEFAULT '',
    la_boss INTEGER NOT NULL DEFAULT 0,
    da_xoa INTEGER NOT NULL DEFAULT 0,
    tao_luc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS viec (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nhan_vat_id INTEGER NOT NULL REFERENCES nhan_vat(id),
    tieu_de TEXT NOT NULL,
    mo_ta TEXT NOT NULL DEFAULT '',
    trang_thai TEXT NOT NULL,
    bao_cao TEXT,
    chi_phi_usd REAL,
    mo_hinh TEXT,
    tao_luc TEXT NOT NULL,
    cap_nhat_luc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lich_su (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    viec_id INTEGER NOT NULL REFERENCES viec(id),
    luc TEXT NOT NULL,
    tu TEXT,
    den TEXT NOT NULL,
    ghi_chu TEXT NOT NULL DEFAULT ''
);
"""

CHON_VIEC = """
SELECT v.id, v.nhan_vat_id, n.ten AS ten_nhan_vat, v.tieu_de, v.mo_ta, v.trang_thai, v.bao_cao,
       v.chi_phi_usd, v.mo_hinh, v.tao_luc, v.cap_nhat_luc
FROM viec v JOIN nhan_vat n ON n.id = v.nhan_vat_id
"""


class LoiVanPhong(Exception):
    """Lỗi do thao tác của người dùng (sai trạng thái, thiếu dữ liệu...); thông điệp hiện thẳng lên giao diện."""


def gio_hien_tai():
    return datetime.now().isoformat(timespec="seconds")


class VanPhong:
    def __init__(self, duong_dan, dong_ho=gio_hien_tai):
        duong_dan = Path(duong_dan)
        duong_dan.parent.mkdir(parents=True, exist_ok=True)
        self._dong_ho = dong_ho
        # NiceGUI gọi nhân viên Claude trong thread pool (run.io_bound) rồi ghi báo cáo từ thread đó
        self._khoa = threading.RLock()
        self._db = sqlite3.connect(duong_dan, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(LUOC_DO)

    def dong(self):
        self._db.close()

    # ------------------------------------------------------------------ nhân vật
    def them_nhan_vat(self, ten, vai_tro="", mau="#8b5a2b", mo_ta="", la_boss=False):
        ten = (ten or "").strip()
        if not ten:
            raise LoiVanPhong("tên nhân vật không được trống")
        if not MAU_HOP_LE.match(mau or ""):
            raise LoiVanPhong(f"màu phải dạng #rrggbb, nhận '{mau}'")
        with self._khoa, self._db:
            trung = self._db.execute("SELECT ten FROM nhan_vat WHERE da_xoa = 0 AND lower(ten) = lower(?)",
                                     (ten,)).fetchone()
            if trung:
                raise LoiVanPhong(f"đã có nhân vật tên '{trung['ten']}'")
            cur = self._db.execute(
                "INSERT INTO nhan_vat (ten, vai_tro, mau, mo_ta, la_boss, tao_luc) VALUES (?, ?, ?, ?, ?, ?)",
                (ten, (vai_tro or "").strip(), mau.lower(), (mo_ta or "").strip(), int(bool(la_boss)),
                 self._dong_ho()))
        return self.lay_nhan_vat(cur.lastrowid)

    def lay_nhan_vat(self, nhan_vat_id):
        row = self._db.execute("SELECT * FROM nhan_vat WHERE id = ? AND da_xoa = 0", (nhan_vat_id,)).fetchone()
        if row is None:
            raise LoiVanPhong(f"không có nhân vật #{nhan_vat_id}")
        return _nhan_vat(row)

    def danh_sach_nhan_vat(self):
        return [_nhan_vat(r) for r in self._db.execute("SELECT * FROM nhan_vat WHERE da_xoa = 0 ORDER BY id")]

    def xoa_nhan_vat(self, nhan_vat_id):
        """Xoá mềm: người bị xoá biến khỏi văn phòng nhưng việc cũ vẫn giữ tên họ."""
        with self._khoa, self._db:
            nv = self.lay_nhan_vat(nhan_vat_id)
            dang_do = [r["id"] for r in self._db.execute(
                f"SELECT id FROM viec WHERE nhan_vat_id = ? AND trang_thai IN ({','.join('?' * len(CHUA_KET_THUC))})"
                " ORDER BY id", (nhan_vat_id, *CHUA_KET_THUC))]
            if dang_do:
                ds = ", ".join(f"#{i}" for i in dang_do)
                raise LoiVanPhong(f"không thể xoá {nv['ten']}: còn {len(dang_do)} việc chưa kết thúc ({ds})")
            self._db.execute("UPDATE nhan_vat SET da_xoa = 1 WHERE id = ?", (nhan_vat_id,))

    def tao_mau(self):
        """DB chưa có ai (kể cả người đã xoá) thì tạo 2 bé gấu mẫu; trả danh sách vừa tạo."""
        with self._khoa:
            if self._db.execute("SELECT count(*) FROM nhan_vat").fetchone()[0]:
                return []
            return [self.them_nhan_vat(**mau) for mau in NHAN_VAT_MAU]

    # ------------------------------------------------------------------ việc
    def giao_viec(self, nhan_vat_id, tieu_de, mo_ta=""):
        tieu_de = (tieu_de or "").strip()
        if not tieu_de:
            raise LoiVanPhong("tiêu đề việc không được trống")
        with self._khoa, self._db:
            self.lay_nhan_vat(nhan_vat_id)
            luc = self._dong_ho()
            cur = self._db.execute(
                "INSERT INTO viec (nhan_vat_id, tieu_de, mo_ta, trang_thai, tao_luc, cap_nhat_luc)"
                " VALUES (?, ?, ?, 'moi', ?, ?)", (nhan_vat_id, tieu_de, (mo_ta or "").strip(), luc, luc))
            self._ghi_lich_su(cur.lastrowid, luc, None, "moi", "")
        return self.lay_viec(cur.lastrowid)

    def lay_viec(self, viec_id):
        row = self._db.execute(CHON_VIEC + " WHERE v.id = ?", (viec_id,)).fetchone()
        if row is None:
            raise LoiVanPhong(f"không có việc #{viec_id}")
        return _viec(row)

    def danh_sach_viec(self, trang_thai=None):
        if trang_thai is None:
            rows = self._db.execute(CHON_VIEC + " ORDER BY v.id")
        elif trang_thai in TRANG_THAI:
            rows = self._db.execute(CHON_VIEC + " WHERE v.trang_thai = ? ORDER BY v.id", (trang_thai,))
        else:
            raise LoiVanPhong(f"trạng thái lạ '{trang_thai}' (hợp lệ: {', '.join(TRANG_THAI)})")
        return [_viec(r) for r in rows]

    def bat_dau(self, viec_id):
        return self._chuyen(viec_id, "bat_dau")

    def bao_cao(self, viec_id, noi_dung, chi_phi_usd=None, mo_hinh=None):
        """Nộp báo cáo để Boss duyệt. Chi phí cộng dồn qua các lần làm lại; mo_hinh là mô hình trả lời lần này."""
        noi_dung = (noi_dung or "").strip()
        if not noi_dung:
            raise LoiVanPhong("nội dung báo cáo không được trống")
        if chi_phi_usd is not None and chi_phi_usd < 0:
            raise LoiVanPhong("chi phí không được âm")
        return self._chuyen(viec_id, "bao_cao", bao_cao=noi_dung, chi_phi_usd=chi_phi_usd, mo_hinh=mo_hinh)

    def duyet(self, viec_id):
        return self._chuyen(viec_id, "duyet")

    def tra_lai(self, viec_id, ly_do):
        ly_do = (ly_do or "").strip()
        if not ly_do:
            raise LoiVanPhong("trả lại phải có lý do")
        return self._chuyen(viec_id, "tra_lai", ghi_chu=ly_do)

    def huy(self, viec_id):
        return self._chuyen(viec_id, "huy")

    def gop_y_moi_nhat(self, viec_id):
        """Lý do của lần trả lại gần nhất (None nếu chưa bị trả lại): gửi kèm khi nhân viên làm lại."""
        row = self._db.execute("SELECT ghi_chu FROM lich_su WHERE viec_id = ? AND tu = 'cho_duyet' AND"
                               " den = 'dang_thuc_hien' ORDER BY id DESC LIMIT 1", (viec_id,)).fetchone()
        return row["ghi_chu"] if row else None

    def lich_su(self, viec_id=None):
        sql, args = "SELECT * FROM lich_su", ()
        if viec_id is not None:
            sql, args = sql + " WHERE viec_id = ?", (viec_id,)
        return [dict(r) for r in self._db.execute(sql + " ORDER BY id", args)]

    # ------------------------------------------------------------------ nội bộ
    def _chuyen(self, viec_id, hanh_dong, ghi_chu="", bao_cao=None, chi_phi_usd=None, mo_hinh=None):
        ten_hd, duoc_tu, den = CHUYEN[hanh_dong]
        with self._khoa, self._db:
            viec = self.lay_viec(viec_id)
            tu = viec["trang_thai"]
            if tu not in duoc_tu:
                can = " hoặc ".join(f"'{TEN_TRANG_THAI[t]}'" for t in duoc_tu)
                raise LoiVanPhong(f"việc #{viec_id} đang '{TEN_TRANG_THAI[tu]}', không thể {ten_hd} (cần {can})")
            luc = self._dong_ho()
            if hanh_dong == "bao_cao":
                tong = viec["chi_phi_usd"]
                if chi_phi_usd is not None:
                    tong = round((tong or 0.0) + chi_phi_usd, 6)
                self._db.execute("UPDATE viec SET bao_cao = ?, chi_phi_usd = ?, mo_hinh = coalesce(?, mo_hinh)"
                                 " WHERE id = ?", (bao_cao, tong, mo_hinh, viec_id))
            self._db.execute("UPDATE viec SET trang_thai = ?, cap_nhat_luc = ? WHERE id = ?", (den, luc, viec_id))
            self._ghi_lich_su(viec_id, luc, tu, den, ghi_chu)
        return self.lay_viec(viec_id)

    def _ghi_lich_su(self, viec_id, luc, tu, den, ghi_chu):
        self._db.execute("INSERT INTO lich_su (viec_id, luc, tu, den, ghi_chu) VALUES (?, ?, ?, ?, ?)",
                         (viec_id, luc, tu, den, ghi_chu))


def _nhan_vat(row):
    d = dict(row)
    d.pop("da_xoa")
    d["la_boss"] = bool(d["la_boss"])
    return d


def _viec(row):
    d = dict(row)
    ngay = d["tao_luc"][2:10].replace("-", "")          # 2026-12-24T... -> 261224
    return {"id": d["id"], "ma": f"T{ngay}-{d['id']:04d}", **{k: v for k, v in d.items() if k != "id"}}
