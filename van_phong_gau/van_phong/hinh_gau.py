"""
Đối tượng 3D "bé gấu có hoạt ảnh" cho ui.scene: phần Python của gau.js.

Python chỉ ra lệnh (đặt hành động gốc, làm một hành động vài giây, đi tới sofa / máy cà phê, về bàn);
hoạt ảnh chạy hoàn toàn trong trình duyệt, 60 khung hình/giây, không gửi gì qua websocket mỗi khung.
Không có unittest (là JS chạy trong trình duyệt); kiểm bằng Chrome headless, xem README.
"""
from pathlib import Path

from nicegui.elements.scene.scene_object3d import Object3D

HANH_DONG_TAY = (   # (tên trong gau.js, nhãn nút, số giây)
    ("vay_tay", "Vẫy tay", 3), ("vuon_vai", "Vươn vai", 4), ("uong_nuoc", "Uống nước", 5),
    ("gai_dau", "Gãi đầu", 3), ("ngu_gat", "Ngủ gật", 7), ("go_phim", "Gõ phím", 5),
    ("chong_cam", "Chống cằm", 5), ("nhay_mung", "Nhảy mừng", 3),
)
DI_TOI = (   # (điểm, nhãn nút, hành động ở đó, số giây ở lại; 0 = ở đến khi bảo về)
    ("sofa", "Ra sofa nghỉ", "nghi_sofa", 0), ("ca_phe", "Đi pha cà phê", "uong_nuoc", 8),
)


class Gau(Object3D, component=Path(__file__).with_name("gau.js")):
    def __init__(self, mau, la_boss=False, hanh_dong="nghi", url_glb="", diem=None, tu_song=True):
        """mau '#rrggbb'; diem {"sofa": [x, y], "ca_phe": [x, y]} toạ độ thế giới; tu_song: tự sinh hoạt khi rảnh."""
        super().__init__(mau, la_boss, hanh_dong, url_glb or "", diem or {}, tu_song)

    def dat_hanh_dong(self, hanh_dong):
        """Hành động gốc theo việc (bo_tri.HANH_DONG); args giữ giá trị mới để vẽ lại đúng khi cảnh khởi tạo lại."""
        if self.args[2] != hanh_dong:
            self.args[2] = hanh_dong
            self.run_method("dat_hanh_dong", hanh_dong)

    def lam(self, hanh_dong, giay):
        self.run_method("lam", hanh_dong, giay)

    def di_toi(self, diem, hanh_dong, giay):
        self.run_method("di_toi", diem, hanh_dong, giay)

    def ve_ban(self):
        self.run_method("ve_ban")

    def dat_tu_song(self, bat):
        self.args[5] = bat
        self.run_method("dat_tu_song", bat)
