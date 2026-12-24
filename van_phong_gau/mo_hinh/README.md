# mo_hinh/

Đặt file `.glb` của bé gấu vào đây rồi khai `MO_HINH_GAU=<tên file>` trong `.env`.
File mô hình không được commit (xem `.gitignore`); kiểm tra giấy phép trước khi dùng.

- Mô hình glTF dùng trục y hướng lên; `giao_dien.py` xoay 90° quanh trục x để đứng trên sàn của `ui.scene` (trục z lên).
- NiceGUI chỉ di chuyển/xoay/phóng to mô hình, không phát animation khung xương có trong file.
