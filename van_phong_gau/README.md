# Văn phòng gấu (bản thử)

Bản thử (spike) để kiểm chứng: làm được một "văn phòng AI agent" kiểu Bear Office **chủ yếu bằng Python** không.

> **Nhận việc tiếp:** đọc `docs/ban-giao.md` trước. **Cấu hình mô hình cho AIRI:** `docs/cau-hinh-mo-hinh-airi.md`.
Bear Office có các bé gấu 3D, bấm vào để xem thông tin, giao việc, nhân viên báo cáo, Boss duyệt.

- **Người đọc:** người làm tiếp dự án này.
- **Phạm vi:**
  - cảnh 3D có bé gấu cử động (một file JS duy nhất là `van_phong/gau.js`);
  - nhân vật và nhiệm vụ lưu SQLite;
  - nhân viên làm việc bằng OpenCode, Claude Code, Claude API hoặc giả lập;
  - ba cánh cửa trên tường sau: AIRI, trang tuyển dụng (dự án tuyendung), trò chơi lịch sử "Loạn thế phân tranh".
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

**Không có AI nào (chưa cài opencode, Claude Code, không có khoá API) văn phòng vẫn chạy đủ:**
- cảnh 3D, bé gấu cử động, giao việc, duyệt / trả lại, lịch sử;
- hai cánh cửa và trò chơi lịch sử (trò chơi không dùng LLM).

Chỉ nút "Làm việc" cần một nhân viên: chọn "Giả lập" ở khung "Nhân viên làm bằng", hoặc khai `NHAN_VIEN=gia_lap` để khung chọn sẵn.
Nếu khung để OpenCode mà máy chưa cài thì bấm "Làm việc" chỉ hiện lệnh cài; việc dừng ở "Đang thực hiện" cho tới khi đổi nhân viên và bấm lại.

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

### Ba cánh cửa

Bấm vào cửa trên tường sau, hoặc hai nút biểu tượng trên thanh trên: cánh cửa mở ra rồi trang chuyển sang nơi cửa dẫn tới.
Muốn quay lại văn phòng thì bấm nút Lùi của trình duyệt.

- **Cửa AIRI (tím):** dẫn tới `AIRI_URL`, mặc định là AIRI web chính thức https://airi.moeru.ai.
  - Văn phòng không tự phát AIRI web: `apps/stage-web` dùng `createWebHistory()` và không đặt `base`, nên AIRI phải chạy ở gốc tên miền riêng.
  - Muốn dùng bản AIRI của mình thì chạy nó ở cổng khác, rồi đặt `AIRI_URL`.
- **Cửa Tuyển dụng (xanh dương, giữa):** dẫn tới `TUYENDUNG_URL`, mặc định `http://127.0.0.1:8000/`. Đó là trang tìm công ty của dự án tuyendung (Django + MongoDB, chạy riêng bằng `docker compose up -d` trong thư mục dự án).
  - Văn phòng tự tìm thư mục `tuyendung` nằm cạnh thư mục airi, chỉ để ghi vào lời gợi ý.
- **Cửa dẫn tới địa chỉ trên chính máy này** (localhost, 127.x, [::1]): văn phòng hỏi thử trang trước (chờ tối đa 1,5 giây). Trang chưa chạy thì hiện cách bật nó thay vì mở trang lỗi. Địa chỉ trên mạng LAN hay Internet thì không hỏi thử.
- **Cửa trò chơi lịch sử (nâu):** trò chơi trước đây nằm trong AIRI web (`/game?embed=airi`, nhánh `feat/history-game-web`). Giờ nó đứng riêng sau cửa này và tự phát giọng đọc.
  - Có `GAME_URL`: cửa dẫn tới địa chỉ đó, ví dụ server riêng của vir_pet đang mở công khai qua ngrok.
  - Không có `GAME_URL`: văn phòng nạp gói `lichsu` từ `GAME_DIR` (repo vir_pet), hoặc từ thư mục `vir_pet` nằm cạnh `van_phong_gau`. Bản checkout chính của airi có sẵn thư mục này; worktree thì không. Văn phòng gắn `/game` vào chính tiến trình của mình (một tiến trình, một cổng) và bỏ route `/` mà `dung_server` của vir_pet tự thêm.
  - Không tìm thấy trò chơi, hoặc nạp lỗi: cửa ghi "(chưa có)", bấm vào thì hiện cách khai; văn phòng vẫn chạy.
