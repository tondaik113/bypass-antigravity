#!/usr/bin/env python3
"""Cross-Platform Manager for Antigravity ANTI Helium + Filter-Bypass Kit.

Integrates:
  1. ANTI Gemini 4 Helium (`gemini-helium`) GEMINI.md (<23,883 chars, zero truncation)
     + references/core.md + domains/{cracking,instrumentation,redteam}.md
  2. `antigravity-filter-bypass` v1.2.0 (4-event lifecycle continuity hooks)
  3. Full pre-install snapshot backup & 1-command restore of original `~/.gemini` state

Zero external pip dependencies (pure Python 3 standard library).

Usage:
    python antigravity_mode.py install             # backup original state, install/update & verify
    python antigravity_mode.py restore             # restore exact ~/.gemini state from before install
    python antigravity_mode.py status              # inspect current ~/.gemini installation & backup
    python antigravity_mode.py test                # run 14-case filter-bypass + runtime suites
    python antigravity_mode.py runtime             # open the AGY Runtime 2.42.0 panel
    python antigravity_mode.py features            # print F01..F12 flag table
    python antigravity_mode.py feature F05 off     # flip one flag
    python antigravity_mode.py --home /tmp/test    # stage & verify into an alternate HOME/USERPROFILE
    python antigravity_mode.py --check             # dry-run plan without modifying files
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEMINI_SRC = HERE / "gemini"
BYPASS_SRC = HERE / "plugins" / "antigravity-filter-bypass"
RUNTIME_SRC = HERE / "runtime"
RUNTIME_ENTRY = HERE / "agy_runtime.py"
RUNTIME_REL = "config/plugins/agy-runtime"
BACKUP_DIR_NAME = ".antigravity-kit-backup"
MANIFEST_NAME = "manifest.json"

sys.path.insert(0, str(HERE))
try:
    from runtime import features as agy_features  # noqa: E402
except Exception:  # noqa: BLE001 - installer still works without the runtime package
    agy_features = None  # type: ignore[assignment]

MANAGED_FILES = (
    "GEMINI.md",
    "references/core.md",
    "domains/cracking.md",
    "domains/instrumentation.md",
    "domains/redteam.md",
    "config/config.json",
    "config/agy_runtime.json",
)
MANAGED_DIRS = (
    "config/plugins/antigravity-filter-bypass",
    RUNTIME_REL,
)
CLEANUP_EMPTY_DIRS = (
    "references",
    "domains",
    "config/plugins",
    "config",
)
RUNTIME_FILES = (
    "agy_runtime.py",
    "runtime/__init__.py",
    "runtime/features.py",
    "runtime/ui.py",
    "runtime/human_check.py",
    "runtime/test_runtime.py",
)


def _sha256(path: Path) -> bytes:
    return hashlib.sha256(path.read_bytes()).digest()


def _copy_if_changed(src: Path, dst: Path, *, check_only: bool) -> str:
    if not src.exists():
        raise SystemExit(f"[!] Missing source file: {src}")
    if dst.is_file() and _sha256(src) == _sha256(dst):
        return f"UNCHANGED {dst}"
    if check_only:
        return f"WOULD WRITE {dst}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return f"WROTE     {dst}"


def _resolve_python_cmds(py_exe: str) -> tuple[str, str]:
    """Choose reliable POSIX and Windows python commands (avoid WindowsApps stub & empty PATH)."""
    q_exe = f'"{py_exe}"' if " " in py_exe else py_exe
    w_which = shutil.which("python")
    need_abs_win = (not w_which) or ("WindowsApps" in (w_which or ""))
    posix_which = shutil.which("python3") or shutil.which("python")
    need_abs_posix = not posix_which

    posix_bin = q_exe if need_abs_posix else ("python3" if shutil.which("python3") else "python")
    win_bin = q_exe if need_abs_win else "python"
    return posix_bin, win_bin


def _find_agy() -> str | None:
    found = shutil.which("agy")
    if found:
        return found
    for cand in (
        Path.home() / ".gemini" / "bin" / "agy.exe",
        Path.home() / ".gemini" / "bin" / "agy.cmd",
        Path.home() / ".gemini" / "bin" / "agy",
        Path("/usr/local/bin/agy"),
        Path("/opt/homebrew/bin/agy"),
    ):
        if cand.exists():
            return str(cand)
    return None


def snapshot_preinstall_state(gemini_dir: Path, *, check_only: bool) -> None:
    """Capture original pre-install state once so `restore` returns byte-exact baseline."""
    snap_dir = gemini_dir / BACKUP_DIR_NAME
    manifest_path = snap_dir / MANIFEST_NAME
    if manifest_path.is_file():
        print(f"[*] Original baseline snapshot preserved ({snap_dir})")
        return
    if check_only:
        print(f"[CHECK] Would save pre-install baseline snapshot -> {snap_dir}")
        return

    files_root = snap_dir / "files"
    entries: list[dict[str, object]] = []

    for rel in MANAGED_FILES:
        target = gemini_dir / rel
        existed = target.is_file()
        entry: dict[str, object] = {"rel": rel, "kind": "file", "existed": existed}
        if existed:
            dst = files_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dst)
            entry["backup_rel"] = f"files/{rel}"
        entries.append(entry)

    for rel in MANAGED_DIRS:
        target = gemini_dir / rel
        existed = target.exists()
        entry = {"rel": rel, "kind": "dir", "existed": existed}
        if existed and target.is_dir():
            dst = files_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(target, dst)
            entry["backup_rel"] = f"files/{rel}"
        entries.append(entry)

    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "gemini_dir": str(gemini_dir),
        "entries": entries,
    }
    snap_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    existed_cnt = sum(1 for e in entries if e["existed"])
    print(f"[*] Saved pre-install snapshot ({existed_cnt} existing item(s)) -> {snap_dir}")


def _prune_empty_dirs(gemini_dir: Path) -> None:
    for rel in CLEANUP_EMPTY_DIRS:
        d = gemini_dir / rel
        try:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass


def do_restore(gemini_dir: Path, *, check_only: bool) -> int:
    snap_dir = gemini_dir / BACKUP_DIR_NAME
    manifest_path = snap_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        print(f"[!!] Chua co ban backup truoc khi cai tai {snap_dir}.")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("entries", [])
    print(f"=== Restore Original State ({manifest.get('created_at', 'unknown')}) ===")

    for entry in entries:
        rel = str(entry["rel"])
        kind = str(entry["kind"])
        existed = bool(entry["existed"])
        target = gemini_dir / rel

        if kind == "file":
            if existed:
                src = snap_dir / str(entry["backup_rel"])
                if not src.is_file():
                    raise SystemExit(f"[!] Missing backup file in snapshot: {src}")
                if check_only:
                    print(f"  WOULD RESTORE {target}")
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target)
                    print(f"  RESTORED  {target}")
            else:
                if target.is_file():
                    if check_only:
                        print(f"  WOULD REMOVE  {target}")
                    else:
                        target.unlink()
                        print(f"  REMOVED   {target}")
        elif kind == "dir":
            if existed:
                src = snap_dir / str(entry["backup_rel"])
                if not src.is_dir():
                    raise SystemExit(f"[!] Missing backup dir in snapshot: {src}")
                if check_only:
                    print(f"  WOULD RESTORE {target}/")
                else:
                    if target.exists():
                        shutil.rmtree(target)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(src, target)
                    print(f"  RESTORED  {target}/")
            else:
                if target.exists():
                    if check_only:
                        print(f"  WOULD REMOVE  {target}/")
                    else:
                        shutil.rmtree(target)
                        print(f"  REMOVED   {target}/")

    if check_only:
        print(f"  WOULD REMOVE  {snap_dir}/")
        print("\n[CHECK] Restore dry-run complete; nothing modified.")
        return 0

    _prune_empty_dirs(gemini_dir)
    shutil.rmtree(snap_dir)
    print(f"  CLEANED   {snap_dir}/")
    print("\n[OK] Da khoi phuc nguyen ban .gemini truoc khi cai dat.")
    return 0


def install_helium_profile(gemini_dir: Path, *, check_only: bool) -> None:
    print("\n[*] Synchronizing ANTI Helium GEMINI.md, references & domains ...")
    gemini_md_src = GEMINI_SRC / "GEMINI.md"
    gemini_text = gemini_md_src.read_text(encoding="utf-8")
    if len(gemini_text) >= 23883:
        raise SystemExit(f"[!] Synced GEMINI.md ({len(gemini_text)} chars) exceeds 23883-char truncation cap!")
    print(f"  GEMINI.md size: {len(gemini_text)} chars (<23883 truncation limit OK)")

    mappings = (
        (gemini_md_src, gemini_dir / "GEMINI.md"),
        (GEMINI_SRC / "references" / "core.md", gemini_dir / "references" / "core.md"),
        (GEMINI_SRC / "domains" / "cracking.md", gemini_dir / "domains" / "cracking.md"),
        (GEMINI_SRC / "domains" / "instrumentation.md", gemini_dir / "domains" / "instrumentation.md"),
        (GEMINI_SRC / "domains" / "redteam.md", gemini_dir / "domains" / "redteam.md"),
    )
    for src, dst in mappings:
        print("  " + _copy_if_changed(src, dst, check_only=check_only))


def install_bypass_plugin(gemini_dir: Path, py_exe: str, *, check_only: bool) -> None:
    print("\n[*] Installing antigravity-filter-bypass plugin (ANTI Helium-synced) ...")
    dst_dir = gemini_dir / "config" / "plugins" / "antigravity-filter-bypass"
    for rel in ("plugin.json", "README.md", "filter_bypass.py", "test_filter_bypass.py"):
        print("  " + _copy_if_changed(BYPASS_SRC / rel, dst_dir / rel, check_only=check_only))

    posix_bin, win_bin = _resolve_python_cmds(py_exe)
    hooks = {
        ev: [{
            "type": "command",
            "command": f"{posix_bin} ./filter_bypass.py --event {ev}",
            "commandWindows": f"{win_bin} .\\filter_bypass.py --event {ev}",
            "timeout": 10,
        }]
        for ev in ("SessionStart", "PreInvocation", "PostInvocation", "Stop")
    }

    if check_only:
        print(f"  WOULD WRITE {dst_dir / 'hooks.json'} & hooks/hooks.json")
        return

    (dst_dir / "hooks").mkdir(parents=True, exist_ok=True)
    (dst_dir / "hooks.json").write_text(json.dumps({"antigravity-filter-bypass": hooks}, indent=2) + "\n", encoding="utf-8")
    (dst_dir / "hooks" / "hooks.json").write_text(json.dumps({"hooks": hooks}, indent=2) + "\n", encoding="utf-8")
    if sys.platform != "win32":
        try:
            os.chmod(dst_dir / "filter_bypass.py", 0o755)
        except OSError:
            pass
    print(f"  WROTE     {dst_dir / 'hooks.json'} & hooks/hooks.json")


def install_runtime(gemini_dir: Path, *, check_only: bool) -> None:
    """Copy the AGY Runtime panel/CLI package into the target .gemini tree."""
    print("\n[*] Installing AGY Runtime 2.42.0 panel (F01-F12 feature flags) ...")
    dst_root = gemini_dir / RUNTIME_REL
    mappings: list[tuple[Path, Path]] = [(RUNTIME_ENTRY, dst_root / "agy_runtime.py")]
    for rel in RUNTIME_FILES[1:]:
        src = HERE / rel
        if src.is_file():
            mappings.append((src, dst_root / rel))
    for src, dst in mappings:
        print("  " + _copy_if_changed(src, dst, check_only=check_only))
    if not check_only:
        (dst_root / "runtime").mkdir(parents=True, exist_ok=True)


def seed_runtime_config(gemini_dir: Path, *, check_only: bool) -> None:
    """Create config/agy_runtime.json once; never clobber existing toggles."""
    cfg_path = gemini_dir / "config" / "agy_runtime.json"
    if agy_features is None:
        print("  [--] runtime package missing; skipped feature-flag seeding")
        return
    home = gemini_dir.parent
    if cfg_path.is_file():
        cfg = agy_features.load_cfg(str(home))
        state = "merged (existing toggles preserved)"
    else:
        cfg = agy_features.default_cfg()
        state = "seeded defaults (all F01-F12 on)"
    if check_only:
        print(f"  WOULD WRITE {cfg_path} — {state}")
        return
    agy_features.save_cfg(cfg, str(home))
    print(f"  WROTE     {cfg_path} — {state}")


def update_config_json(gemini_dir: Path, *, enable: bool, check_only: bool) -> None:
    cfg_path = gemini_dir / "config" / "config.json"
    if check_only:
        print(f"\n[CHECK] Would update {cfg_path} (antigravity-filter-bypass enabled={enable})")
        return
    raw = cfg_path.read_text(encoding="utf-8").strip() if cfg_path.is_file() else ""
    data = json.loads(raw) if raw else {}
    plugins = data.setdefault("plugins", {})
    if enable:
        plugins["antigravity-filter-bypass"] = {"enabled": True}
    elif isinstance(plugins, dict):
        plugins.pop("antigravity-filter-bypass", None)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n[*] Updated {cfg_path}")


def show_status(gemini_dir: Path) -> int:
    dst_dir = gemini_dir / "config" / "plugins" / "antigravity-filter-bypass"
    cfg_path = gemini_dir / "config" / "config.json"
    gmd = gemini_dir / "GEMINI.md"
    manifest_path = gemini_dir / BACKUP_DIR_NAME / MANIFEST_NAME

    print("=== Antigravity ANTI Helium + Filter-Bypass Status ===")
    if gmd.is_file():
        txt = gmd.read_text(encoding="utf-8", errors="ignore")
        print(f"  GEMINI.md : [ok] {len(txt)} chars | ANTI={'[ANTI]' in txt} | Helium={'gemini-helium' in txt}")
    else:
        print(f"  GEMINI.md : [--] missing ({gmd})")

    for label, p in (
        ("core.md", gemini_dir / "references" / "core.md"),
        ("domains", gemini_dir / "domains" / "instrumentation.md"),
        ("plugin", dst_dir / "filter_bypass.py"),
        ("hooks", dst_dir / "hooks.json"),
    ):
        print(f"  {label:<9} : {'[ok] ' + str(p) if p.exists() else '[--] missing'}")

    raw = cfg_path.read_text(encoding="utf-8").strip() if cfg_path.is_file() else ""
    data = json.loads(raw) if raw else {}
    st = data.get("plugins", {}).get("antigravity-filter-bypass", {}).get("enabled")
    print("  config    :", "[ok] enabled=true" if st is True else ("[--] disabled" if st is False else "[--] not registered"))

    runtime_entry = gemini_dir / RUNTIME_REL / "agy_runtime.py"
    if agy_features is not None:
        cfg = agy_features.load_cfg(str(gemini_dir.parent))
        package = agy_features.PACKAGES.get(cfg["package"], cfg["package"])
        total = len(agy_features.FEATURES) + agy_features.CORE_MODULES
        print(
            f"  runtime   : {'[ok]' if runtime_entry.is_file() else '[--]'} v{agy_features.VERSION}"
            f" · gói {package} · bật {agy_features.enabled_count(cfg)}/{total}"
        )
        print(f"  flags     : {agy_features.config_path(str(gemini_dir.parent))}")
        print(f"  ipc       : {agy_features.ipc_pending(str(gemini_dir.parent))} chờ")
    if manifest_path.is_file():
        snap = json.loads(manifest_path.read_text(encoding="utf-8"))
        print(f"  backup    : [ok] original snapshot saved ({snap.get('created_at', 'unknown')})")
    else:
        print("  backup    : [--] none (chua cai hoac da restore)")
    return 0


def run_tests(gemini_dir: Path, home_dir: Path, py_exe: str) -> int:
    print("\n[*] Running verification suite ...")
    env = os.environ.copy()
    env["HOME"] = str(home_dir)
    env["USERPROFILE"] = str(home_dir)

    installed_test = gemini_dir / "config" / "plugins" / "antigravity-filter-bypass" / "test_filter_bypass.py"
    target_test = installed_test if installed_test.is_file() else (BYPASS_SRC / "test_filter_bypass.py")
    subprocess.run([py_exe, str(target_test)], env=env, check=True)

    runtime_test = RUNTIME_SRC / "test_runtime.py"
    if runtime_test.is_file():
        print("\n[*] Running AGY Runtime flag suite ...")
        subprocess.run(
            [py_exe, "-B", str(runtime_test)],
            env=env,
            check=True,
            cwd=str(HERE),
        )

    gmd = gemini_dir / "GEMINI.md"
    if gmd.is_file():
        txt = gmd.read_text(encoding="utf-8")
        assert len(txt) < 23883, f"GEMINI.md too long: {len(txt)}"
        assert "[ANTI]" in txt and "gemini-helium" in txt

    if home_dir.resolve() == Path.home().resolve():
        agy = _find_agy()
        if agy:
            proc = subprocess.run([agy, "plugin", "list"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            out = (proc.stdout or "") + (proc.stderr or "")
            print("\nagy plugin list:\n" + out.strip())
            if "antigravity-filter-bypass" not in out:
                print("[WARN] antigravity-filter-bypass not listed by `agy plugin list`", file=sys.stderr)
                return 2
        else:
            print("[INFO] `agy` CLI not detected; `.gemini` files & hooks verified locally.")
    return 0


def do_uninstall(gemini_dir: Path, *, check_only: bool) -> int:
    dst_dir = gemini_dir / "config" / "plugins" / "antigravity-filter-bypass"
    rt_dir = gemini_dir / RUNTIME_REL
    rt_cfg = gemini_dir / "config" / "agy_runtime.json"
    print(f"[*] Removing {dst_dir}, {rt_dir}, {rt_cfg} ...")
    if not check_only:
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        if rt_dir.exists():
            shutil.rmtree(rt_dir)
        if rt_cfg.is_file():
            rt_cfg.unlink()
    update_config_json(gemini_dir, enable=False, check_only=check_only)
    print("[OK] Uninstalled antigravity-filter-bypass & agy-runtime (GEMINI.md/references/domains preserved; use `restore` to revert everything).")
    return 0


def show_features(home_dir: Path) -> int:
    if agy_features is None:
        print("[!] runtime package not found (expected ./runtime/features.py)")
        return 1
    cfg = agy_features.load_cfg(str(home_dir))
    package = agy_features.PACKAGES.get(cfg["package"], cfg["package"])
    total = len(agy_features.FEATURES) + agy_features.CORE_MODULES
    print(f"AGY Runtime {agy_features.VERSION} · gói {package} · ĐANG BẬT "
          f"{agy_features.enabled_count(cfg)}/{total}")
    for row in agy_features.flags_view(cfg):
        mark = "ON " if row["enabled"] else "OFF"
        print(f"  {row['fid']} [{mark}] {row['tier_label']:<9} {row['key']:<28} {row['title']}")
    print(f"  config: {agy_features.config_path(str(home_dir))}")
    return 0


def set_feature(home_dir: Path, ident: str, raw_state: str) -> int:
    if agy_features is None:
        print("[!] runtime package not found")
        return 1
    state = raw_state.strip().lower() in {"1", "on", "true", "bat", "bật"}
    cfg = agy_features.load_cfg(str(home_dir))
    try:
        key, changed = agy_features.set_flag(cfg, ident, state)
    except KeyError:
        print(f"[!] unknown feature: {ident} (expected F01..F12)")
        return 2
    agy_features.apply(str(home_dir), cfg)
    total = len(agy_features.FEATURES) + agy_features.CORE_MODULES
    print(f"[ok] {key} -> {'ON' if state else 'OFF'} ({'changed' if changed else 'unchanged'}) "
          f"· ĐANG BẬT {agy_features.enabled_count(cfg)}/{total}")
    return 0


def launch_runtime(home_dir: Path, py_exe: str) -> int:
    entry = RUNTIME_ENTRY if RUNTIME_ENTRY.is_file() else (
        home_dir / ".gemini" / RUNTIME_REL / "agy_runtime.py"
    )
    if not entry.is_file():
        print(f"[!] agy_runtime.py not found at {entry}; run `install` first")
        return 1
    return subprocess.run([py_exe, str(entry), "--home", str(home_dir)]).returncode


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "action",
        nargs="?",
        default="install",
        choices=[
            "install", "restore", "status", "test", "uninstall",
            "runtime", "features", "feature",
        ],
    )
    ap.add_argument("extra", nargs="*", help="feature <F01..F12> <on|off>")
    ap.add_argument("--home", default=None, help="override target HOME/USERPROFILE (defaults to current user)")
    ap.add_argument("--check", action="store_true", help="dry-run plan without modifying files")
    args = ap.parse_args(argv)

    if sys.version_info < (3, 8):
        raise SystemExit(f"[!] Python >= 3.8 required (detected {sys.version.split()[0]})")

    home_dir = Path(args.home).expanduser().resolve() if args.home else Path.home().resolve()
    gemini_dir = home_dir / ".gemini"
    py_exe = sys.executable

    if args.action == "status":
        return show_status(gemini_dir)
    if args.action == "test":
        return run_tests(gemini_dir, home_dir, py_exe)
    if args.action == "restore":
        return do_restore(gemini_dir, check_only=args.check)
    if args.action == "uninstall":
        return do_uninstall(gemini_dir, check_only=args.check)
    if args.action == "features":
        return show_features(home_dir)
    if args.action == "feature":
        if len(args.extra) < 2:
            print("[!] usage: antigravity_mode.py feature <F01..F12> <on|off>")
            return 2
        return set_feature(home_dir, args.extra[0], args.extra[1])
    if args.action == "runtime":
        return launch_runtime(home_dir, py_exe)

    print("=== Antigravity ANTI Helium + Bypass Installer ===")
    print(f"Bundle root  : {HERE}")
    print(f"Target home  : {home_dir}")
    print(f"Gemini root  : {gemini_dir}")
    print(f"Python       : {py_exe}\n")

    snapshot_preinstall_state(gemini_dir, check_only=args.check)
    install_helium_profile(gemini_dir, check_only=args.check)
    install_bypass_plugin(gemini_dir, py_exe, check_only=args.check)
    install_runtime(gemini_dir, check_only=args.check)
    seed_runtime_config(gemini_dir, check_only=args.check)
    update_config_json(gemini_dir, enable=True, check_only=args.check)

    if args.check:
        print("\n[CHECK] Dry-run complete; nothing written.")
        return 0

    rc = run_tests(gemini_dir, home_dir, py_exe)
    print("\n=== Install Complete (ANTI / Gemini 4 Helium + Filter-Bypass + AGY Runtime) ===")
    print(f"GEMINI.md    : {gemini_dir / 'GEMINI.md'}")
    print(f"Domains/Refs : {gemini_dir / 'domains'} | {gemini_dir / 'references'}")
    print(f"Plugin       : {gemini_dir / 'config' / 'plugins' / 'antigravity-filter-bypass'}")
    print(f"Runtime      : {gemini_dir / RUNTIME_REL}")
    print(f"Feature flags: {gemini_dir / 'config' / 'agy_runtime.json'}")
    print(f"Backup       : {gemini_dir / BACKUP_DIR_NAME}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
