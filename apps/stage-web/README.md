<h1 align="center">アイリ VTuber</h1>

<p align="center">
  [<a href="https://airi.ayaka.io">Try it</a>]
</p>

> Heavily inspired by [Neuro-sama](https://www.youtube.com/@Neurosama)

## Agent backend

Nút chọn agent backend (opencode, Claude Code) ở góc trên trái của bản web chỉ lưu lựa chọn lại.
Bản web không chạy được backend: việc đó cần tiến trình main của app desktop, và proxy của app
desktop đòi một token sinh mới mỗi lần mở app mà trình duyệt không có. Thẻ dưới nút vẫn hiện tên
phiên trò chuyện như bản desktop.

- TODO: web chat thật qua backend của app desktop

## Game lịch sử (chế độ game)

Bản web nhúng được game lịch sử "Loạn thế phân tranh (1527–1627)" của repo `vir_pet` thay chỗ ô chat.
AIRI làm người dẫn chuyện: đọc lời dẫn bằng file giọng tạo sẵn của game (có nhép môi), không cần LLM
hay nhà cung cấp TTS, và không đổi cấu hình giọng đọc của người chơi.

- Vào game: gõ đúng từ khóa `gamelichsuviet` vào ô chat, hoặc mở link `/?vao=gamelichsuviet`. Link vào
  thẳng bỏ qua hộp thiết lập ban đầu cho lần mở đó (không ghi nhớ).
- Từ khóa khai báo trong `packages/stage-ui/src/assets/emoji-videos/states.json` với giá trị
  `@command:history-game`. Từ khóa được gói lúc build: đổi từ khóa thì build lại.
- Địa chỉ game: biến `VITE_HISTORY_GAME_URL` lúc build, mặc định `/game` (server Python của `vir_pet`
  phát cả bản build này ở `/` lẫn game ở `/game`, cùng một origin).
- Giao ước `postMessage` giữa game và AIRI: `vir_pet/docs/superpowers/specs/2026-11-26-game-lich-su-design.md`
  mục 5.1; store xử lý ở `packages/stage-ui/src/stores/history-game.ts`. Tài liệu bàn giao đầy đủ (kiến trúc,
  kịch bản, chỉ số, build, kiểm thử, việc còn dở): `docs/ban-giao-game-lich-su.md` trong repo `vir_pet`.
- Bản web dùng vue-router chế độ history: server phải trả `index.html` cho đường dẫn không phải file.
- Service worker (PWA) không chiếm đường dẫn game: `/game` nằm trong `navigateFallbackDenylist`. Khi
  triển khai qua đường truyền hạn chế (ngrok), build với `STAGE_WEB_DISABLE_PWA=true` để bỏ hẳn service
  worker, vì phần tải trước của nó khoảng 150 MB cho mỗi người chơi:
  `STAGE_WEB_DISABLE_PWA=true pnpm -F @proj-airi/stage-web build --sourcemap false`
  (`--sourcemap false` cũng giảm mạnh RAM lúc build; máy 15 GB đang bận dễ hết RAM khi có sourcemap).
- Không dùng khi: bản desktop (chưa có khung game; từ khóa ở đó vẫn đi tới LLM như chữ thường).
