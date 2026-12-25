#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE_PY="${SCRIPT_DIR}/antigravity_mode.py"

if [ ! -f "${MODE_PY}" ]; then
    echo "[ERROR] Khong tim thay antigravity_mode.py tai ${SCRIPT_DIR}" >&2
    exit 1
fi

PY_RUN=""
for cand in \
    "$(command -v python3 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3" \
    "/usr/local/bin/python3" \
    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3" \
    "${HOME}/.pyenv/shims/python3" \
    "/usr/bin/python3" \
    "$(command -v python 2>/dev/null || true)"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
        if "$cand" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >/dev/null 2>&1; then
            PY_RUN="$cand"
            break
        fi
    fi
done

if [ -z "$PY_RUN" ]; then
    echo "[ERROR] Khong tim thay Python 3.8+. Cai qua: brew install python (macOS) / apt install python3 (Linux)." >&2
    exit 1
fi

if [ $# -gt 0 ]; then
    exec "$PY_RUN" -B "$MODE_PY" "$@"
fi

IDE_APP=""
for app in "/Applications/Antigravity IDE.app" "/Applications/Antigravity.app" "${HOME}/Applications/Antigravity IDE.app" "${HOME}/Applications/Antigravity.app"; do
    if [ -d "$app" ]; then
        IDE_APP="$app"
        break
    fi
done

while true; do
    clear 2>/dev/null || true
    echo "===================================================================="
    echo "  ANTIGRAVITY ANTI HELIUM + BYPASS MANAGER (macOS / Linux)"
    echo "===================================================================="
    echo "  Python : $PY_RUN"
    if [ -n "$IDE_APP" ]; then
        echo "  IDE    : $IDE_APP"
    else
        echo "  IDE    : [Chua tim thay tu dong]"
    fi
    echo "--------------------------------------------------------------------"
    "$PY_RUN" -B "$MODE_PY" status || true
    echo "--------------------------------------------------------------------"
    echo "  [1] Cai / Dong bo ANTI Helium + Filter-Bypass (backup ban goc)"
    echo "  [2] Restore lai ban goc truoc khi cai"
    echo "  [3] Kiem tra trang thai (Status)"
    echo "  [4] Chay self-test (14 cases + runtime suite)"
    echo "  [5] Mo Antigravity IDE"
    echo "  [6] Mo AGY Runtime panel (F01-F12)"
    echo "  [7] Xem feature flags (F01-F12)"
    echo "  [0] Thoat"
    echo "--------------------------------------------------------------------"
    echo ""
    read -r -p "Chon che do [0-7]: " CHOICE || exit 0
    case "${CHOICE}" in
        1) echo ""; "$PY_RUN" -B "$MODE_PY" install; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        2) echo ""; "$PY_RUN" -B "$MODE_PY" restore; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        3) echo ""; "$PY_RUN" -B "$MODE_PY" status; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        4) echo ""; "$PY_RUN" -B "$MODE_PY" test; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        5)
            if [ -n "$IDE_APP" ] && command -v open >/dev/null 2>&1; then
                open -a "$IDE_APP"
            else
                echo "[!!] Hay mo Antigravity IDE thu cong."
            fi
            sleep 1
            ;;
        6) echo ""; "$PY_RUN" -B "$MODE_PY" runtime; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        7) echo ""; "$PY_RUN" -B "$MODE_PY" features; echo ""; read -r -p "Nhan Enter de tiep tuc..." _ ;;
        0) exit 0 ;;
        *) ;;
    esac
done
