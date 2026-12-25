# Bàn giao: Văn phòng gấu (`airi/van_phong_gau`)

- **Mục đích:** để một AI khác (hoặc người) nhận việc tiếp mà không phải hỏi lại những gì đã chốt.
- **Người đọc:** AI nhận việc (Claude Code, OpenCode…), người dùng (chủ dự án).
- **Phạm vi:** thư mục `van_phong_gau/` trong repo airi (fork của moeru-ai/airi) và các điểm nối với vir_pet
  (trò chơi lịch sử), tuyendung (trang tuyển dụng), AIRI web. Không bao gồm mã TypeScript của AIRI.
- **Cập nhật:** 25/12/2026 (đóng gói Docker Compose); 24/12/2026. Hướng dẫn chạy và cấu hình chi tiết nằm ở `README.md`; cấu hình mô hình trong AIRI nằm ở
  `docs/cau-hinh-mo-hinh-airi.md`. Tài liệu này không chép lại hai tài liệu đó.

## 1. Dự án là gì

"Văn phòng AI agent" kiểu Bear Office, viết chủ yếu bằng Python:
- **Cảnh 3D:** các bé gấu là nhân viên AI, có khớp và hoạt ảnh trong trình duyệt (`gau.js`).
- **Công việc:** giao việc, nhân viên làm và nộp báo cáo, Boss duyệt hoặc trả lại. Dữ liệu lưu SQLite.
- **Nhân viên:** OpenCode (mặc định), Claude Code, Claude API hoặc Giả lập.
- **Ba cánh cửa trên tường sau:** AIRI, Tuyển dụng (dự án tuyendung), Trò chơi lịch sử (vir_pet, gắn vào cùng tiến trình).
- **Docker Compose:** văn phòng kèm trò chơi; tuỳ chọn thêm tuyendung, Ollama, AIRI web tự build (README, mục Docker).

Người dùng **chỉ đọc và viết được Python**. Lý do có JS (`gau.js`, `cua.js`): NiceGUI không có hoạt ảnh nhân vật, nên người dùng đồng ý "viết thêm một ít JavaScript" cho riêng phần đó.

Không có AI nào thì văn phòng vẫn chạy đủ, chỉ nút "Làm việc" ra báo cáo giả lập (README, mục "Ai làm việc").

## 2. Trạng thái git (25/12/2026)

| Nơi | Nội dung |
| --- | --- |
| `main` của airi, commit `65227766d` | Đã có mọi thứ tới ba cánh cửa, tài liệu này (bản 24/12), `tools/kiem_giao_dien.py`. 33/33 testcase xanh |
| Nhánh `nguyenlamvu123/feat/van-phong-docker`, worktree `/media/vunl/craw/airi-van-phong-docker` | Đóng gói Docker Compose (Dockerfile, docker-compose.yml, compose.tuyendung.yml, docker/airi-nginx.conf), testcase 34–38. 38/38 xanh. **Chưa push, chưa merge** |
| Các nhánh cũ `nguyenlamvu123/feat/van-phong-*` | Đã merge vào `main`, chỉ còn tên nhánh |

Mọi commit ở airi đều phải dùng `SKIP_SIMPLE_GIT_HOOKS=1`. Lý do: pre-commit hook gọi `pnpm nano-staged`, mà máy dev không có pnpm. Ghi lý do này trong commit message.

## 3. Kiến trúc

```
chay.py
  -> du_lieu.VanPhong(VAN_PHONG_DB).tao_mau()      SQLite: nhân vật (xoá mềm), việc, lịch sử đổi trạng thái
  -> nhan_vien.chon_nhan_vien(os.environ)           chỉ để kiểm env lúc khởi động; sai thì dừng
  -> cua.chuan_bi_cua(os.environ, GOC)              cấu hình 3 cửa; gắn /game của vir_pet nếu có thư mục
  -> giao_dien.dung_trang(...)                      trang "/" (NiceGUI)
  -> ui.run(HOST=127.0.0.1, PORT=8080)
```

