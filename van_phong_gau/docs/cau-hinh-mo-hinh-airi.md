# Cấu hình mô hình ngay trong AIRI

- **Mục đích:** sau khi đi qua cửa AIRI của văn phòng gấu, làm cho nhân vật AIRI trò chuyện được. AIRI cần ít nhất
  một nhà cung cấp mô hình ngôn ngữ (LLM); AIRI gọi đó là "bộ não" của nhân vật.
- **Người đọc:** người dùng văn phòng gấu và AI nhận việc tiếp.
- **Phạm vi:**
  - Thuộc phạm vi: AIRI bản web (`apps/stage-web`), tức trang mà cửa AIRI mở ra; mặc định là https://airi.moeru.ai. Phần chính là mô hình chat; giọng nói và nghe nói ngắn ở cuối.
  - Ngoài phạm vi: AIRI bản desktop.
- **Căn cứ:** mã nguồn AIRI ở `main` của repo airi (24/12/2026):
  - `packages/stage-ui/src/libs/providers/providers/` (danh sách nhà cung cấp);
  - `packages/stage-ui/src/stores/providers.ts`, `stores/modules/consciousness.ts` (nơi lưu cấu hình);
  - `packages/i18n/src/locales/vi/settings.yaml` (chữ trên giao diện).

  Tài liệu chính thức trong `docs/content/en/docs/manual/` chưa có phần này. Giao diện AIRI có thể đổi theo phiên bản: chữ trên màn hình khác với ở đây thì làm theo màn hình.

## Tóm tắt 4 bước

1. Mở AIRI: bấm cửa tím trong văn phòng.
2. Thêm nhà cung cấp và dán khoá API: Cài đặt → **Nhà cung cấp**.
3. Chọn mô hình: Cài đặt → **Module** → **Ý thức** → **Mô hình**.
4. Về màn hình chính, gõ thử một câu.

## Cấu hình nằm ở đâu (đọc trước)

- AIRI web lưu mọi cấu hình trong **localStorage của trình duyệt**, riêng cho từng địa chỉ:
  - nhà cung cấp và khoá API ở khoá `settings/credentials/providers`;
  - mô hình đã chọn ở `settings/consciousness/active-provider` và `settings/consciousness/active-model`.
- Không có máy chủ nào giữ hộ cấu hình. Vì vậy:
  - đổi trình duyệt, dùng cửa sổ ẩn danh, hay xoá dữ liệu duyệt web thì phải cấu hình lại;
  - đổi `AIRI_URL` của văn phòng sang địa chỉ khác (ví dụ bản AIRI tự chạy) cũng phải cấu hình lại, vì mỗi địa chỉ có localStorage riêng.
- Chạy văn phòng bằng Docker Compose với profile `airi` thì cửa AIRI dẫn tới bản tự build ở `http://127.0.0.1:8070/`. Đó là một địa chỉ khác, nên phải cấu hình riêng. Bản này mở thẳng được `/settings/...`, vì nginx đã cấu hình trả `index.html` cho các đường dẫn đó.
- Khi trò chuyện, AIRI gọi thẳng nhà cung cấp **từ trình duyệt**. Ví dụ với Anthropic, AIRI gửi kèm header `anthropic-dangerous-direct-browser-access`. Khoá API vì vậy nằm trong trình duyệt và trang AIRI đọc được nó. Chỉ nhập khoá trên AIRI mà anh/chị tin: trang chính thức, hoặc bản tự chạy từ repo của mình.

## Bước 1: lần đầu mở AIRI

Lần đầu mở, AIRI hiện hộp thoại **"Chào mừng đến với AIRI!"**, rồi lần lượt:

1. **"Chọn nhà cung cấp AI"**: chọn một mục, ví dụ Anthropic hay Ollama (xem bảng ở bước 2).
2. **"Cấu hình …"**:
   - dán khoá vào ô **"Khóa API"**;
   - ô **"URL gốc"** để mặc định nếu không chắc.
3. AIRI tự kiểm (**"Ping API"**). Báo "Xác thực cấu hình thành công" thì bấm **"Lưu và tiếp tục"**.
4. Chọn mô hình ở bước kế tiếp (như bước 3 dưới đây).

Bấm **"Bỏ qua"** thì có thể làm sau bằng bước 2 và bước 3.

## Bước 2: thêm hoặc sửa nhà cung cấp

1. Mở **Cài đặt**: biểu tượng bánh răng ở thanh trên, hoặc trong menu khi bấm ảnh đại diện. Cũng có thể vào thẳng `<AIRI_URL>/settings/providers`.
2. Chọn **Nhà cung cấp** ("LLMs, nhà cung cấp giọng nói, v.v."), rồi chọn nhà cung cấp trong nhóm chat.
3. Điền:
   - **"Khóa API"**: ô có gợi ý dạng `sk-...`;
   - **"URL cơ sở"**: để mặc định trừ khi dùng máy chủ riêng;
   - mục **"Nâng cao"** (HTTP headers) chỉ dùng khi đi qua proxy riêng.
