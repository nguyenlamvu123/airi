# Văn phòng gấu (bản thử)

Bản thử (spike) để kiểm chứng: làm được một "văn phòng AI agent" kiểu Bear Office **chủ yếu bằng Python** không.
Bear Office có các bé gấu 3D, bấm vào để xem thông tin, giao việc, nhân viên báo cáo, Boss duyệt.

- **Người đọc:** người làm tiếp dự án này.
- **Phạm vi:**
  - cảnh 3D có bé gấu cử động (một file JS duy nhất là `van_phong/gau.js`);
  - nhân vật và nhiệm vụ lưu SQLite;
  - nhân viên làm việc bằng OpenCode, Claude Code, Claude API hoặc giả lập.
- **Ngoài phạm vi:** đăng nhập, Boss tự giao việc bằng Claude.

**Dùng khi** cần thử nhanh giao diện văn phòng agent trên một máy.
**Không dùng khi** cần nhiều người dùng qua Internet (chưa có đăng nhập).

## Chạy

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python chay.py               # mở http://127.0.0.1:8080
```

### Ai làm việc

Khung **"Nhân viên làm bằng"** ở thanh trên quyết định ai làm khi bấm "Làm việc". Mặc định là `NHAN_VIEN`, trống thì OpenCode.
CLI nào chưa cài thì khung ghi "(chưa cài)", và khi bấm "Làm việc" sẽ hiện lệnh cài.

| Lựa chọn | Chạy gì | Cần gì |
| --- | --- | --- |
| OpenCode (mặc định) | `opencode run --format json` trong thư mục việc | `curl -fsSL https://opencode.ai/v2/install \| bash`, rồi cấu hình nhà cung cấp mô hình cho opencode |
| Claude Code | `claude -p --output-format json` trong thư mục việc | Claude Code đã đăng nhập; tốn hạn mức của tài khoản đó |
| Claude API | một lời gọi Messages API (`claude-opus-5-6`) | `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart` |
| Giả lập | báo cáo dựng sẵn | không cần gì, không tốn tiền |

- **Thư mục việc:** mỗi việc có một thư mục riêng `THU_MUC_VIEC/<mã việc>/`, mặc định `~/.local/share/van_phong_gau/viec`.
  - CLI chạy trong thư mục đó và để tệp kết quả ở đó; báo cáo liệt kê các tệp này.
  - Làm lại sau khi Boss trả lại thì dùng lại đúng thư mục ấy.
  - Thư mục cố ý nằm ngoài repo, vì cả hai CLI đều đọc `CLAUDE.md` / `AGENTS.md` của các thư mục cha.
- **Quyền của tác tử CLI:** không có shell, không đọc `.env`.
  - **Claude Code:** chỉ có các công cụ Read, Glob, Grep, Write, Edit, WebSearch, WebFetch. Sửa tệp ngoài thư mục việc thì bị từ chối. Không có MCP, không chạy hook. Mỗi việc tối đa `CLAUDE_CODE_MAX_USD` (mặc định 1 USD).
  - **OpenCode:** ghi `opencode.json` vào thư mục việc theo lược đồ quyền V2, cấm shell và cấm đụng thư mục ngoài.
- **Claude API:**
  - Mô hình `claude-opus-5-6` cần tổ chức bật lưu dữ liệu 30 ngày; tổ chức dùng zero data retention thì đặt `CLAUDE_MODEL=claude-opus-5-5`.
  - Có bật fallback phía server (`fallbacks="default"`).
- **Dữ liệu gửi đi:** tiêu đề và mô tả việc được gửi cho mô hình. **Không ghi dữ liệu cá nhân của khách hàng** (họ tên, CCCD, SĐT, số tài khoản, khoản vay), mật khẩu hay token vào việc.

### Bé gấu cử động

`van_phong/gau.js` là một đối tượng 3D tự viết cho `ui.scene`; phần Python của nó là `van_phong/hinh_gau.py`.
Hoạt ảnh chạy hoàn toàn trong trình duyệt. Python chỉ ra lệnh, không gửi gì qua websocket mỗi khung hình.

- **Tự động theo việc:**

  | Trạng thái việc | Hành động của gấu |
  | --- | --- |
  | đang làm | gõ phím |
  | chờ duyệt | chống cằm |
  | có việc mới | vẫy tay |
  | rảnh | đứng thở, ngó quanh |
  | Boss có báo cáo chờ | cúi đọc |

  Được duyệt thì gấu nhảy mừng. Có việc mà gấu đang ở chỗ khác thì gấu tự đi về bàn.
- **Bấm tay** ở thẻ nhân vật, mục "Hành động":
  - các hành động: vẫy tay, vươn vai, uống nước (có cốc), gãi đầu, ngủ gật, gõ phím, chống cằm, nhảy mừng;
  - đi lại: ra sofa ngồi nghỉ, đi pha cà phê, về bàn làm việc.
- **Tự sinh hoạt** (công tắc ở thanh trên): gấu rảnh thỉnh thoảng tự vươn vai, uống nước, đi pha cà phê, ra sofa.
- **Mô hình `.glb`:** chỉ đi lại, nhún, nhảy. Nếu file có animation clip thì `gau.js` chọn clip theo tên (walk, idle, wave…).

## Cấu hình (`.env` cạnh `chay.py` hoặc biến môi trường, đều tuỳ chọn)

