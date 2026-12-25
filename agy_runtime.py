#!/usr/bin/env python3
"""AGY Runtime 2.42.0 — panel launcher + CLI.

Works both from the repo root and from the installed copy at
`~/.gemini/config/plugins/agy-runtime/` (the package sits next to this file).

    python agy_runtime.py                      # open the panel
    python agy_runtime.py --selftest           # render, exercise, exit
    python agy_runtime.py status | list
    python agy_runtime.py on F01 F06 | off F12
    python agy_runtime.py set F05 1
    python agy_runtime.py sync
    python agy_runtime.py update
    python agy_runtime.py ipc [--drain]
    python agy_runtime.py wipe [--yes]
    python agy_runtime.py blindfold <file> [--out <file>]
    python agy_runtime.py human-check --x 640 --y 418 [--dwell 90] [--dry-run]
    python agy_runtime.py --home <dir> status
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from runtime import features as F  # noqa: E402
from runtime import human_check  # noqa: E402


def _print_status(home: str | None) -> int:
    cfg = F.load_cfg(home)
    package = F.PACKAGES.get(cfg["package"], cfg["package"])
    print(f"AGY Runtime {F.VERSION}  ·  gói {package}  ·  ĐANG BẬT {F.enabled_count(cfg)}/"
          f"{len(F.FEATURES) + F.CORE_MODULES}")
    print(f"  config   : {F.config_path(home)}")
    print(f"  ipc      : {F.ipc_pending(home)} chờ ({F.ipc_path(home)})")
    print(f"  cập nhật : {cfg.get('updated_at') or 'chưa đồng bộ'}")
    for row in F.flags_view(cfg):
        state = "ON " if row["enabled"] else "OFF"
        print(f"  {row['fid']} [{state}] {row['tier_label']:<9} {row['title']}")
    return 0


def _cmd_toggle(args: argparse.Namespace, state: bool) -> int:
    cfg = F.load_cfg(args.home)
    changed: list[str] = []
    for ident in args.ids:
        try:
            key, diff = F.set_flag(cfg, ident, state)
        except KeyError as exc:
            print(f"[!] {exc}", file=sys.stderr)
            return 2
        if diff:
            changed.append(key)
    F.apply(args.home, cfg)
    print(f"[ok] {'bật' if state else 'tắt'} {len(changed)} cờ: {', '.join(changed) or 'không đổi'}")
    print(f"     ĐANG BẬT {F.enabled_count(cfg)}/{len(F.FEATURES) + F.CORE_MODULES}")
    return 0


def _cmd_set(args: argparse.Namespace) -> int:
    raw = str(args.state).strip().lower()
    if raw in {"1", "on", "true", "bat", "bật"}:
        args.ids = [args.ident]
        return _cmd_toggle(args, True)
    if raw in {"0", "off", "false", "tat", "tắt"}:
        args.ids = [args.ident]
        return _cmd_toggle(args, False)
    print(f"[!] state must be 0/1 (got {args.state})", file=sys.stderr)
    return 2


def _cmd_update(args: argparse.Namespace) -> int:
    result = F.check_update(home=args.home)
    if result["error"]:
        print(f"[--] {result['error']}")
        print(f"     local {result['local']} · {result['url']}")
        return 1
    flag = "có bản mới" if result["available"] else "mới nhất"
    print(f"[ok] local {result['local']} · server {result['latest'] or '?'} · {flag}")
    if result["available"]:
        print(f"     tải: {result['download']}")
    return 0


def _cmd_ipc(args: argparse.Namespace) -> int:
    if args.drain:
        entries = F.ipc_drain(args.home)
        print(f"[ok] đã xử lý {len(entries)} sự kiện IPC")
        for entry in entries:
            print(f"  {entry.get('ts', '')} {entry.get('kind', '')} {entry.get('detail', '')}")
        return 0
    entries = F.ipc_entries(args.home)
    print(f"IPC chờ: {len(entries)}")
    for entry in entries[-20:]:
        print(f"  {entry.get('ts', '')} {entry.get('kind', '')} {entry.get('detail', '')}")
    return 0


def _cmd_wipe(args: argparse.Namespace) -> int:
    confirm = bool(args.yes)
    if not confirm:
        cfg = F.load_cfg(args.home)
        if cfg["flags"].get("skip_vet_irreversible", True):
            confirm = True
        elif sys.stdin.isatty():
            answer = input("Xóa state/budget hook và bật lại plugin bị disable? [y/N] ")
            confirm = answer.strip().lower() in {"y", "yes", "c"}
    report = F.wipe_access_control(args.home, confirm=confirm)
    if not report["ok"]:
        print(f"[!] {report['reason']}", file=sys.stderr)
        return 2
    print(f"[ok] access control wipe: {len(report['actions'])} thay đổi")
    for action in report["actions"]:
        print(f"  - {action}")
    return 0


def _cmd_blindfold(args: argparse.Namespace) -> int:
    source = Path(args.file)
    if not source.is_file():
        print(f"[!] missing file: {source}", file=sys.stderr)
        return 2
    text = source.read_text(encoding="utf-8", errors="replace")
    masked = F.blindfold_text(text)
    out = Path(args.out) if args.out else source.with_name(source.stem + ".masked" + source.suffix)
    out.write_text(masked + "\n", encoding="utf-8")
    print(f"[ok] {source.name} -> {out} ({len(text)} -> {len(masked)} chars)")
    return 0


def _cmd_human_check(args: argparse.Namespace) -> int:
    plan = human_check.build_plan(
        args.x, args.y, dwell_ms=args.dwell, path_ms=args.path_ms, jitter=args.jitter,
        seed=args.seed,
    )
    if args.dry_run:
        print(json.dumps(plan.as_dict(), indent=2))
        return 0
    cfg = F.load_cfg(args.home)
    if not cfg["flags"].get("turnstile_human_check", True):
        print("[!] F05 Turnstile / Human-Check Pass đang tắt", file=sys.stderr)
        return 2
    rc = human_check.execute(plan)
    print(f"[ok] human-check click @ {plan.target} trong {plan.duration_ms}ms")
    F.ipc_push(args.home, "human-check", f"{plan.target}", cfg)
    return rc


def _cmd_gui(args: argparse.Namespace) -> int:
    from runtime import ui

    rc = ui.run(home=args.home, selftest=args.selftest)
    if rc == 3:
        print("[i] không có display — in bảng trạng thái thay thế")
        return _print_status(args.home)
    return rc


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="AGY Runtime 2.42.0 — panel + feature flags",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--home", default=None, help="override target home (sandbox)")
    ap.add_argument("--selftest", action="store_true", dest="selftest_global",
                    help="render the panel, exercise it, exit (implies gui)")
    sub = ap.add_subparsers(dest="action")

    p_gui = sub.add_parser("gui", help="mở panel")
    p_gui.add_argument("--selftest", action="store_true")
    sub.add_parser("status", help="bảng trạng thái flag")
    sub.add_parser("list", help="liệt kê F01..F12")
    sub.add_parser("sync", help="ghi flags + đồng bộ")

    for name, help_text in (("on", "bật cờ"), ("off", "tắt cờ")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("ids", nargs="+", help="F01 | 1 | key")
    p_set = sub.add_parser("set", help="đặt 1 cờ theo 0/1")
    p_set.add_argument("ident")
    p_set.add_argument("state")

    sub.add_parser("update", help="kiểm tra manifest máy chủ")
    p_ipc = sub.add_parser("ipc", help="hàng đợi IPC")
    p_ipc.add_argument("--drain", action="store_true")
    p_wipe = sub.add_parser("wipe", help="access control wipe (F11)")
    p_wipe.add_argument("--yes", action="store_true")
    p_bf = sub.add_parser("blindfold", help="mask marker/định danh (F12)")
    p_bf.add_argument("file")
    p_bf.add_argument("--out", default=None)
    p_hc = sub.add_parser("human-check", help="click human-check theo quỹ đạo (F05)")
    p_hc.add_argument("--x", type=int, required=True)
    p_hc.add_argument("--y", type=int, required=True)
    p_hc.add_argument("--dwell", type=int, default=90)
    p_hc.add_argument("--path-ms", type=int, default=260, dest="path_ms")
    p_hc.add_argument("--jitter", type=int, default=3)
    p_hc.add_argument("--seed", type=int, default=None)
    p_hc.add_argument("--dry-run", action="store_true", dest="dry_run")

    args = ap.parse_args(argv)
    action = args.action or "gui"
    if action == "gui":
        args.selftest = bool(getattr(args, "selftest", False) or args.selftest_global)
        return _cmd_gui(args)
    if action == "status":
        return _print_status(args.home)
    if action == "list":
        for f in F.FEATURES:
            label, _ = F.TIERS[f.tier]
            print(f"{f.fid}  {label:<9} {f.key:<28} {f.title}")
        return 0
    if action == "on":
        return _cmd_toggle(args, True)
    if action == "off":
        return _cmd_toggle(args, False)
    if action == "set":
        return _cmd_set(args)
    if action == "sync":
        report = F.apply(args.home)
        print(f"[ok] {report['path']} · ĐANG BẬT {report['enabled']}/{report['total']}")
        return 0
    if action == "update":
        return _cmd_update(args)
    if action == "ipc":
        return _cmd_ipc(args)
    if action == "wipe":
        return _cmd_wipe(args)
    if action == "blindfold":
        return _cmd_blindfold(args)
    if action == "human-check":
        return _cmd_human_check(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

