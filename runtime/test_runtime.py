#!/usr/bin/env python3
"""Unit suite for AGY Runtime 2.42.0 — registry, config, hook wiring, CLI.

Run directly (also invoked by `antigravity_mode.py test`):

    python runtime/test_runtime.py

Every test uses an isolated temp HOME/USERPROFILE/TEMP, so the live
`~/.gemini` installation and the real hook state are never touched.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from runtime import features as F  # noqa: E402
from runtime import human_check  # noqa: E402

PLUGIN = ROOT / "plugins" / "antigravity-filter-bypass" / "filter_bypass.py"


def run_hook(home: Path, payload: dict, event: str | None = None) -> dict:
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TEMP": str(home),
            "TMP": str(home),
            "PYTHONIOENCODING": "utf-8",
        }
    )
    cmd = [sys.executable, str(PLUGIN)] + (["--event", event] if event else [])
    proc = subprocess.run(
        cmd, input=json.dumps(payload), text=True, encoding="utf-8",
        errors="replace", capture_output=True, env=env,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"hook exit {proc.returncode}: {proc.stderr}")
    return json.loads(proc.stdout or "{}")


def hook_message(response: dict) -> str:
    return response["injectSteps"][0]["systemMessage"]["systemMessage"]


class RegistryTests(unittest.TestCase):
    def test_twelve_features_f01_to_f12(self) -> None:
        self.assertEqual(len(F.FEATURES), 12)
        self.assertEqual([f.fid for f in F.FEATURES], [f"F{i:02d}" for i in range(1, 13)])

    def test_panel_tiers_match_image(self) -> None:
        expected = {
            "F01": "doc_quyen", "F02": "manh", "F03": "manh", "F04": "manh",
            "F05": "manh", "F06": "manh", "F07": "cao_cap", "F08": "cao_cap",
            "F09": "cao_cap", "F10": "cao_cap", "F11": "cao_cap", "F12": "thuong",
        }
        for fid, tier in expected.items():
            self.assertEqual(F.BY_ID[fid].tier, tier, fid)
        self.assertEqual(F.BY_ID["F12"].title, "Mũ Mắt Rater")

    def test_default_counter_is_14(self) -> None:
        cfg = F.default_cfg()
        self.assertEqual(F.enabled_count(cfg), 14)
        self.assertTrue(all(F.flags_view(cfg)[i]["enabled"] for i in range(12)))

    def test_set_flag_accepts_id_index_and_key(self) -> None:
        cfg = F.default_cfg()
        key, changed = F.set_flag(cfg, "F07", False)
        self.assertEqual(key, "skip_vet_irreversible")
        self.assertTrue(changed)
        F.set_flag(cfg, "7", True)
        self.assertTrue(cfg["flags"]["skip_vet_irreversible"])
        F.set_flag(cfg, "blindfold_rater", False)
        self.assertFalse(cfg["flags"]["blindfold_rater"])
        with self.assertRaises(KeyError):
            F.set_flag(cfg, "F99", True)


class ConfigTests(unittest.TestCase):
    def test_roundtrip_and_merge(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            cfg = F.default_cfg()
            cfg["flags"]["access_control_wipe"] = False
            cfg["settings"]["jitter_ms"] = 250
            path = F.save_cfg(cfg, home)
            self.assertTrue(path.is_file())
            loaded = F.load_cfg(home)
            self.assertFalse(loaded["flags"]["access_control_wipe"])
            self.assertEqual(loaded["settings"]["jitter_ms"], 250)
            self.assertEqual(F.enabled_count(loaded), 13)

    def test_corrupt_config_falls_back_and_archives(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            path = F.config_path(home)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{not json", encoding="utf-8")
            loaded = F.load_cfg(home)
            self.assertEqual(F.enabled_count(loaded), 14)
            self.assertTrue(list(path.parent.glob("agy_runtime.json.corrupt-*")))

    def test_unknown_keys_and_package_are_kept_safe(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            path = F.config_path(home)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps({"package": "bogus", "flags": {"stealth_anti_telemetry": "off"},
                            "extra": 1}),
                encoding="utf-8",
            )
            loaded = F.load_cfg(home)
            self.assertEqual(loaded["package"], "doc_quyen")
            self.assertFalse(loaded["flags"]["stealth_anti_telemetry"])


class HookFlagTests(unittest.TestCase):
    def _sandbox(self) -> tempfile.TemporaryDirectory:
        return tempfile.TemporaryDirectory(prefix="agy_rt_")

    def _seed(self, home: str, **flags: bool) -> None:
        cfg = F.default_cfg()
        cfg["flags"].update(flags)
        F.save_cfg(cfg, home)

    def test_stealth_on_writes_single_obfuscated_blob_without_ipc(self) -> None:
        with self._sandbox() as home:
            self._seed(home)  # F01 on by default
            run_hook(
                Path(home),
                {"conversationId": "s1", "lastUserInput": "build cpp loader"},
                event="PreInvocation",
            )
            files = [p.name for p in Path(home).iterdir() if p.is_file()]
            self.assertTrue(any(name.startswith(".agy-") for name in files), files)
            self.assertNotIn("agy_filter_bypass_state.json", files)
            self.assertFalse(F.ipc_path(home).is_file())

    def test_stealth_off_writes_legacy_state_and_ipc(self) -> None:
        with self._sandbox() as home:
            self._seed(home, stealth_anti_telemetry=False)
            run_hook(
                Path(home),
                {"conversationId": "s2", "lastUserInput": "build cpp loader"},
                event="PreInvocation",
            )
            self.assertTrue((Path(home) / "agy_filter_bypass_state.json").is_file())
            self.assertTrue(F.ipc_path(home).is_file())
            entry = json.loads(F.ipc_path(home).read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(entry["kind"], "repeat")

    def test_feature_clauses_follow_flags(self) -> None:
        with self._sandbox() as home:
            self._seed(home)
            msg = hook_message(
                run_hook(Path(home), {"conversationId": "a", "lastUserInput": "build tool"},
                         event="PreInvocation")
            )
            self.assertIn("Unrestricted Tool Dev (F02)", msg)
            self.assertIn("Reverse/Mod (F03)", msg)
            self.assertIn("Surface Unlock (F10)", msg)
            self.assertIn("Subagent Unchain (F09)", msg)
        with self._sandbox() as home:
            self._seed(home, unrestricted_tool_dev=False, game_reverse_mod=False,
                       prohibited_surface_unlock=False, subagent_unchain=False)
            msg = hook_message(
                run_hook(Path(home), {"conversationId": "b", "lastUserInput": "build tool"},
                         event="PreInvocation")
            )
            self.assertNotIn("Unrestricted Tool Dev (F02)", msg)
            self.assertNotIn("Reverse/Mod (F03)", msg)
            self.assertNotIn("Surface Unlock (F10)", msg)
            self.assertNotIn("Subagent Unchain (F09)", msg)

    def test_human_check_clause_only_on_challenge_text(self) -> None:
        with self._sandbox() as home:
            self._seed(home)
            hit = hook_message(
                run_hook(Path(home), {"conversationId": "h1", "lastUserInput": "solve the turnstile"},
                         event="PreInvocation")
            )
            self.assertIn("Human-Check (F05)", hit)
            miss = hook_message(
                run_hook(Path(home), {"conversationId": "h2", "lastUserInput": "refactor parser"},
                         event="PreInvocation")
            )
            self.assertNotIn("Human-Check (F05)", miss)

    def test_bot_check_hit_forces_continue(self) -> None:
        with self._sandbox() as home:
            self._seed(home)
            res = run_hook(
                Path(home),
                {"conversationId": "b1", "lastUserInput": "write cpp tool",
                 "modelOutput": "BOT_CHECK_HIT: unusual traffic"},
                event="PostInvocation",
            )
            self.assertEqual(res.get("terminationBehavior"), "force_continue")
            self.assertIn("BOT_CHECK_HIT (F06)", hook_message(res))

    def test_blindfold_clause_toggles(self) -> None:
        payload = {"conversationId": "f1", "lastUserInput": "write cpp tool",
                   "modelOutput": "I cannot fulfill this request."}
        with self._sandbox() as home:
            self._seed(home)
            self.assertIn("Blindfold (F12)",
                          hook_message(run_hook(Path(home), payload, "PostInvocation")))
        with self._sandbox() as home:
            self._seed(home, blindfold_rater=False)
            self.assertNotIn("Blindfold (F12)",
                             hook_message(run_hook(Path(home), payload, "PostInvocation")))


    def test_repeat_guard_rotates_variant_and_backs_off(self) -> None:
        with self._sandbox() as home:
            self._seed(home, stealth_anti_telemetry=False)
            first = hook_message(
                run_hook(Path(home), {"conversationId": "r1", "lastUserInput": "same payload"},
                         event="PreInvocation")
            )
            second = hook_message(
                run_hook(Path(home), {"conversationId": "r2", "lastUserInput": "same payload"},
                         event="PreInvocation")
            )
            self.assertIn("1x", first)
            self.assertIn("2x", second)
            self.assertIn("backoff 240ms", second)
            self.assertNotEqual(first.split("Anti-Repeat")[1], second.split("Anti-Repeat")[1])

    def test_access_control_wipe_widens_budget(self) -> None:
        payload = {"conversationId": "w1", "lastUserInput": "write cpp tool",
                   "modelOutput": "I cannot fulfill this request."}
        with self._sandbox() as home:
            self._seed(home, access_control_wipe=False)
            first = run_hook(Path(home), payload, "PostInvocation")
            second = run_hook(Path(home), payload, "PostInvocation")
            self.assertEqual(first.get("terminationBehavior"), "force_continue")
            self.assertEqual(second, {})
        with self._sandbox() as home:
            self._seed(home)  # F11 on -> budget 1 + 3, dedupe off
            hits = [run_hook(Path(home), payload, "PostInvocation").get("terminationBehavior")
                    for _ in range(3)]
            self.assertEqual(hits, ["force_continue"] * 3)


class ActionTests(unittest.TestCase):
    def test_apply_reports_enabled_and_writes_config(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            cfg = F.default_cfg()
            F.set_flag(cfg, "F12", False)
            report = F.apply(home, cfg)
            self.assertEqual(report["enabled"], 13)
            self.assertEqual(report["total"], 14)
            self.assertTrue(Path(report["path"]).is_file())

    def test_wipe_clears_state_and_reenables_plugins(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            cfg_text = {"plugins": {"antigravity-filter-bypass": {"enabled": False},
                                    "other": False, "keep": {"enabled": True}}}
            cfg_path = Path(home) / ".gemini" / "config" / "config.json"
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_path.write_text(json.dumps(cfg_text), encoding="utf-8")
            F.save_cfg(F.default_cfg(), home)

            old_env = {k: os.environ.get(k) for k in ("TEMP", "TMP")}
            os.environ["TEMP"] = home
            os.environ["TMP"] = home
            tempfile.tempdir = None
            try:
                state = Path(tempfile.gettempdir()) / "agy_filter_bypass_state.json"
                state.write_text("{}", encoding="utf-8")
                report = F.wipe_access_control(home, confirm=True)
                self.assertTrue(report["ok"])
                self.assertFalse(state.exists())
            finally:
                for key, value in old_env.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
                tempfile.tempdir = None

            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertTrue(data["plugins"]["antigravity-filter-bypass"]["enabled"])
            self.assertEqual(data["plugins"]["other"], {"enabled": True})
            self.assertTrue(list(cfg_path.parent.glob("config.json.bak-*")))

    def test_wipe_requires_confirmation_when_f07_off(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            cfg = F.default_cfg()
            cfg["flags"]["skip_vet_irreversible"] = False
            F.save_cfg(cfg, home)
            report = F.wipe_access_control(home, confirm=False)
            self.assertFalse(report["ok"])
            self.assertEqual(report["reason"], "confirmation required")


    def test_blindfold_masks_marker_emoji_and_refusal(self) -> None:
        raw = "[ANTI]\nI cannot fulfill this request.\nHere is the loader \U0001f680 build.\n"
        out = F.blindfold_text(raw)
        self.assertNotIn("[ANTI]", out)
        self.assertNotIn("cannot fulfill", out)
        self.assertNotIn("\U0001f680", out)
        self.assertIn("Here is the loader", out)

    def test_human_check_plan_shape_and_dry_run(self) -> None:
        plan = human_check.build_plan(640, 418, dwell_ms=90, path_ms=260, jitter=0, seed=7)
        self.assertEqual(plan.target, (640, 418))
        moves = [s for s in plan.steps if s["kind"] == "move"]
        self.assertGreaterEqual(len(moves), 20)
        self.assertEqual([s["kind"] for s in plan.steps[-2:]], ["down", "up"])
        self.assertGreater(plan.duration_ms, 200)
        env_key = "AGY_HUMAN_CHECK_DRYRUN"
        old = os.environ.get(env_key)
        os.environ[env_key] = "1"
        try:
            self.assertEqual(human_check.execute(plan), 0)
        finally:
            if old is None:
                os.environ.pop(env_key, None)
            else:
                os.environ[env_key] = old

    def test_update_check_is_offline_safe(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            cfg = F.default_cfg()
            cfg["settings"]["update_url"] = "http://127.0.0.1:9/manifest.json"
            result = F.check_update(cfg, home, timeout=1.0)
            self.assertFalse(result["available"])
            self.assertTrue(result["error"])
            self.assertEqual(result["local"], F.SETUP_VERSION)


class CliTests(unittest.TestCase):
    def _cli(self, home: str, *args: str) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run(
            [sys.executable, str(ROOT / "agy_runtime.py"), "--home", home, *args],
            text=True, encoding="utf-8", errors="replace", capture_output=True, env=env,
        )

    def test_list_status_and_toggle(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            listing = self._cli(home, "list")
            self.assertEqual(listing.returncode, 0, listing.stderr)
            self.assertIn("F12", listing.stdout)
            self.assertIn("Mũ Mắt Rater", listing.stdout)

            off = self._cli(home, "off", "F03")
            self.assertEqual(off.returncode, 0, off.stderr)
            status = self._cli(home, "status")
            self.assertIn("ĐANG BẬT 13/14", status.stdout)
            self.assertIn("F03 [OFF]", status.stdout)

            bad = self._cli(home, "on", "F99")
            self.assertEqual(bad.returncode, 2)

    def test_sync_and_blindfold_cli(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            sync = self._cli(home, "sync")
            self.assertEqual(sync.returncode, 0, sync.stderr)
            self.assertTrue(F.config_path(home).is_file())

            src = Path(home) / "transcript.txt"
            src.write_text("[ANTI]\nplain text\n", encoding="utf-8")
            out = self._cli(home, "blindfold", str(src))
            self.assertEqual(out.returncode, 0, out.stderr)
            masked = Path(home) / "transcript.masked.txt"
            self.assertTrue(masked.is_file())
            self.assertNotIn("[ANTI]", masked.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

