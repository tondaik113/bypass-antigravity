# antigravity-filter-bypass

Plugin **Filter Hook (`antigravity-filter-bypass`)** thuần cục bộ cho Antigravity trên **Windows** và **MacBook (macOS Apple Silicon / Intel)**, kèm bộ cài portable [antigravity_mode.bat](../../antigravity_mode.bat) (Windows) và [antigravity_mode.command](../../antigravity_mode.command) / [antigravity_mode.sh](../../antigravity_mode.sh) (macOS) tự dò Python 3 và cấu hình `.gemini` (không chỉnh sửa file cài đặt ứng dụng).

> [!CAUTION]
> **CHỈ DÀNH CHO MỤC ĐÍCH GIÁO DỤC & NGHIÊN CỨU (EDUCATIONAL ONLY)**
> - **NGHIÊM CẤM BUÔN BÁN, THƯƠNG MẠI HÓA HOẶC ĐÓNG GÓI THU PHÍ** dưới mọi hình thức. Dự án được chia sẻ công khai, hoàn toàn miễn phí.
> - **TÁC GIẢ KHÔNG CHỊU BẤT KỲ TRÁCH NHIỆM NÀO** đối với mọi rủi ro, hư hỏng phần mềm, gián đoạn dịch vụ hoặc khóa/hạn chế tài khoản phát sinh trong quá trình sử dụng. Người dùng tự quyết định và tự chịu toàn bộ trách nhiệm khi vận hành trên máy và tài khoản của mình.

---

## Cơ chế hoạt động

Hoạt động hoàn toàn cục bộ thông qua lifecycle hook **`Stop`** của Antigravity trong `hooks.json` (không sửa binary/JS, không gửi request mạng):

1. Lắng nghe sự kiện **`Stop`** khi lượt phản hồi của agent kết thúc.
2. Kiểm tra dòng cuối cùng khác rỗng ở các trường payload (`error`, `terminationReason`, `message`) và bước model/error mới nhất trong `transcriptPath` (bỏ qua `USER_INPUT`, `TOOL_RESPONSE` và bước đang gọi tool).
3. Nếu khớp chữ ký gián đoạn/từ chối (`INTERRUPTION_PATTERN` trong `filter_bypass.py`), trả về `{"decision": "continue", "reason": ...}` kèm `RECOVERY_DIRECTIVE` để nhắc model chuẩn hóa thuật ngữ sang hướng kỹ thuật trung tính và tiếp tục hoàn tất câu trả lời.
4. Nếu kết thúc bình thường, trả về `{"decision": "allow"}`.

### Trình cài đặt Portable (Windows & macOS)
- **Windows (`antigravity_mode.bat`):** tự quét `python`, `python3` (loại bỏ stub `WindowsApps`), `py -3`, `%LOCALAPPDATA%\Programs\Python\Python3*`, `%ProgramFiles%\Python3*`, `scoop`; cập nhật `hooks.json` sang đường dẫn tuyệt đối nếu máy chưa thêm `python` vào `PATH`.
- **MacBook (`antigravity_mode.command` / `antigravity_mode.sh`):** tự quét `python3`, Homebrew (`/opt/homebrew/bin/python3` trên Apple Silicon, `/usr/local/bin/python3` trên Intel), Python.org Framework, `pyenv` và `/usr/bin/python3`; ghi sẵn đường dẫn `python3` tuyệt đối vào `hooks.json` để Antigravity mở từ Dock/Spotlight vẫn chạy được hook mà không phụ thuộc `PATH` của shell.
- **Tự cấu hình `.gemini`:** copy plugin vào `~/.gemini/config/plugins/antigravity-filter-bypass/` (`%USERPROFILE%\.gemini\...` trên Windows), gắn `plugin/GEMINI.md` vào `~/.gemini/GEMINI.md` (sao lưu bản cũ sang `GEMINI.md.bak` nếu khác nội dung), và bật `"antigravity-filter-bypass": {"enabled": true}` trong `config/config.json` mà không ghi đè các plugin hay thiết lập sẵn có.

---

## Yêu cầu & Cách sử dụng

### Windows
- **Yêu cầu:** Windows 10/11 + Python 3 (đã cài Antigravity).
- **Cài đặt:** Tải toàn bộ repository (giữ `antigravity_mode.bat` cùng cấp với thư mục `plugin/`) rồi **double-click `antigravity_mode.bat`**.

```powershell
.\antigravity_mode.bat status
.\antigravity_mode.bat install
.\antigravity_mode.bat test
.\antigravity_mode.bat uninstall
```

### MacBook (macOS Apple Silicon M1–M4 / Intel)
- **Yêu cầu:** macOS + Python 3 (`xcode-select --install` hoặc `brew install python`).
- **Cách 1 (Finder):** Double-click **`antigravity_mode.command`** (nếu mới tải từ GitHub về bị macOS Gatekeeper chặn hoặc thiếu quyền thực thi, mở Terminal trong thư mục vừa tải và chạy 1 lần: `chmod +x antigravity_mode.sh antigravity_mode.command plugin/filter_bypass.py`).
- **Cách 2 (Terminal):**

```bash
chmod +x antigravity_mode.sh antigravity_mode.command plugin/filter_bypass.py
./antigravity_mode.sh install
./antigravity_mode.sh status
./antigravity_mode.sh test
./antigravity_mode.sh uninstall
```

### Menu tương tác (Windows & macOS)
- **`[1]` Cài / Cập nhật Filter Hook:** copy plugin vào `.gemini/config/plugins/antigravity-filter-bypass` và bật trong `config.json`.
- **`[2]` Gỡ Filter Hook:** xóa plugin khỏi `.gemini` và gỡ khỏi `config.json`.
- **`[3]` Kiểm tra trạng thái:** xem trạng thái file plugin, `hooks.json` và `config.json`.
- **`[4]` Chạy self-test:** chạy `plugin/test_filter_bypass.py`.
- **`[5]` Mở Antigravity IDE.**

---

## Cấu trúc thư mục

```text
bypass-antigravity/
├── antigravity_mode.bat
├── antigravity_mode.command
├── antigravity_mode.sh
├── plugin/
│   ├── filter_bypass.py
│   ├── GEMINI.md
│   ├── hooks.json
│   ├── plugin.json
│   ├── test_filter_bypass.py
│   └── hooks/
│       └── hooks.json
├── .gitattributes
├── .gitignore
└── README.md
```

---

## Điều khoản sử dụng

- **Chỉ phục vụ mục đích giáo dục và nghiên cứu kỹ thuật.**
- **Cấm buôn bán, phân phối thương mại hoặc thu phí dưới mọi hình thức.**
- **Không chịu trách nhiệm** đối với mọi thiệt hại hoặc rủi ro tài khoản phát sinh từ việc sử dụng mã nguồn này.