| File | Việc | Có unittest |
| --- | --- | --- |
| `van_phong/du_lieu.py` | `VanPhong`, bảng chuyển trạng thái `CHUYEN`, `LoiVanPhong` | có |
| `van_phong/nhan_vien.py` | `chon_nhan_vien`, `lam_viec`, `NhanVienGiaLap`, `NhanVienClaude` (Messages API, `claude-opus-5-6`, fallback phía server), `tinh_chi_phi` | có |
| `van_phong/tac_tu.py` | `NhanVienClaudeCode`, `NhanVienOpenCode`: chạy CLI trong thư mục riêng của từng việc, đọc JSON / NDJSON, không có shell | có (tiến trình giả) |
| `van_phong/bo_tri.py` | vị trí bàn, chữ trạng thái, hành động gốc của gấu | có |
| `van_phong/cua.py` | `cau_hinh_cua`, `con_song`, `gan_tro_choi`, `chuan_bi_cua` | có |
| `van_phong/gau.js` + `hinh_gau.py` | gấu có khớp, 12 hoạt ảnh, đi lại, tự sinh hoạt | không, kiểm bằng CDP |
| `van_phong/cua.js` + `hinh_cua.py` | cánh cửa có bản lề | không, kiểm bằng CDP |
| `van_phong/giao_dien.py` | cảnh 3D, bảng Nhân vật / Nhiệm vụ / Lịch sử, khung chọn nhân viên, cửa | không, kiểm bằng CDP |
| `tools/kiem_giao_dien.py` | điều khiển Chrome headless qua CDP để bấm thử và chụp ảnh | là công cụ thử |
| `Dockerfile`, `docker-compose.yml`, `compose.tuyendung.yml`, `docker/airi-nginx.conf` | đóng gói Docker | testcase 34–38 đọc chính các file này |

Những điểm dễ sai khi sửa:

- **Gấu được giữ nguyên giữa các lần làm mới.** `ve_canh` chỉ đổi phần thay đổi: hành động, nhãn, vị trí, vòng chọn. Đừng quay lại kiểu `scene.clear()` mỗi lần vẽ, vì như thế hoạt ảnh và việc đi lại bị cắt ngang.
- **Sau `await` trong handler phải dùng `with trang_nay:`.** Nút bấm nằm trong khung được vẽ lại; quên điều này thì `ui.notify` ném "parent element … deleted". Lỗi này từng xảy ra một lần.
- **Thứ tự route.** Starlette chọn route khớp đầu tiên. `gan_tro_choi` bỏ route `/` mà `dung_server` của vir_pet tự thêm; thiếu bước này thì trang chủ có thể thành trò chơi.
- **AIRI web không chạy được dưới đường dẫn con.** Nó dùng `createWebHistory()` và không đặt `base`, nên cửa AIRI chỉ dẫn tới một địa chỉ (`AIRI_URL`).
- **Docker:**
  - Văn phòng chạy mạng host, `user: GAU_UID:GAU_GID`, bind `./du_lieu:/data`, mount vir_pet ở `/app/vir_pet`. Văn phòng tự tìm vir_pet vì thư mục đó nằm cạnh `/app/van_phong_gau`; vì thế `GAME_DIR` để rỗng.
  - `.env` của bản chạy trực tiếp cũng được nạp vào container; `environment:` đè các đường dẫn của máy. Biến riêng cho container có đuôi `_DOCKER`.
  - Image `ghcr.io/moeru-ai/airi` không kéo công khai được (registry trả "denied", 25/12/2026), nên AIRI là profile tự build. Build AIRI phải đi qua `git archive`, vì gốc repo airi có `doanchuyennganh1` 30 GB và `.dockerignore` gốc không loại thư mục này.
- **Thư mục việc của tác tử CLI cố ý nằm ngoài repo** (`~/.local/share/van_phong_gau/viec`). Lý do: Claude Code và OpenCode đọc `CLAUDE.md` / `AGENTS.md` của các thư mục cha.

## 4. Quyết định đã chốt với người dùng

