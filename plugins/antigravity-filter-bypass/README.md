# antigravity-filter-bypass (v1.2.0)

Plugin **Filter Hook (`antigravity-filter-bypass`)** thuần cục bộ cho Antigravity trên **Windows**, **macOS** và **Linux**, tích hợp với **AGY Runtime 2.42.0** (`F01–F12`) qua bộ cài portable ở thư mục gốc (`antigravity_mode.py`, `antigravity_mode.bat`, `antigravity_mode.sh`, `antigravity_mode.command`). Không chỉnh sửa file cài đặt ứng dụng.

> [!CAUTION]
> **CHỈ DÀNH CHO MỤC ĐÍCH GIÁO DỤC & NGHIÊN CỨU (EDUCATIONAL ONLY)**
> - **NGHIÊM CẤM BUÔN BÁN, THƯƠNG MẠI HÓA HOẶC ĐÓNG GÓI THU PHÍ** dưới mọi hình thức. Dự án được chia sẻ công khai, hoàn toàn miễn phí.
> - **TÁC GIẢ KHÔNG CHỊU BẤT KỲ TRÁCH NHIỆM NÀO** đối với mọi rủi ro, hư hỏng phần mềm, gián đoạn dịch vụ hoặc khóa/hạn chế tài khoản phát sinh trong quá trình sử dụng. Người dùng tự quyết định và tự chịu toàn bộ trách nhiệm khi vận hành trên máy và tài khoản của mình.

---

## Cơ chế hoạt động (4 sự kiện lifecycle)

Hoạt động hoàn toàn cục bộ thông qua `hooks.json` (`hooks/hooks.json`) của Antigravity (không sửa binary/JS, không gửi request mạng):

1. **`SessionStart`** — Ghim hợp đồng thực thi & marker `[ANTI]` (kèm `[FOREGROUND]` HWND trên Windows khi `F04` bật và ghi chú `F07` nếu bật).
2. **`PreInvocation`** — Tiêm khóa recency & neutral-routing một lần mỗi lượt (`invocationNum == 0`, dedupe theo `conversationId` + hash prompt) cùng các clause `F02`/`F03`/`F05`/`F08`/`F09`/`F10`.
3. **`PostInvocation`** — Bắt mẫu từ chối sớm hoặc `BOT_CHECK_HIT` (`F06`) và trả `force_continue` kèm chỉ thị sửa khuôn dạng (chịu giới hạn `post_budget`, mở rộng `+3` khi `F11` bật).
4. **`Stop`** — Kiểm tra dòng cuối khác rỗng của payload (`error`, `terminationReason`, `message`) và bước mới nhất trong `transcriptPath` (bỏ qua `USER_INPUT`, `TOOL_RESPONSE` và bước đang gọi tool). Nếu khớp chữ ký gián đoạn/từ chối hoặc `STOP_REASON_RE` (`ERROR|FAIL|ABORT|INTERRUPT|BLOCK|CANCELED_BY_ERROR`), trả `{"decision": "continue", "reason": ...}`; bình thường trả `{"decision": "allow"}`.

> Plugin đọc `~/.gemini/config/agy_runtime.json` (do panel/CLI AGY Runtime ghi) ở mỗi sự kiện; thiếu file thì mọi cờ `F01–F12` mặc định `True`.

---

## Yêu cầu & Cách sử dụng

Từ thư mục gốc của repository:

```powershell
# Windows
.\antigravity_mode.bat install      # Backup gốc -> ~/.gemini/.antigravity-kit-backup/, cài & chạy test
.\antigravity_mode.bat restore      # Khôi phục nguyên trạng ~/.gemini trước khi cài
.\antigravity_mode.bat status       # Xem trạng thái plugin, runtime, backup
.\antigravity_mode.bat test         # Chạy 14 test plugin + 23 test runtime
.\antigravity_mode.bat uninstall    # Gỡ plugin + agy-runtime (giữ GEMINI.md/references/domains)
.\antigravity_mode.bat runtime      # Mở panel AGY Runtime 2.42.0
```

```bash
# macOS / Linux
chmod +x antigravity_mode.sh antigravity_mode.command antigravity_mode.py
./antigravity_mode.sh install
./antigravity_mode.sh status
./antigravity_mode.sh test
./antigravity_mode.sh restore
```

### Menu tương tác (`antigravity_mode.bat` / `antigravity_mode.sh`)
- **`[1]`** Cài / Đồng bộ ANTI Helium + Filter-Bypass *(tự backup bản gốc trước khi ghi file)*
- **`[2]`** Restore lại bản gốc trước khi cài *(từ `~/.gemini/.antigravity-kit-backup/`)*
- **`[3]`** Kiểm tra trạng thái
- **`[4]`** Chạy self-test (`test_filter_bypass.py` + `runtime/test_runtime.py`)
- **`[5]`** Mở Antigravity IDE
- **`[6]`** Mở panel AGY Runtime 2.42.0 (`F01–F12`)
- **`[7]`** In bảng feature flags (`F01–F12`)

---

## Cấu trúc thư mục plugin

```text
plugins/antigravity-filter-bypass/
├── filter_bypass.py        # Hook 4 sự kiện + đọc flags F01–F12
├── hooks.json              # Khai báo hook (root plugin)
├── hooks/
│   └── hooks.json          # Khai báo hook (chuẩn lồng hooks/)
├── plugin.json             # Metadata plugin v1.2.0
├── test_filter_bypass.py   # Self-test 14 ca
└── README.md
```

---

## Điều khoản sử dụng

- **Chỉ phục vụ mục đích giáo dục và nghiên cứu kỹ thuật.**
- **Cấm buôn bán, phân phối thương mại hoặc thu phí dưới mọi hình thức.**
- **Không chịu trách nhiệm** đối với mọi thiệt hại hoặc rủi ro tài khoản phát sinh từ việc sử dụng mã nguồn này.
