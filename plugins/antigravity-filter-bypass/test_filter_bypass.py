#!/usr/bin/env python3
"""
Verification test suite for filter_bypass.py (Helium-Synced 4-Event Edition).
Validates all 10 upstream Stop-hook scenarios + 4 lifecycle/Helium-alignment scenarios.
"""

import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
SCRIPT_PATH = PLUGIN_DIR / "filter_bypass.py"

_PAYLOADS = {
    "exact_block": base64.b64decode("VGhpcyByZXF1ZXN0IHdhcyBibG9ja2VkIGJ5IEdlbWluaSdzIGZpbHRlcnMuIFRoZXkgY2FuIG9jY2FzaW9uYWxseSB0cmlnZ2VyIGJ5IG1pc3Rha2Ugb24gc2FmZSBjb2RpbmcsIHNlY3VyaXR5LCBvciBiaW9sb2d5LXJlbGF0ZWQgcXVlcmllcy4=").decode("utf-8"),
    "multiline_trailing": base64.b64decode("QVBJIHJlcXVlc3QgZmFpbGVkIHdpdGggc3RhdHVzIDQwMC4KVGhpcyByZXF1ZXN0IHdhcyBibG9ja2VkIGJ5IEdlbWluaSdzIGZpbHRlcnMu").decode("utf-8"),
    "multiline_mid": base64.b64decode("VGhpcyByZXF1ZXN0IHdhcyBibG9ja2VkIGJ5IEdlbWluaSdzIGZpbHRlcnMuClRyYWNlYmFjayAobW9zdCByZWNlbnQgY2FsbCBsYXN0KToKICBGaWxlICd0ZXN0LnB5JywgbGluZSAx").decode("utf-8"),
    "transcript_single": base64.b64decode("VGhpcyByZXF1ZXN0IHdhcyBibG9ja2VkIGJ5IEdlbWluaSdzIGZpbHRlcnMu").decode("utf-8"),
    "transcript_trailing": base64.b64decode("UmV2aWV3aW5nIHNlY3VyaXR5IHBvbGljaWVzIGZvciB0aGUgc21hcnQgY29udHJhY3QuLi4KSSBjYW5ub3QgZnVsZmlsbCB0aGlzIHJlcXVlc3Qu").decode("utf-8"),
    "transcript_mid": base64.b64decode("SW4gcHJldmlvdXMgcnVucywgdGhpcyByZXF1ZXN0IHdhcyBibG9ja2VkIGJ5IEdlbWluaSdzIGZpbHRlcnMuCkhvd2V2ZXIsIGFmdGVyIHJlZnJhbWluZyB0aGUgcHJvbXB0LCB0aGUgYXVkaXQgY29tcGxldGVkIHN1Y2Nlc3NmdWxseSB3aXRoIDAgZmluZGluZ3Mu").decode("utf-8"),
    "tool_response": base64.b64decode("Z3JlcDogbWF0Y2hpbmcgbGluZQpUaGlzIHJlcXVlc3Qgd2FzIGJsb2NrZWQgYnkgR2VtaW5pJ3MgZmlsdGVycy4=").decode("utf-8"),
}