Xem đủ trong `.env.example`. Giá trị sai thì báo lỗi ngay lúc khởi động.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `NHAN_VIEN` | `opencode` | lựa chọn mặc định của khung: `opencode` / `claudecode` / `claude` / `gia_lap` |
| `OPENCODE_MODEL` | trống | `provider/model` cho `opencode run --model` |
| `CLAUDE_CODE_MODEL` | trống | `--model` cho Claude Code (trống = mặc định của Claude Code) |
| `CLAUDE_CODE_MAX_USD` | `1` | `--max-budget-usd` mỗi việc |
| `TAC_TU_TIMEOUT` | `900` | số giây tối đa một lần chạy CLI, quá thì dừng |
| `THU_MUC_VIEC` | `~/.local/share/van_phong_gau/viec` | thư mục việc của tác tử CLI |
| `CLAUDE_MODEL`, `CLAUDE_EFFORT` | `claude-opus-5-6`, `medium` | cho Claude API |
| `HOST`, `PORT` | `127.0.0.1`, `8080` | chưa có đăng nhập nên mặc định chỉ nghe trên máy mình |
| `VAN_PHONG_DB` | `du_lieu/van_phong.db` | file SQLite |
| `MO_HINH_GAU` | trống | tên file `.glb` trong `mo_hinh/`; trống thì bé gấu dựng bằng khối cầu |

## Cấu trúc

```
chay.py                 khởi động: VanPhong + tao_mau, kiểm env bằng chon_nhan_vien, dung_trang, ui.run
van_phong/du_lieu.py    SQLite: nhân vật (xoá mềm), việc, lịch sử; bảng chuyển trạng thái; LoiVanPhong
van_phong/nhan_vien.py  chon_nhan_vien, lam_viec, NhanVienGiaLap, NhanVienClaude (Messages API), tinh_chi_phi
van_phong/tac_tu.py     NhanVienClaudeCode, NhanVienOpenCode: chạy CLI trong thư mục việc, đọc JSON / NDJSON
van_phong/bo_tri.py     vị trí bàn, chữ trạng thái, hành động gốc của từng bé gấu (thuần Python, có test)
van_phong/hinh_gau.py   lớp Gau (Object3D) gửi lệnh cho gau.js
van_phong/gau.js        bé gấu có khớp và hoạt ảnh (three.js qua "nicegui-scene")
van_phong/giao_dien.py  NiceGUI: cảnh 3D + bảng Nhân vật / Nhiệm vụ / Lịch sử (không có unittest)
tests/                  golden-file: input/testcaseN, expect/testcaseN, runner test_van_phong.py
```

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Có 24 testcase, mỗi testcase là một thư mục kèm `mota.txt` mô tả bằng tiếng Việt. Không gọi mạng, không chạy CLI thật:
- client Anthropic được thay bằng client giả, chạy theo `responses.json`;
- `subprocess.run` được thay bằng tiến trình giả, chạy theo `tien_trinh.json`.

`gau.js`, `hinh_gau.py`, `giao_dien.py` không có unittest; các phần này được kiểm bằng tay qua Chrome headless (mục dưới).

## Đã kiểm và chưa kiểm (24/12/2026, NiceGUI 4.1.0, Claude Code 2.1.358)

Cách kiểm: Chrome headless điều khiển qua DevTools Protocol. Script bấm nút và toạ độ trên trang, rồi đọc
`window.__van_phong_gau`, nơi `gau.js` ghi hành động và vị trí của từng bé gấu.

- **Đã kiểm:**
  - Bấm vào bé gấu chọn đúng nhân vật, cả khi gấu là đối tượng JS tự viết lẫn mô hình `.glb`.
  - Nút "Vươn vai" đổi hành động.
  - "Ra sofa nghỉ": gấu đi bộ tới sofa rồi ngồi xuống. "Về bàn làm việc": gấu đi bộ về.
  - Việc chờ duyệt thì gấu chống cằm, Boss cúi đọc. Duyệt thì gấu nhảy mừng.
  - Chế độ tự sinh hoạt tự đi pha cà phê.
  - Chọn OpenCode khi máy chưa cài: hiện lỗi kèm lệnh cài. Đổi sang Giả lập: việc đi trọn tới Hoàn thành.
- **Chưa kiểm:**
  - **Chưa chạy `claude -p` và `opencode run` thật.** Cả hai chỉ chạy với tiến trình giả trong test.
    - Claude Code: dạng JSON lấy theo output thật của Claude Code 2.1.312 lưu trong AIRI.
    - OpenCode: flag, dạng sự kiện `--format json` và lược đồ quyền lấy theo tài liệu và mã nguồn V2. Tài liệu không ghi chính xác tên flag của `run`; chạy thật mà lệch thì sửa `NhanVienOpenCode._lenh` / `_doc`.
  - Nhiều tab trình duyệt dùng chung DB, mỗi tab tự dò thay đổi 2 giây một lần. Lần kiểm chưa tách riêng được phần dò này.
- **Giới hạn đã biết:**
  - Gấu đi thẳng tới đích nên có thể đi xuyên qua bàn.
  - Quá `TAC_TU_TIMEOUT` thì chỉ tiến trình CLI chính bị dừng; tiến trình con của nó có thể còn chạy.

## Việc còn lại nếu làm tiếp

- Chạy thật một việc bằng OpenCode và một việc bằng Claude Code, rồi chốt lại testcase 17–22 nếu output lệch.
- Boss bằng Claude tự chia việc qua tool use (công cụ `giao_viec`, `strict: true`, `tool_choice` auto).
- Streaming tiến độ của tác tử CLI lên thẻ việc (Claude Code `stream-json`, OpenCode NDJSON).
- Đăng nhập trước khi mở ra mạng.
- Mô hình gấu `.glb` có giấy phép rõ ràng.