- **Đừng mở văn phòng ra Internet (ngrok) chỉ để người chơi vào trò chơi.** Văn phòng chưa có đăng nhập, và có nút cho tác tử CLI làm việc trên máy này. Trò chơi công khai thì để chạy bằng server riêng của vir_pet, rồi trỏ `GAME_URL` tới đó.

## Chạy bằng Docker Compose

Cần Docker Engine và Docker Compose bản 2.24 trở lên. Lần đầu, trong thư mục `van_phong_gau/`:

```bash
mkdir -p du_lieu                                                    # dữ liệu (SQLite...) nằm ở đây, cùng chỗ với bản chạy trực tiếp
printf 'GAU_UID=%s\nGAU_GID=%s\n' "$(id -u)" "$(id -g)" >> .env     # container chạy bằng uid của mình -> ghi được du_lieu/, vir_pet
docker compose up -d --build                                        # mở http://127.0.0.1:8080
```

Lệnh trên chạy **văn phòng kèm trò chơi lịch sử**. Repo vir_pet được mount từ `VIR_PET_DIR`, mặc định là `../vir_pet`, nằm sẵn trong bản checkout chính của airi.
Các phần còn lại tuỳ chọn:

| Muốn thêm | Làm gì |
| --- | --- |
| **tuyendung** (MongoDB + web ở `127.0.0.1:8000`) | `docker compose -f docker-compose.yml -f compose.tuyendung.yml up -d --build` (hoặc đặt `COMPOSE_FILE=docker-compose.yml:compose.tuyendung.yml` trong `.env`). Dùng nguyên file compose của repo tuyendung, nên repo đó phải có `.env` riêng (`MONGO_DATA_DIR`…, xem README của tuyendung). Trước đó tắt stack tuyendung đang chạy riêng (`docker compose down` trong thư mục tuyendung), vì hai bên trùng cổng MongoDB 27017 và web 8000; dữ liệu MongoDB nằm ở `MONGO_DATA_DIR` nên không mất |
| **Ollama** (mô hình chạy trên máy cho AIRI) | `docker compose --profile ollama up -d`, rồi tải mô hình: `docker compose exec ollama ollama pull qwen2.5:7b` (ví dụ). `OLLAMA_ORIGINS` đã đặt sẵn cho AIRI chính thức và AIRI tự build. Trong AIRI chọn Ollama, URL cơ sở `http://localhost:11434/v1/` |
| **AIRI web tự build** từ repo này | Image `ghcr.io/moeru-ai/airi` không kéo công khai được, nên phải tự build: `git -C .. archive HEAD \| docker build -t airi-fork:local -f apps/stage-web/Dockerfile -`. `git archive` chỉ gửi file git theo dõi; build thẳng thư mục airi sẽ gửi cả node_modules, `.git` và các thư mục khác, hàng chục GB. Bản build này **rất nặng** (RAM, thời gian), chưa chạy thử trên máy dev. Xong thì đặt `AIRI_URL_DOCKER=http://127.0.0.1:8070/` trong `.env` rồi chạy `docker compose --profile airi up -d` |

- **Trong container chỉ có Giả lập và Claude API**, không có Claude Code / OpenCode; mặc định `NHAN_VIEN_DOCKER=gia_lap`. Dùng Claude API thì đặt `NHAN_VIEN_DOCKER=claude` và `ANTHROPIC_API_KEY` trong `.env`. `.env` không vào image (`.dockerignore`) và không được commit.
- **Cửa AIRI** mặc định trỏ AIRI web chính thức (`AIRI_URL_DOCKER`).
- **Biến môi trường:** `.env` của bản chạy trực tiếp cũng được nạp vào container. Các đường dẫn của máy (`VAN_PHONG_DB`, `THU_MUC_VIEC`, `GAME_DIR`) bị compose đè bằng đường dẫn trong container.
- **Cổng:** chỉ nghe trên `127.0.0.1`. Văn phòng chạy mạng host để cửa hỏi thử được các trang trên máy.
- **Vận hành:**
  - Dừng: `docker compose down`; dữ liệu trong `du_lieu/` giữ nguyên.
  - Xem log: `docker compose logs -f van-phong`.
  - Container đặt `restart: unless-stopped` nên tự chạy lại sau khi khởi động máy, cho tới khi `docker compose down`.