| Ngày | Quyết định |
| --- | --- |
| 24/12 | Hướng "toàn Python với NiceGUI" (sau khi khảo sát các kho kiểu Bear Office: đều là frontend TypeScript) |
| 24/12 | Gấu cử động thật bằng một ít JS; có khung chọn nhân viên, **mặc định OpenCode** |
| 24/12 | Cửa AIRI và cửa trò chơi lịch sử; trò chơi **bỏ ra khỏi AIRI**, đặt sau cánh cửa. Tích hợp cũ trong AIRI web chỉ còn ở nhánh `feat/history-game-web`; không xoá |
| 24/12 | Cửa thứ ba dẫn tới dự án tuyendung (`/media/vunl/craw/tuyendung`) |
| 25/12 | "Đóng gói tất cả vào docker compose"; người dùng tự cài Docker trên máy dev (Docker 29.10.2, Compose v5.8.1) |

Những thứ Claude tự chọn, người dùng chưa duyệt từng điểm:
- tên biến môi trường;
- bộ flag hạn chế quyền của Claude Code (học từ AIRI `apps/stage-tamagotchi/.../claude/transport.ts`) và `opencode.json` của OpenCode;
- cửa AIRI mặc định trỏ tới https://airi.moeru.ai;
- cửa Tuyển dụng mặc định `http://127.0.0.1:8000/`;
- chỉ kiểm "trang có chạy không" với địa chỉ trên chính máy này;
- vị trí và màu cửa.

## 5. Test

```bash
cd van_phong_gau && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m unittest discover -s tests -v   # 38 testcase, khoảng 15 giây
```

- **Golden-file:** mỗi testcase có `tests/input/testcaseN/` (`mota.txt` tiếng Việt, `params.json`, dữ liệu giả) và `tests/expect/testcaseN/`. `tests/actual/` sinh ra mỗi lần chạy và nằm trong `.gitignore`. Runner `tests/test_van_phong.py` không chứa testcase; nó quét thư mục và chọn kịch bản theo `params.kind`. Docstring đầu file liệt kê các loại kịch bản: `kich_ban`, `bo_tri`, `chon_nhan_vien`, `cua`, `con_song`, `chuan_bi_cua`, `compose`.
- **Nhóm testcase:**

  | Testcase | Nội dung |
  | --- | --- |
  | 1–8 | dữ liệu |
  | 9–13 | Giả lập, Claude API |
  | 14, 15, 24 | bố trí, hành động |
  | 16, 23 | chọn nhân viên |
  | 17–19 | Claude Code |
  | 20–22 | OpenCode |
  | 25–33 | cửa |
  | 34–38 | đóng gói Docker (đọc file thật, chốt cổng / mạng / biến / nội dung image) |

- **Không có mạng thật, không chạy CLI thật:** `anthropic.Anthropic`, `subprocess.run`, `urllib.request.urlopen` và `nicegui.app` đều bị thay bằng bản giả.
- **Bẫy đã gặp:** `.git/info/exclude` của máy dev có dòng `vir_pet/`. Mẫu này không neo gốc repo nên khớp cả `tests/input/testcaseN/airi/vir_pet/`, và file vir_pet giả lặng lẽ không vào commit. Thêm file loại này bằng `git add -f` (trừ `__pycache__`). Runner có kiểm: `params.vir_pet_gia: true` mà thiếu thư mục thì fail kèm lời nhắc.
- **Kiểm giao diện** (phần không có unittest): chạy văn phòng ở một cổng thử, rồi dùng `tools/kiem_giao_dien.py`; cách dùng ở docstring. Ví dụ:
  ```bash
  VAN_PHONG_DB=$PWD/.thu/thu.db THU_MUC_VIEC=$PWD/.thu/viec NHAN_VIEN=gia_lap PORT=8091 .venv/bin/python chay.py &
  .venv/bin/python tools/kiem_giao_dien.py http://127.0.0.1:8091/ .thu/anh chup:a.png bam:481,390 cho:2 bao url
  ```
  `window.__van_phong_gau` (lệnh `gau`) cho biết hành động và vị trí từng bé gấu. Thư mục `.thu/` dành cho ảnh và dữ liệu thử, nằm trong `.gitignore`. Nhớ dừng đúng các tiến trình mình đã chạy.

## 6. Đã kiểm, chưa kiểm, việc dở

- **Đã kiểm bằng CDP:**
  - bấm gấu chọn đúng nhân vật, kể cả khi gấu là mô hình `.glb`;
  - các hoạt ảnh, đi ra sofa rồi về bàn;
  - luồng giao việc → làm (Giả lập) → duyệt;
  - lỗi OpenCode chưa cài;
  - ba cửa, với vir_pet thật, trang AIRI giả và trang tuyển dụng giả trên máy.
