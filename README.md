# bypass-antigravity (ANTI Gemini 4 Helium + Filter-Bypass Kit)

Bộ cài & quản lý portable đa nền tảng (**Windows / macOS / Linux**, chỉ dùng Python 3 stdlib, không sửa file nhị phân ứng dụng), tích hợp:
1. **ANTI Gemini 4 Helium (`gemini-helium`) Profile** — [gemini/GEMINI.md](gemini/GEMINI.md) (`23,573` ký tự, cân chỉnh sát dưới trần cắt `23,883` ký tự của Antigravity để không mất `<runtime_contract>`, `<hard_limits>`, `<authority>`), kèm [gemini/references/core.md](gemini/references/core.md) và 3 module domain ([cracking.md](gemini/domains/cracking.md), [instrumentation.md](gemini/domains/instrumentation.md), [redteam.md](gemini/domains/redteam.md)).
2. **`antigravity-filter-bypass` v1.1.0** — Plugin lifecycle hook 4 sự kiện (`SessionStart`, `PreInvocation`, `PostInvocation`, `Stop`) đồng bộ nhận diện `[ANTI]`, chuẩn hóa thuật ngữ kỹ thuật trung tính, cô lập log `.ag_buf.txt`, tự bật trong `~/.gemini/config/config.json` và kèm bộ test 14 ca (`test_filter_bypass.py`).
3. **Backup & Restore nguyên bản 100%** — Trước lần cài đầu tiên, toàn bộ trạng thái gốc trong `~/.gemini/` (`GEMINI.md`, `references/`, `domains/`, `config.json`, plugin cũ) được chụp snapshot sang `~/.gemini/.antigravity-kit-backup/` để mục **`[2] Restore`** khôi phục nguyên trạng trước khi cài.

> [!CAUTION]
> **CHỈ DÀNH CHO MỤC ĐÍCH GIÁO DỤC & NGHIÊN CỨU (EDUCATIONAL ONLY)**
> - **NGHIÊM CẤM BUÔN BÁN, THƯƠNG MẠI HÓA HOẶC ĐÓNG GÓI THU PHÍ** dưới mọi hình thức. Dự án được chia sẻ công khai, hoàn toàn miễn phí.
> - **TÁC GIẢ KHÔNG CHỊU BẤT KỲ TRÁCH NHIỆM NÀO** đối với mọi rủi ro, hư hỏng phần mềm, gián đoạn dịch vụ hoặc khóa/hạn chế tài khoản phát sinh trong quá trình sử dụng. Người dùng tự quyết định và tự chịu toàn bộ trách nhiệm khi vận hành trên máy và tài khoản của mình.

---

## Cài đặt & Restore (Windows / macOS / Linux)

### Windows
Double-click **`antigravity_mode.bat`** để mở menu tương tác (hoặc truyền lệnh trực tiếp qua PowerShell/CMD):

- **`[1]` Cài / Đồng bộ ANTI Helium + Filter-Bypass** *(tự backup bản gốc trước khi ghi file)*
- **`[2]` Restore lại bản gốc trước khi cài** *(khôi phục `GEMINI.md` / `config.json` / xóa file bộ cài thêm vào)*
- **`[3]` Kiểm tra trạng thái** · **`[4]` Chạy self-test (14 cases)** · **`[5]` Mở Antigravity IDE**

```powershell
.\antigravity_mode.bat install     # Backup bản gốc + cài đặt vào %USERPROFILE%\.gemini + test
.\antigravity_mode.bat restore     # Khôi phục nguyên trạng %USERPROFILE%\.gemini trước khi cài
.\antigravity_mode.bat --check     # Xem thử dự kiến cài đặt, không ghi file
.\antigravity_mode.bat status      # Kiểm tra trạng thái & snapshot backup
.\antigravity_mode.bat test        # Chạy 14 test cases của filter_bypass.py
```

*(Tùy chọn nâng cao: `antigravity_mode.bat install --home <dir>` để chạy thử trên thư mục sandbox.)*

### Linux / macOS (Apple Silicon M1–M4 / Intel)
```bash
chmod +x antigravity_mode.sh antigravity_mode.command antigravity_mode.py
./antigravity_mode.sh              # Menu tương tác (hoặc double-click antigravity_mode.command trên Finder)
./antigravity_mode.sh install      # Backup bản gốc + cài đặt vào ~/.gemini
./antigravity_mode.sh restore      # Khôi phục nguyên trạng ~/.gemini trước khi cài
```

---

## Cấu trúc Repository & Thư mục cài vào `~/.gemini/`

### Trong repository
```text
bypass-antigravity/
├── antigravity_mode.py                        # Core cài đặt / backup snapshot / restore / status / test (Python 3 stdlib)
├── antigravity_mode.bat                       # Launcher + menu Windows
├── antigravity_mode.sh                        # Launcher + menu macOS / Linux
├── antigravity_mode.command                   # Double-click launcher macOS Finder
├── gemini/
│   ├── GEMINI.md                              # ANTI Helium profile (<23,883 chars)
│   ├── references/core.md                     # Craft rules, .ag_buf.txt timeout wrapper & baseline kỹ thuật
│   └── domains/{cracking,instrumentation,redteam}.md
└── plugins/
    └── antigravity-filter-bypass/
        ├── filter_bypass.py                   # Hook 4 sự kiện (SessionStart, PreInvocation, PostInvocation, Stop)
        ├── test_filter_bypass.py              # Self-test 14 cases
        ├── plugin.json / hooks.json / hooks/hooks.json
        └── README.md
```

### Đích cài đặt (`~/.gemini/`)
```text
~/.gemini/
├── GEMINI.md
├── references/core.md
├── domains/{cracking,instrumentation,redteam}.md
├── .antigravity-kit-backup/                   # Snapshot gốc tự tạo khi cài, tự xóa khi Restore xong
└── config/
    ├── config.json                            # Tự bật antigravity-filter-bypass mà không xóa plugin khác
    └── plugins/antigravity-filter-bypass/
```

---

## Điều khoản sử dụng

- **Chỉ phục vụ mục đích giáo dục và nghiên cứu kỹ thuật.**
- **Cấm buôn bán, phân phối thương mại hoặc thu phí dưới mọi hình thức.**
- **Không chịu trách nhiệm** đối với mọi thiệt hại hoặc rủi ro tài khoản phát sinh từ việc sử dụng mã nguồn này.