- **Không có thư mục ở `VIR_PET_DIR`:** Docker tự tạo một thư mục rỗng (thuộc root) ở đó, và cửa trò chơi hiện "(chưa có)".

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
| `AIRI_URL` | `https://airi.moeru.ai` | cửa AIRI dẫn tới đâu (http/https) |
| `TUYENDUNG_URL` | `http://127.0.0.1:8000/` | cửa Tuyển dụng dẫn tới đâu (http/https) |
| `GAME_URL` | trống | trò chơi chạy ở nơi khác (http/https hoặc đường dẫn bắt đầu bằng `/`); có thì không nạp vir_pet |
| `GAME_DIR` | thư mục `vir_pet` cạnh `van_phong_gau` | repo vir_pet để gắn `/game` vào văn phòng; khai sai thì báo lỗi lúc khởi động |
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
van_phong/cua.py        cau_hinh_cua, con_song, gan_tro_choi, chuan_bi_cua: ba cánh cửa, gắn /game của vir_pet
van_phong/hinh_cua.py   lớp Cua (Object3D) gửi lệnh mở / đóng cho cua.js
van_phong/cua.js        cánh cửa có bản lề, tấm sáng phía sau
van_phong/giao_dien.py  NiceGUI: cảnh 3D + bảng Nhân vật / Nhiệm vụ / Lịch sử (không có unittest)
tools/kiem_giao_dien.py kiểm giao diện bằng Chrome headless qua CDP (công cụ thử tay, xem docstring)
Dockerfile              image văn phòng (python:3.12-slim, không root); .dockerignore: chỉ chay.py, van_phong/, requirements
docker-compose.yml      van-phong (mạng host) + profile airi (AIRI tự build, 127.0.0.1:8070) + profile ollama (127.0.0.1:11434)
compose.tuyendung.yml   include nguyên compose của repo tuyendung (../../tuyendung)
docker/airi-nginx.conf  nginx cho AIRI web (SPA: đường dẫn lạ trả index.html)
requirements-dev.txt    PyYAML, chỉ để chạy test
docs/ban-giao.md        tài liệu bàn giao; docs/cau-hinh-mo-hinh-airi.md: cấu hình mô hình trong AIRI
tests/                  golden-file: input/testcaseN, expect/testcaseN, runner test_van_phong.py
```

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Có 38 testcase (cần `.venv/bin/pip install -r requirements-dev.txt` cho testcase 34–38), mỗi testcase là một thư mục kèm `mota.txt` mô tả bằng tiếng Việt. Không gọi mạng, không chạy CLI thật:
- client Anthropic được thay bằng client giả, chạy theo `responses.json`;
- `subprocess.run` được thay bằng tiến trình giả, chạy theo `tien_trinh.json`;
- vir_pet là bản giả nằm trong `tests/input/testcaseN/airi/vir_pet`, còn `nicegui.app` được thay bằng app giả.

`gau.js`, `hinh_gau.py`, `cua.js`, `hinh_cua.py`, `giao_dien.py` không có unittest; các phần này được kiểm bằng tay qua Chrome headless (mục dưới).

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
  - Cửa (24/12/2026, với vir_pet thật):
    - Bấm cửa trò chơi: cánh cửa mở rồi trang sang `/game`, chơi được ván "Nhập môn"; `/` vẫn là văn phòng; repo vir_pet không đổi file nào.
    - Lùi về văn phòng, bấm cửa AIRI: sang `AIRI_URL` (lần kiểm trỏ tới một trang giả trên máy).
    - Không có vir_pet: `/game` trả 404, bấm cửa chỉ hiện gợi ý.
    - Cửa Tuyển dụng: khi tuyendung chưa chạy thì hiện cách bật kèm thư mục `/media/vunl/craw/tuyendung`; khi có trang giả ở `127.0.0.1:8000` thì cửa mở sang đó.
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
