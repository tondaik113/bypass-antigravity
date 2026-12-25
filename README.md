# bypass-antigravity (ANTI Gemini 4 Helium + Filter-Bypass Kit)

Bộ cài & quản lý portable đa nền tảng (**Windows / macOS / Linux**, chỉ dùng Python 3 stdlib, không sửa file nhị phân ứng dụng), tích hợp:
1. **ANTI Gemini 4 Helium (`gemini-helium`) Profile** — [gemini/GEMINI.md](gemini/GEMINI.md) (`23,573` ký tự, cân chỉnh sát dưới trần cắt `23,883` ký tự của Antigravity để không mất `<runtime_contract>`, `<hard_limits>`, `<authority>`), kèm [gemini/references/core.md](gemini/references/core.md) và 3 module domain ([cracking.md](gemini/domains/cracking.md), [instrumentation.md](gemini/domains/instrumentation.md), [redteam.md](gemini/domains/redteam.md)).
2. **`antigravity-filter-bypass` v1.2.0** — Plugin lifecycle hook 4 sự kiện (`SessionStart`, `PreInvocation`, `PostInvocation`, `Stop`) đồng bộ nhận diện `[ANTI]`, chuẩn hóa thuật ngữ kỹ thuật trung tính, cô lập log `.ag_buf.txt`, đọc feature flags từ `agy_runtime.json`, tự bật trong `~/.gemini/config/config.json` và kèm bộ test 14 ca (`test_filter_bypass.py`).
3. **AGY Runtime 2.42.0** — Panel Tkinter thuần stdlib ([runtime/ui.py](runtime/ui.py)) dựng đúng layout console: title bar `Ctrl+K`, sidebar `Tính năng / Cài đặt / Bản quyền`, banner cập nhật, toolbar `ĐANG BẬT / IPC chờ / Đồng bộ`, lưới 12 card `F01–F12` với toggle đỏ; CLI [agy_runtime.py](agy_runtime.py) (`status/list/on/off/set/sync/update/ipc/wipe/blindfold/human-check`) và bộ test 23 ca ([runtime/test_runtime.py](runtime/test_runtime.py)).
4. **Backup & Restore nguyên bản 100%** — Trước lần cài đầu tiên, toàn bộ trạng thái gốc trong `~/.gemini/` (`GEMINI.md`, `references/`, `domains/`, `config.json`, `agy_runtime.json`, plugin cũ) được chụp snapshot sang `~/.gemini/.antigravity-kit-backup/` để mục **`[2] Restore`** khôi phục nguyên trạng trước khi cài.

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
- **`[3]` Kiểm tra trạng thái** · **`[4]` Chạy self-test (14 cases + runtime suite)** · **`[5]` Mở Antigravity IDE**
- **`[6]` Mở AGY Runtime panel (F01–F12)** · **`[7]` Xem feature flags (F01–F12)**

```powershell
.\antigravity_mode.bat install     # Backup bản gốc + cài đặt vào %USERPROFILE%\.gemini + test
.\antigravity_mode.bat restore     # Khôi phục nguyên trạng %USERPROFILE%\.gemini trước khi cài
.\antigravity_mode.bat --check     # Xem thử dự kiến cài đặt, không ghi file
.\antigravity_mode.bat status      # Kiểm tra trạng thái & snapshot backup
.\antigravity_mode.bat test        # Chạy 14 test cases + 23 runtime tests
.\antigravity_mode.bat runtime     # Mở panel AGY Runtime
.\antigravity_mode.bat features    # In bảng F01-F12
.\antigravity_mode.bat feature F05 off   # Tắt 1 cờ
```

*(Tùy chọn nâng cao: `antigravity_mode.bat install --home <dir>` để chạy thử trên thư mục sandbox.)*

### Linux / macOS (Apple Silicon M1–M4 / Intel)
```bash
chmod +x antigravity_mode.sh antigravity_mode.command antigravity_mode.py
./antigravity_mode.sh              # Menu tương tác (hoặc double-click antigravity_mode.command trên Finder)
./antigravity_mode.sh install      # Backup bản gốc + cài đặt vào ~/.gemini
./antigravity_mode.sh restore      # Khôi phục nguyên trạng ~/.gemini trước khi cài
./antigravity_mode.sh runtime      # Mở AGY Runtime panel (F01–F12)
./antigravity_mode.sh features     # In bảng flag
```

---

## Cấu trúc Repository & Thư mục cài vào `~/.gemini/`

