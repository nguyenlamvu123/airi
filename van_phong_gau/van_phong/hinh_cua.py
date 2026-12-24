"""
Đối tượng 3D "cánh cửa" cho ui.scene: phần Python của cua.js. Bấm cửa thì giao_dien gọi mo() rồi chuyển trang.
Không có unittest (là JS chạy trong trình duyệt); kiểm bằng Chrome headless, xem README.
"""
from pathlib import Path

from nicegui.elements.scene.scene_object3d import Object3D


class Cua(Object3D, component=Path(__file__).with_name("cua.js")):
    def __init__(self, mau="#8d6e63", mau_sau="#fff8e1"):
        """mau: màu cánh cửa; mau_sau: màu tấm sáng phía sau, thấy khi cửa mở."""
        super().__init__(mau, mau_sau)

    def mo(self):
        self.run_method("mo")

    def dong(self):
        self.run_method("dong")