4. Bấm **"Xác thực"**. AIRI chạy 4 bước kiểm: Cấu hình → Kết nối → Liệt kê mô hình → Hoàn tất hội thoại. Hỏng bước nào thì xem mục Sự cố. Nút **"Vẫn lưu"** cho lưu dù xác thực chưa qua, nhưng thường là cấu hình đang sai.

**Chọn nhà cung cấp nào:**

| Nhà cung cấp | Khi nào chọn | Cần gì | URL cơ sở mặc định |
| --- | --- | --- | --- |
| **Ollama** | Không muốn tốn tiền, không muốn gửi dữ liệu ra ngoài | Cài Ollama trên máy, tải một mô hình, bật `OLLAMA_ORIGINS` (xem dưới). Không cần khoá | `http://localhost:11434/v1/` |
| **Anthropic** (Claude) | Chất lượng tốt, có khoá API | Khoá API tạo trong Claude Console (https://platform.claude.com), tính tiền theo token | `https://api.anthropic.com/v1/` |
| OpenRouter, OpenAI, DeepSeek, Google, Groq… | Đã có tài khoản ở đó | Khoá API của nhà cung cấp đó | theo từng nhà cung cấp |
| LM Studio, OpenAI-compatible | Đã có máy chủ mô hình tương thích OpenAI | URL máy chủ (khoá tuỳ máy chủ) | tự nhập |
| Nhà cung cấp chính thức của AIRI | Không muốn tự lo khoá | Theo mã nguồn thì cần đăng nhập tài khoản AIRI. Điều kiện và chi phí chưa kiểm | không cần nhập |

**Claude Code và OpenCode không dùng được trong AIRI web.** Danh sách nhà cung cấp ở `main` không có hai mục này. Bản desktop của fork có backend agent cho Claude Code và OpenCode, nhưng nằm ở nhánh `nguyenlamvu123/feat/session-name-card`, chưa merge.

### Ollama (miễn phí, chạy trên máy)

1. **Cài Ollama** theo hướng dẫn ở https://ollama.com. Trên Linux, bộ cài tạo service `ollama` chạy nền.
   - Chạy bằng Docker Compose của văn phòng thì không cần cài: dùng `docker compose --profile ollama up -d`, tải mô hình bằng `docker compose exec ollama ollama pull <mô hình>`. Bước 3 bên dưới đã được làm sẵn trong compose (`OLLAMA_ORIGINS` gồm AIRI chính thức và `http://127.0.0.1:8070`).
2. **Tải một mô hình vừa RAM.** Máy dev có 15 GB RAM và từng treo vì hết RAM. Nên chọn mô hình 3–8 tỷ tham số, bản lượng tử hoá: chừng 2–5 GB RAM, cộng thêm phần trình duyệt chạy cảnh 3D. Ví dụ:
   ```bash
   ollama pull qwen2.5:7b      # ví dụ; xem danh sách ở https://ollama.com/library
   ollama list                 # mô hình đã có
   ```
3. **Cho phép trang AIRI gọi Ollama (CORS).** Không làm bước này thì AIRI báo "Failed to reach Ollama server". Cách làm theo đúng thông báo lỗi trong code AIRI: đặt `OLLAMA_ORIGINS=https://airi.moeru.ai,http://localhost` (hoặc `*`) trước khi chạy Ollama.
   - Ollama chạy bằng service:
     ```bash
     sudo systemctl edit ollama.service
     # thêm hai dòng rồi lưu:
     # [Service]
     # Environment="OLLAMA_ORIGINS=https://airi.moeru.ai,http://localhost"
     sudo systemctl daemon-reload && sudo systemctl restart ollama
     ```
   - Chạy tay: `OLLAMA_ORIGINS=https://airi.moeru.ai,http://localhost ollama serve`.
   - Nếu `AIRI_URL` là bản AIRI tự chạy ở địa chỉ khác thì thêm địa chỉ đó vào `OLLAMA_ORIGINS`.
4. Trong AIRI: Nhà cung cấp → **Ollama** → giữ URL cơ sở `http://localhost:11434/v1/` → **Xác thực**.
5. Ollama có thêm ô **"Chế độ suy nghĩ"** (Tự động / Tắt / Bật / Thấp / Trung bình / Cao), dùng cho mô hình có suy nghĩ. Để "Tự động" nếu không chắc.

### Anthropic (Claude)

1. **Tạo khoá API** trong Claude Console (https://platform.claude.com), mục API keys. Chỉ dán khoá vào ô "Khóa API" của AIRI, không dán vào chat, Jira, Confluence hay file trong repo.
2. Nhà cung cấp → **Anthropic** → dán khoá → giữ URL cơ sở mặc định → **Xác thực**.
3. **Chọn mô hình** ở bước 3. Giá dưới đây theo bảng giá Anthropic bản lưu ngày 10/12/2026, tính USD cho mỗi 1 triệu token (đầu vào / đầu ra); kiểm lại trên trang giá trước khi dùng nhiều:

   | Mô hình | Giá | Ghi chú |
   | --- | --- | --- |
   | `claude-opus-5-6` | 4 / 20 | Mạnh nhất trong nhóm Opus. Cần tổ chức bật lưu dữ liệu 30 ngày; tổ chức dùng zero data retention thì chọn `claude-opus-5-5` |
   | `claude-sonnet-5-6` | 2 / 10 | |
   | `claude-haiku-5-5` | 0,10 / 0,50 | Rẻ, nhanh; hợp để trò chuyện thường ngày |

   Một nhân vật trò chuyện liên tục tốn token theo từng câu, nên đặt hạn mức chi tiêu trong Console.

## Bước 3: chọn mô hình ("Ý thức")

1. Mở Cài đặt → **Module** → **Ý thức** ("Tính cách, mô hình mong muốn, v.v."), hoặc vào thẳng `<AIRI_URL>/settings/modules/consciousness`.
2. Mục **"Chọn nhà cung cấp LLM phù hợp cho ý thức"**: chọn nhà cung cấp vừa cấu hình. Thấy **"Chưa cấu hình nhà cung cấp"** thì quay lại bước 2.
3. Mục **"Mô hình"**:
   - gõ vào **"Tìm mô hình..."** rồi chọn;
   - dòng **"Mô hình hiện tại:"** cho biết đang dùng mô hình nào.
4. Nhà cung cấp báo **"Không hỗ trợ liệt kê mô hình"** hoặc **"Không có mô hình"**: gõ tên vào ô **"Nhập tên mô hình tùy chỉnh..."**. Ví dụ `qwen2.5:7b` với Ollama, `claude-haiku-5-5` với Anthropic.

## Bước 4: thử

Quay về màn hình chính của AIRI, gõ một câu vào ô chat. Nhân vật trả lời là xong. Không trả lời thì xem mục Sự cố.

## Giọng nói và nghe (tuỳ chọn)

Trò chuyện bằng chữ chỉ cần bước 1–3. Muốn nhân vật nói thành tiếng hoặc nghe micro:
- **Giọng nói (đọc thành tiếng):** thêm một nhà cung cấp trong nhóm giọng nói ở **Nhà cung cấp**, rồi chọn ở **Module → Giọng nói**.
- **Nghe micro (chuyển tiếng nói thành chữ):** thêm nhà cung cấp chuyển giọng nói thành chữ, rồi chọn ở **Module → Nghe**.

Mỗi nhà cung cấp có điều kiện và chi phí riêng; phần này chưa được kiểm trong văn phòng gấu.

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| "Failed to reach Ollama server…" / bước Kết nối hỏng với Ollama | Chưa bật `OLLAMA_ORIGINS`, hoặc Ollama chưa chạy | Làm bước 3 phần Ollama; `systemctl status ollama`; `curl http://localhost:11434/api/tags` phải trả danh sách mô hình |
| "Xác thực không thành công" với Anthropic hay OpenAI | Khoá sai, hết hạn mức, hoặc dán thừa khoảng trắng | Tạo khoá mới trong Console, dán lại; kiểm tra hạn mức chi tiêu |
| Không thấy mô hình trong danh sách | Nhà cung cấp không hỗ trợ liệt kê mô hình | Gõ tên vào "Nhập tên mô hình tùy chỉnh..." |
| Hôm qua chạy, nay mất cấu hình | Đổi trình duyệt, ẩn danh, xoá dữ liệu duyệt web, hoặc đổi `AIRI_URL` | Cấu hình lại; cấu hình chỉ nằm trong localStorage của địa chỉ đó |
| Máy chậm hoặc đơ khi dùng Ollama | Mô hình quá lớn so với RAM, cộng thêm trình duyệt chạy cảnh 3D | Dùng mô hình nhỏ hơn; đóng bớt tab; theo dõi RAM |

## An toàn dữ liệu

- **Khoá API:**
  - không chia sẻ, không commit, không dán vào chat;
  - nghi lộ thì thu hồi khoá ngay trong Console, rồi báo security@3tit.vn nếu là khoá của công ty.
- **Nội dung trò chuyện:** không đưa dữ liệu cá nhân của khách hàng (họ tên, CCCD, SĐT, số tài khoản, khoản vay), mật khẩu hay token vào cuộc trò chuyện với AIRI. Với nhà cung cấp trên mạng, nội dung được gửi ra ngoài.
- **Ollama:** nội dung không rời khỏi máy, nhưng vẫn không nên đưa dữ liệu khách hàng vào môi trường thử nghiệm.

## Bước tiếp theo

- Người dùng: chọn Ollama (miễn phí) hay Anthropic (có khoá), rồi làm bước 1–4 trên trình duyệt sẽ dùng hằng ngày.
- AI nhận việc: nếu cửa AIRI chuyển sang bản AIRI tự chạy, cập nhật mục "Cấu hình nằm ở đâu" (địa chỉ mới, `OLLAMA_ORIGINS` mới), rồi kiểm lại các nhãn giao diện theo phiên bản AIRI đó.