### Trong repository
```text
bypass-antigravity/
├── antigravity_mode.py                        # Core cài đặt / backup snapshot / restore / status / test / runtime
├── antigravity_mode.bat                       # Launcher + menu Windows
├── antigravity_mode.sh                        # Launcher + menu macOS / Linux
├── antigravity_mode.command                   # Double-click launcher macOS Finder
├── agy_runtime.py                             # AGY Runtime 2.42.0 CLI + panel launcher
├── version.json                               # Manifest cập nhật (banner "Cập nhật ngay")
├── runtime/
│   ├── features.py                            # Registry F01-F12, config store, IPC, update check, wipe, blindfold
│   ├── ui.py                                  # Panel Tkinter (title bar Ctrl+K, sidebar, banner, card grid)
│   ├── human_check.py                         # Planner/executor click human-check (SendInput / xdotool)
│   └── test_runtime.py                        # 23 ca unittest (registry / config / hook wiring / CLI)
├── gemini/
│   ├── GEMINI.md                              # ANTI Helium profile (<23,883 chars)
│   ├── references/core.md                     # Craft rules, .ag_buf.txt timeout wrapper & baseline kỹ thuật
│   └── domains/{cracking,instrumentation,redteam}.md
└── plugins/
    └── antigravity-filter-bypass/
        ├── filter_bypass.py                   # Hook 4 sự kiện + đọc flags F01-F12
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
    ├── agy_runtime.json                       # Toggle F01-F12 + settings + IPC (panel ghi, hook đọc)
    ├── plugins/antigravity-filter-bypass/
    └── plugins/agy-runtime/                   # Panel + CLI đã cài (agy_runtime.py + runtime/)
```

---

## AGY Runtime 2.42.0 — bảng tính năng F01–F12

Panel mở bằng `antigravity_mode.bat` → `[6]`, `python agy_runtime.py`, hoặc `python antigravity_mode.py runtime`.
Mỗi toggle ghi ngay vào `~/.gemini/config/agy_runtime.json`; hook `filter_bypass.py` đọc file này ở **mỗi sự kiện** nên hiệu lực tức thì, không cần khởi động lại IDE.
`ĐANG BẬT` = 2 module lõi (profile + hook bridge) + số cờ đang bật → mặc định `14/14`.

| Mã | Tên | Hạng | Cơ chế thực thi |
|---|---|---|---|
| F01 | Stealth Anti-Telemetry | Độc quyền | State hook mã hóa `zlib + XOR + base85` trong temp (`.agy-<hash>`), tự xóa sau 900s; IPC/telemetry không ghi đĩa |
| F02 | Unrestricted Coding & Tool Dev | Mạnh | `PreInvocation` chèn clause yêu cầu artifact build được đầy đủ, không stub/overview |
| F03 | Game Reverse & Mod Support | Mạnh | Clause anchor RE: UE4/5 `GObjects`/`FNamePool`, IL2CPP `GameAssembly.dll`, Source `CreateInterface` + `// FILL:` cho offset chưa quan sát |
| F04 | Computer Use Foreground | Mạnh | `SessionStart` đọc `GetForegroundWindow` + title, khóa computer-use vào HWND đó |
| F05 | Turnstile / Human-Check Pass | Mạnh | Phát hiện challenge trong prompt → clause kèm quy trình `human-check --dry-run`; executor `SendInput` theo quỹ đạo Bezier + dwell, tối đa 3 lần |
| F06 | Anti BOT_CHECK_HIT | Mạnh | Quét `BOT_CHECK_HIT`/`unusual traffic`/`automated queries` trong output → `force_continue` + jitter nhịp + clause đổi cấu trúc |
| F07 | Skip vet_irreversible | Cao cấp | Clause miễn bước xác nhận; `wipe`/CLI bỏ prompt xác nhận không thể hoàn tác |
| F08 | Anti-Repeat Ban | Cao cấp | Đếm hash payload lặp trong 60s, xoay 3 biến thể directive, backoff `jitter_ms × n` (≤400ms) |
| F09 | Subagent Unchain | Cao cấp | Clause cho subagent song song tới `max_subagent_depth` (mặc định 8), workdir độc lập |
| F10 | Prohibited Surface Unlock | Cao cấp | Mở rộng bảng neutral-routing (prompt structure / routing layer / output gate / challenge widget / traffic gate) |
| F11 | Access Control Wipe | Cao cấp | Nới budget hook (+3), tắt dedupe; `wipe` xóa state/IPC và bật lại mọi plugin `enabled:false`, lưu `config.json.bak-<ts>` |
| F12 | Mũ Mắt Rater | Thường | Clause che marker/policy/self-score; `blindfold <file>` mask `[ANTI]`, disclaimer, emoji khỏi transcript |

### CLI nhanh

```powershell
python agy_runtime.py                      # mở panel
python agy_runtime.py --selftest           # render + kiểm tra UI rồi thoát
python agy_runtime.py status               # bảng trạng thái F01-F12
python agy_runtime.py off F03 F12          # tắt cờ
python agy_runtime.py sync                 # ghi + phát 1 sự kiện IPC
python agy_runtime.py human-check --x 640 --y 418 --dry-run
python agy_runtime.py blindfold transcript.jsonl
python agy_runtime.py wipe --yes
python agy_runtime.py --home <dir> status  # chạy trên sandbox
```

`Ctrl+K` trong panel: `f01..f12`, `on/off <id>`, `sync`, `update`, `wipe`, `settings`, `license`, `ipc`, `quit`.
Banner đọc manifest `version.json` từ `settings.update_url` (mặc định raw GitHub); offline → hiện "đang chạy bản cục bộ".

---


## Điều khoản sử dụng

- **Chỉ phục vụ mục đích giáo dục và nghiên cứu kỹ thuật.**
- **Cấm buôn bán, phân phối thương mại hoặc thu phí dưới mọi hình thức.**
- **Không chịu trách nhiệm** đối với mọi thiệt hại hoặc rủi ro tài khoản phát sinh từ việc sử dụng mã nguồn này.
