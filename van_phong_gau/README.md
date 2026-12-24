# Văn phòng gấu (bản thử)

Bản thử (spike) để kiểm chứng: làm được một "văn phòng AI agent" kiểu Bear Office **toàn bằng Python** không.
Bear Office có các bé gấu 3D, bấm vào để xem thông tin, giao việc, nhân viên báo cáo, Boss duyệt.

- **Người đọc:** người làm tiếp dự án này.
- **Phạm vi:** cảnh 3D, nhân vật, nhiệm vụ lưu SQLite, nhân viên giả lập hoặc Claude làm việc.
- **Ngoài phạm vi:** đăng nhập, Boss tự giao việc bằng Claude, animation.

**Dùng khi** cần thử nhanh giao diện văn phòng agent mà không viết JavaScript.
**Không dùng khi** cần animation nhân vật hoặc nhiều người dùng qua Internet (chưa có đăng nhập).

## Chạy

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python chay.py               # mở http://127.0.0.1:8080
```

Mặc định nhân viên là **giả lập**: báo cáo dựng sẵn, không gọi mạng, không tốn tiền. Muốn Claude làm việc thật:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
NHAN_VIEN=claude .venv/bin/python chay.py
```

- Mô hình mặc định `claude-opus-5-6`. Mô hình này cần tổ chức bật lưu dữ liệu 30 ngày; tổ chức đang chạy zero data retention thì đặt `CLAUDE_MODEL=claude-opus-5-5`.
- Có bật fallback phía server (`fallbacks="default"`): khi mô hình chính từ chối vì chính sách, server thử lại trên mô hình dự phòng. Chi phí tính theo mô hình thực sự trả lời.
- Tiêu đề và mô tả việc được gửi lên Claude. **Không ghi dữ liệu cá nhân của khách hàng** (họ tên, CCCD, SĐT, số tài khoản, khoản vay), mật khẩu hay token vào việc.

## Cấu hình (`.env` cạnh `chay.py` hoặc biến môi trường, đều tuỳ chọn)

Xem đủ trong `.env.example`.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `NHAN_VIEN` | `gia_lap` | `gia_lap` hoặc `claude`; giá trị lạ thì báo lỗi lúc khởi động |
| `CLAUDE_MODEL` | `claude-opus-5-6` | mô hình cho nhân viên Claude |
| `CLAUDE_EFFORT` | `medium` | `low` / `medium` / `high` / `xhigh` / `max` |
| `HOST`, `PORT` | `127.0.0.1`, `8080` | chưa có đăng nhập nên mặc định chỉ nghe trên máy mình |
| `VAN_PHONG_DB` | `du_lieu/van_phong.db` | file SQLite |
| `MO_HINH_GAU` | trống | tên file `.glb` trong `mo_hinh/`; trống thì bé gấu dựng bằng khối cầu |

## Cấu trúc

```
chay.py               khởi động: VanPhong + tao_mau, chon_nhan_vien, dung_trang, ui.run
van_phong/du_lieu.py  SQLite: nhân vật (xoá mềm), việc, lịch sử; bảng chuyển trạng thái; LoiVanPhong
van_phong/nhan_vien.py NhanVienGiaLap, NhanVienClaude (Messages API), lam_viec, chon_nhan_vien, tinh_chi_phi
van_phong/bo_tri.py   vị trí bàn và chữ trạng thái của từng bé gấu (thuần Python, có test)
van_phong/giao_dien.py NiceGUI: ui.scene + bảng Nhân vật / Nhiệm vụ / Lịch sử (không có unittest)
tests/                golden-file: input/testcaseN, expect/testcaseN, runner test_van_phong.py
```

Vòng đời việc: `Nhiệm vụ mới → Đang thực hiện → Chờ duyệt → Hoàn thành`. Từ Chờ duyệt, Boss có thể
trả lại kèm lý do; khi làm lại, nhân viên Claude nhận được báo cáo cũ và lý do trả lại. Việc chưa kết thúc
thì huỷ được.

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Có 16 testcase, mỗi testcase là một thư mục kèm `mota.txt` mô tả bằng tiếng Việt. Không gọi mạng thật:
client Anthropic được thay bằng client giả chạy theo `responses.json`.

## Bản thử đã trả lời được gì (kiểm ngày 24/12/2026, NiceGUI 4.1.0)

Cách kiểm: Chrome headless điều khiển qua DevTools Protocol, bấm chuột vào toạ độ trên trang rồi đọc lại thẻ thông tin.

- **Bấm vào bé gấu chọn đúng nhân vật**, cả bé dựng bằng khối cầu lẫn mô hình `.glb`.
  Với `.glb`, NiceGUI báo cú bấm trên mesh con dưới tên của chính đối tượng glTF; hàm làm việc này là
  `find_object_with_id` trong `nicegui/elements/scene/src/index.mjs`.
- **Mô hình `.glb` không tự đứng được:** glTF dùng trục y hướng lên, nên phải xoay 90° cho hợp với sàn trục z của `ui.scene`.
- **Không phát được animation khung xương:** mô hình đứng yên ở tư thế chữ T. Bé gấu "đang làm việc"
  chỉ nhấp nhô bằng cách gọi `move()` 5 lần mỗi giây.
- **Nhiều tab trình duyệt dùng chung DB:** mỗi tab tự dò thay đổi 2 giây một lần. Lần kiểm chưa tách riêng
  được phần dò này, vì cú bấm cũng làm trang vẽ lại.

## Việc còn lại nếu làm tiếp

- Boss bằng Claude tự chia việc qua tool use (công cụ `giao_viec`, `strict: true`, `tool_choice` auto).
- Streaming báo cáo dài.
- Đăng nhập trước khi mở ra mạng.
- Mô hình gấu `.glb` có giấy phép rõ ràng.
- Nếu cần animation thật: viết một custom component three.js nhỏ, hoặc chuyển phần cảnh sang frontend riêng.