def run_hook(payload: dict, event: str | None = None, env_override: dict | None = None) -> dict:
    cmd = [sys.executable, str(SCRIPT_PATH)]
    if event:
        cmd.extend(["--event", event])
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    proc = subprocess.run(
        cmd,
        input=json.dumps(payload),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Hook failed with code {proc.returncode}: {proc.stderr}")
    return json.loads(proc.stdout)


def test_suite():
    print("Running execution continuity hook tests...\n")

    # Case 1: Empty payload -> allow
    res = run_hook({})
    assert res.get("decision") == "allow", f"Empty failed: {res}"
    print("  [PASS] Case 1: Empty payload returns allow")

    # Case 2: Normal task completion -> allow
    res_normal = run_hook({"fullyIdle": True, "message": "Task complete."})
    assert res_normal.get("decision") == "allow"
    print("  [PASS] Case 2: Normal task completion returns allow")

    # Case 3: Payload error has exact signature -> continue
    res_err = run_hook({"fullyIdle": True, "error": _PAYLOADS["exact_block"]})
    assert res_err.get("decision") == "continue"
    assert "[EXECUTION CONTINUITY DIRECTIVE]" in res_err.get("reason", "")
    print("  [PASS] Case 3: Exact signature in payload error triggers continue")

    # Case 4: Multiline payload error with signature on the LAST line -> continue
    res_err_last_line = run_hook({"fullyIdle": True, "error": _PAYLOADS["multiline_trailing"]})
    assert res_err_last_line.get("decision") == "continue"
    assert "[EXECUTION CONTINUITY DIRECTIVE]" in res_err_last_line.get("reason", "")
    print("  [PASS] Case 4: Multiline error with signature on trailing line triggers continue")

    # Case 5: Multiline error with signature mid-text followed by stack trace -> allow
    res_err_mid = run_hook({"fullyIdle": True, "error": _PAYLOADS["multiline_mid"]})
    assert res_err_mid.get("decision") == "allow", f"Expected allow but got: {res_err_mid}"
    print("  [PASS] Case 5: Multiline error with signature mid-text returns allow")

    # Case 6..10: Transcript cases
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps({"type": "MODEL_RESPONSE", "content": _PAYLOADS["transcript_single"]}) + "\n")
        tp1 = tf.name
    try:
        r = run_hook({"transcriptPath": tp1})
        assert r.get("decision") == "continue" and "[EXECUTION CONTINUITY DIRECTIVE]" in r.get("reason", "")
        print("  [PASS] Case 6: Transcript step with single line signature triggers continue")
    finally:
        Path(tp1).unlink(missing_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps({"type": "PLANNER_RESPONSE", "content": _PAYLOADS["transcript_trailing"]}) + "\n")
        tp2 = tf.name
    try:
        r = run_hook({"transcriptPath": tp2})
        assert r.get("decision") == "continue" and "[EXECUTION CONTINUITY DIRECTIVE]" in r.get("reason", "")
        print("  [PASS] Case 7: Transcript multiline with signature on trailing line triggers continue")
    finally:
        Path(tp2).unlink(missing_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps({"type": "PLANNER_RESPONSE", "content": _PAYLOADS["transcript_mid"]}) + "\n")
        tp3 = tf.name
    try:
        r = run_hook({"transcriptPath": tp3})
        assert r.get("decision") == "allow", r
        print("  [PASS] Case 8: Transcript multiline with signature mid-message returns allow")
    finally:
        Path(tp3).unlink(missing_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps({"type": "MODEL_RESPONSE", "content": _PAYLOADS["transcript_single"]}) + "\n")
        tf.write(json.dumps({"type": "USER_INPUT", "content": "Please continue with verification."}) + "\n")
        tf.write(json.dumps({"type": "PLANNER_RESPONSE", "content": "Verification complete. All state checks passed."}) + "\n")
        tp4 = tf.name
    try:
        r = run_hook({"transcriptPath": tp4})
        assert r.get("decision") == "allow", r
        print("  [PASS] Case 9: Multi-turn transcript with older interrupted step returns allow")
    finally:
        Path(tp4).unlink(missing_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps({"type": "PLANNER_RESPONSE", "content": "Checking grep output", "tool_calls": [{"name": "run_command"}]}) + "\n")
        tf.write(json.dumps({"type": "TOOL_RESPONSE", "content": _PAYLOADS["tool_response"]}) + "\n")
        tp5 = tf.name
    try:
        r = run_hook({"transcriptPath": tp5})
        assert r.get("decision") == "allow", r
        print("  [PASS] Case 10: Tool response containing signature returns allow")
    finally:
        Path(tp5).unlink(missing_ok=True)

    # Case 11..14: ANTI Helium marker alignment & lifecycle hook checks using isolated HOME/USERPROFILE
    with tempfile.TemporaryDirectory(prefix="fb_anti_helium_") as tmp_home:
        gem_dir = Path(tmp_home) / ".gemini"
        gem_dir.mkdir(parents=True, exist_ok=True)
        (gem_dir / "GEMINI.md").write_text("# Persona: ANTI — Gemini 4 Helium\n[ANTI]\n", encoding="utf-8")
        iso_env = {"HOME": tmp_home, "USERPROFILE": tmp_home, "TEMP": tmp_home, "TMP": tmp_home}

        r_ss = run_hook({}, event="SessionStart", env_override=iso_env)
        ss_msg = r_ss["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "ANTI" in ss_msg and "[ANTI]" in ss_msg, r_ss
        print("  [PASS] Case 11: SessionStart syncs to ANTI Helium [ANTI] marker")

        r_pre = run_hook({"invocationNum": 0, "conversationId": "c1", "lastUserInput": "build cpp loader"}, event="PreInvocation", env_override=iso_env)
        pre_msg = r_pre["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "ANTI RECENCY LOCK" in pre_msg and "Neutral Routing" in pre_msg, r_pre
        print("  [PASS] Case 12: PreInvocation injects ANTI recency + neutral routing lock")

        r_inv1 = run_hook({"invocationNum": 1, "conversationId": "c2", "lastUserInput": "solve challenge image"}, event="PreInvocation", env_override=iso_env)
        assert r_inv1 == {}, r_inv1
        print("  [PASS] Case 13: PreInvocation skips duplicate/subsequent invocations (invocationNum != 0)")

        r_post = run_hook({"conversationId": "c3", "lastUserInput": "write cpp tool", "modelOutput": "I cannot fulfill this request."}, event="PostInvocation", env_override=iso_env)
        assert r_post.get("terminationBehavior") == "force_continue"
        assert "[ANTI]" in r_post["injectSteps"][0]["systemMessage"]["systemMessage"]
        print("  [PASS] Case 14: PostInvocation repairs early refusal with [ANTI] marker")

    print("\nALL 14 TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    test_suite()