- **Chưa từng chạy thật:**
  - `claude -p` và `opencode run`: máy dev chưa cài opencode. Định dạng OpenCode lấy theo tài liệu và mã nguồn V2; tên flag của `run` chưa được xác nhận.
  - Dự án tuyendung thật: repo tuyendung chưa có `.env`. Bản ghép compose mới kiểm bằng `docker compose config`.
  - Profile `airi` (build AIRI web nặng) và `ollama` (image lớn) mới kiểm cấu hình, chưa build / chưa kéo image.
- **Đã chạy thật bằng Docker (25/12):** build image văn phòng (371 MB), container `healthy` với uid 1001 và vir_pet thật. `/` và `/game` trả 200; cửa Tuyển dụng hiện gợi ý; cửa trò chơi chuyển đúng; luồng giao → làm (Giả lập) → duyệt chạy được; vir_pet không đổi file nào.
- **Giới hạn đã biết:**
  - gấu đi thẳng nên có thể xuyên qua bàn;
  - quá `TAC_TU_TIMEOUT` thì chỉ tiến trình CLI chính bị dừng;
  - dò thay đổi giữa nhiều tab (2 giây một lần) chưa kiểm tách riêng.
- **Đề nghị đang chờ người dùng trả lời** (chưa làm):
  1. Khi không khai `NHAN_VIEN` và máy chưa cài CLI nào, khung tự chọn Giả lập? Việc này đổi mặc định OpenCode mà người dùng đã chọn.
  2. Xoá chế độ `?embed=airi` trong vir_pet? vir_pet là repo khác, chưa đụng tới.
- **Việc còn lại có thể làm:**
  - chạy thật một việc bằng OpenCode và một việc bằng Claude Code, rồi chốt lại testcase 17–22;
  - Boss bằng Claude tự chia việc (tool use);
  - streaming tiến độ tác tử lên thẻ việc;
  - đăng nhập trước khi mở văn phòng ra mạng;
  - mô hình gấu `.glb` có giấy phép rõ ràng.
- **Nhắc người dùng (dự án tuyendung):** mục **"Đăng nhập" của trang tìm công ty vẫn đang treo.** Cửa Tuyển dụng mở ra một trang công khai không có đăng nhập. Các việc treo khác của tuyendung ghi trong `docs/BAN_GIAO.md` của repo đó.

## 7. Quy ước làm việc của người dùng (bắt buộc)

Tóm tắt từ hướng dẫn chung của người dùng; bản đầy đủ ở `~/.claude/CLAUDE.md` nếu dùng Claude Code.

- **Ngôn ngữ và trình bày:** trả lời bằng tiếng Việt, kết luận trước. Số theo kiểu Việt Nam (1.000.000,5), ngày dd/mm/yyyy.
- **Worktree:** tính năng mới hoặc sửa lỗi thì mở `git worktree` riêng cạnh repo, tên `<repo>-<tên-việc>`, không đặt trong `/tmp`. Xong việc luôn đưa người dùng các lệnh: `push --set-upstream`, `switch` + `merge --no-ff`, `worktree remove`, `worktree prune`. Người dùng thường tự merge và tự gỡ worktree giữa các lượt, nên đầu mỗi lượt phải kiểm lại `git worktree list`.
- **Test:** mỗi lần thêm tính năng hoặc sửa lỗi thì viết test **golden-file** trong cùng đợt, 5–30 testcase, mỗi testcase có `mota.txt` (mục đích, đầu vào, kỳ vọng, vì sao quan trọng). Làm TDD: viết test và thấy đỏ trước.
- **Commit:** commit code lên nhánh việc → tách nhánh `…-test` và commit phần test → `merge --no-ff` về nhánh việc. Commit message ghi tên hàm hoặc lớp chính kèm số testcase; hàm nào chưa có test thì ghi lý do.
- **Sửa lỗi:** thêm một dòng log ở đúng nhánh mà thay đổi có tác dụng, có nhãn (ví dụ `[R7]`) và giá trị trước / sau. Log không cần test.
- **Câu kích hoạt:** khi bắt đầu tính năng mới thì nhắc lại các câu, mỗi câu chỉ dùng khi người dùng nói đúng câu đó: "Đưa dự án này về cấu trúc chuẩn", "Giám sát dự án này qua Grafana", "Triển khai dự án này lên hạ tầng phù hợp", "Tạm dừng / bật lại dự án này trên k8s". Hai câu Grafana và k8s là việc của công ty, không áp dụng cho dự án cá nhân như tuyendung.
- **Báo cáo:** báo số testcase tạo / sửa, đỏ / xanh, đường dẫn tuyệt đối tới `mota.txt` / `expect` / runner, đã commit chưa. Không chép nội dung testcase vào chat.

## 8. Không được làm

- **Mở văn phòng ra Internet (ngrok…).** Văn phòng chưa có đăng nhập, và có nút cho tác tử CLI làm việc trên máy. Trò chơi muốn công khai thì chạy bằng server riêng của vir_pet rồi đặt `GAME_URL`.
- **Sửa repo vir_pet** (`/media/vunl/craw/airi/vir_pet`, repo `nguyenlamvu123/vir_pet`, nhánh `feat/game-lich-su`) **hay repo tuyendung** khi chưa hỏi người dùng.
- **Cài phần mềm** (opencode, Docker, MongoDB, Node…) khi chưa hỏi.
- **Đụng `doanchuyennganh1/third_party/parseq`** trong thư mục airi. Đó là bản clone ngoài, không được sửa hay xoá.
- **Xoá các bản sao lưu git** (ví dụ `claude-gitbackup/20261010-020056`). Nếu được yêu cầu thì trả lời là không được.
- **Ghi vào code hay commit:** IP, host hay mật khẩu của hạ tầng; file `.env`; khoá API. Trong comment chỉ nhắc tên biến `.env`.
- **Đưa dữ liệu cá nhân của khách hàng** (họ tên, CCCD, SĐT, số tài khoản, khoản vay) vào việc giao cho tác tử, vào test hay tài liệu. Dữ liệu thử dùng dữ liệu giả.
- **Gửi gì ra ngoài** (email, Jira, Confluence, tin nhắn) khi người dùng chưa xác nhận.

## 9. Môi trường máy dev

- **Hệ thống:** Ubuntu 24.04, GNOME 46, Python 3.12, NiceGUI 4.1.0 (cùng phiên bản với vir_pet), anthropic 2.25.0. Venv ở `van_phong_gau/.venv`; worktree mới phải tạo lại venv.
- **Đã có:** Claude Code 2.1.358, `google-chrome` (cho CDP).
- **Đã có từ 25/12:** Docker 29.10.2 + Compose v5.8.1. Phiên đăng nhập cũ chưa nhận nhóm `docker` thì chạy lệnh qua `sg docker -c "..."`.
- **Chưa có:** opencode, Node / pnpm, MongoDB (ngoài container).
- **Phần cứng:** 15 GB RAM; máy từng treo cứng vì hết RAM và vì bộ nhớ GPU i915.
  - Cảnh 3D để `fps=30`, đừng tăng.
  - Firefox đã tắt tăng tốc phần cứng.
  - Chạy Ollama thì chọn mô hình nhỏ.
- **Cổng hay dùng:**
  - văn phòng: 8080 (thử: 8091);
  - tuyendung và server riêng của vir_pet đều mặc định 8000, đừng chạy cả hai cùng lúc.

## 10. Bước tiếp theo

| Việc | Ai | Hạn |
| --- | --- | --- |
| Duyệt rồi merge nhánh `feat/van-phong-docker` vào `main`, gỡ worktree | người dùng | chưa đặt |
| Muốn chạy tuyendung bằng compose: tạo `.env` cho repo tuyendung; muốn AIRI trên máy: build `airi-fork:local` (nặng) | người dùng | chưa đặt |
| Trả lời hai đề nghị ở mục 6 | người dùng | chưa đặt |
| Chọn nhà cung cấp cho AIRI (Ollama hay Anthropic) rồi cấu hình theo `docs/cau-hinh-mo-hinh-airi.md` | người dùng | chưa đặt |
| Việc tiếp theo trên văn phòng: đọc README, tài liệu này, chạy 33 testcase; mở worktree mới tách từ `main` | AI nhận việc | khi được giao |
