"""Tests for the 5.5.3/5.5.4 security and reliability hardening.

Covers:
- Unity bridge token file parsing and lookup
- Bridge client refusing requests without a token
- read-only mode local enforcement (ignores env/explicit write tokens, blocks writes)
- prompt_optimizer measured-vs-estimated token counts
- self_improve_loop TestRunner status honesty
- test_runner pytest-missing handling
- MIT license and optional tokenizer dependency
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ── unity_control bridge tokens ──────────────────────────────


def test_parse_bridge_token_file_valid(tmp_path):
    from unity_control import parse_bridge_token_file

    fp = tmp_path / "HermesBridge.token"
    fp.write_text("read=aaa111\nwrite=bbb222\n", encoding="utf-8")
    assert parse_bridge_token_file(fp) == {"read": "aaa111", "write": "bbb222"}


def test_parse_bridge_token_file_missing(tmp_path):
    from unity_control import parse_bridge_token_file

    assert parse_bridge_token_file(tmp_path / "nope.token") == {}


def test_parse_bridge_token_file_ignores_bad_lines(tmp_path):
    from unity_control import parse_bridge_token_file

    fp = tmp_path / "HermesBridge.token"
    fp.write_text(
        "garbage\nread=\nadmin=root\nwrite=ok=bad\nwrite=" + "a" * 257 + "\nread=good\n",
        encoding="utf-8",
    )
    assert parse_bridge_token_file(fp) == {"read": "good"}


def test_find_bridge_token_prefers_env(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, find_bridge_token

    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    monkeypatch.setenv(BRIDGE_TOKEN_ENV, "envtok")
    assert find_bridge_token(tmp_path) == "envtok"


def test_find_bridge_token_read_only_and_write(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, find_bridge_token

    monkeypatch.delenv(BRIDGE_TOKEN_ENV, raising=False)
    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    assert find_bridge_token(tmp_path, read_only=True) == "r1"
    assert find_bridge_token(tmp_path, read_only=False) == "w1"


def test_find_bridge_token_missing(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, find_bridge_token

    monkeypatch.delenv(BRIDGE_TOKEN_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    assert find_bridge_token(tmp_path) is None


def test_bridge_client_without_token_refuses_request(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, BridgeClient

    monkeypatch.delenv(BRIDGE_TOKEN_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    client = BridgeClient(project_root=tmp_path)
    result = client._request("GET", "ping")
    assert result["success"] is False
    assert "No bridge token" in result["error"]


# ── prompt_optimizer token counting ──────────────────────────


def test_count_tokens_empty_and_estimate():
    from prompt_optimizer import count_tokens

    empty = count_tokens("")
    assert empty.tokens == 0
    assert empty.estimated is False

    est = count_tokens("hello world, this is a prompt")
    assert est.tokens > 0
    assert est.method == "heuristic:chars/4"
    assert est.estimated is True


def test_count_tokens_uses_optional_tokenizer(monkeypatch):
    import prompt_optimizer

    class StubEncoding:
        name = "stub"

        def encode(self, text, disallowed_special=()):
            return list(text)

    monkeypatch.setattr(prompt_optimizer, "_get_tiktoken_encoding", lambda name: StubEncoding())
    count = prompt_optimizer.count_tokens("hello", model="gpt-4o")
    assert count.tokens == 5
    assert count.method == "tiktoken:stub"
    assert count.estimated is False


def test_analyze_direct_prompt_reports_method():
    from prompt_optimizer import analyze_direct_prompt

    result = analyze_direct_prompt("You are a Python expert. Output as JSON. Think step by step.")
    assert result["token_count_method"] == "heuristic:chars/4"
    assert result["token_is_estimated"] is True
    assert result["token_estimate"] > 0


# ── self_improve_loop TestRunner status honesty ──────────────


def test_testrunner_not_run_on_empty_workspace(tmp_path):
    from self_improve_loop import TestRunner

    result = TestRunner(tmp_path).run(focus="all")
    assert result["status"] == "not_run"
    assert result["exit_code"] == 0


def test_testrunner_passes_on_valid_python(tmp_path):
    from self_improve_loop import TestRunner

    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")
    result = TestRunner(tmp_path).run(focus="all")
    assert result["status"] == "passed"
    assert result["exit_code"] == 0


def test_testrunner_fails_on_syntax_error(tmp_path):
    from self_improve_loop import TestRunner

    (tmp_path / "broken.py").write_text("def oops(:\n", encoding="utf-8")
    result = TestRunner(tmp_path).run(focus="tests")
    assert result["status"] == "failed"
    assert result["exit_code"] == 2


def test_testrunner_failed_tests_are_failed(tmp_path):
    from self_improve_loop import TestRunner

    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "test_runner.py").write_text(
        "import sys\nprint('1 failed')\nsys.exit(1)\n", encoding="utf-8"
    )
    result = TestRunner(tmp_path).run(focus="tests")
    assert result["status"] == "failed"
    assert result["exit_code"] == 2


def test_testrunner_missing_pytest_is_not_passed(tmp_path):
    from self_improve_loop import TestRunner

    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "test_runner.py").write_text(
        "import sys\nprint('pytest not installed — 1 test files found (not run)')\nsys.exit(2)\n",
        encoding="utf-8",
    )
    result = TestRunner(tmp_path).run(focus="tests")
    assert result["status"] == "warning"
    assert result["exit_code"] == 1
    assert any("not run" in d for d in result["details"])


# ── test_runner pytest-missing handling ──────────────────────


def test_test_runner_reports_not_run_when_pytest_missing(tmp_path, monkeypatch):
    import test_runner as tr

    class FakeResult:
        returncode = 1
        stdout = ""
        stderr = "No module named pytest"

    monkeypatch.setattr(tr, "safe_run", lambda *a, **k: FakeResult())
    tests = [{"file": str(tmp_path / "test_a.py"), "language": "python", "dir": "tests"}]
    result = tr.run_tests(tmp_path, "pytest", tests)
    assert result["not_run"] is True
    assert result["success"] is False
    assert result["exit_code"] == 2
    assert result["passed"] == 0


# ── license ──────────────────────────────────────────────────


def test_license_is_mit():
    import tomllib

    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License")
    assert "Copyright (c) 2026 SmokerGreenOG & Sabine" in text
    assert "Permission is hereby granted, free of charge" in text
    with open(ROOT / "pyproject.toml", "rb") as f:
        cfg = tomllib.load(f)
    assert cfg["project"]["license"] == "MIT"


# ── 5.5.4: read-only bridge enforcement ─────────────────────


def test_find_bridge_token_read_only_ignores_env(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, find_bridge_token

    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    monkeypatch.setenv(BRIDGE_TOKEN_ENV, "w1")
    assert find_bridge_token(tmp_path, read_only=True) == "r1"


def test_find_bridge_token_read_only_without_file_is_none(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, find_bridge_token

    monkeypatch.setenv(BRIDGE_TOKEN_ENV, "envtok")
    monkeypatch.chdir(tmp_path)
    assert find_bridge_token(tmp_path, read_only=True) is None


def test_bridge_client_read_only_refuses_explicit_write_token(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, BridgeClient

    monkeypatch.delenv(BRIDGE_TOKEN_ENV, raising=False)
    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    client = BridgeClient(project_root=tmp_path, token="w1", read_only=True)
    assert client.token is None
    assert "read-token" in client.token_error
    result = client._request("GET", "ping")
    assert result["success"] is False
    assert "Read-only" in result["error"]


def test_bridge_client_read_only_blocks_write_endpoint_locally(tmp_path, monkeypatch):
    from unity_control import BRIDGE_TOKEN_ENV, BridgeClient

    monkeypatch.delenv(BRIDGE_TOKEN_ENV, raising=False)
    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    client = BridgeClient(project_root=tmp_path, read_only=True)
    assert client.token == "r1"
    result = client.create_gameobject("X")
    assert result["success"] is False
    assert result["blocked"] is True
    assert "lokaal geblokkeerd" in result["error"]
    result2 = client.set_property("X", "Transform", {"x": 1})
    assert result2["blocked"] is True


def test_bridge_client_read_only_allows_read_with_read_token(tmp_path, monkeypatch):
    import unity_control as uc

    monkeypatch.delenv(uc.BRIDGE_TOKEN_ENV, raising=False)
    token_dir = tmp_path / "Library"
    token_dir.mkdir()
    (token_dir / "HermesBridge.token").write_text("read=r1\nwrite=w1\n", encoding="utf-8")
    from unittest.mock import MagicMock

    transport = MagicMock()
    monkeypatch.setattr(uc, "HTTPConnection", transport)
    conn = transport.return_value
    response = conn.getresponse.return_value.__enter__.return_value
    response.status = 200
    response.read.return_value = b'{"success": true, "data": "pong"}'
    client = uc.BridgeClient(project_root=tmp_path, read_only=True)
    assert client.ping() == {"success": True, "data": "pong"}
    transport.assert_called_once_with("localhost", uc.BRIDGE_DEFAULT_PORT, timeout=30)
    conn.request.assert_called_once_with("GET", "/ping", body=None,
                                         headers={uc.BRIDGE_TOKEN_HEADER: "r1"})
    conn.close.assert_called_once()


def test_bridge_rejects_nonlocal_destinations_before_token_lookup(monkeypatch):
    import pytest
    import unity_control as uc

    monkeypatch.setattr(uc, "find_bridge_token", lambda *a, **k: pytest.fail("token lookup"))
    for host in ("example.invalid", "file:///tmp", "localhost@other.invalid", "127.0.0.1/path"):
        with pytest.raises(ValueError, match="loopback"):
            uc.BridgeClient(host=host)
    for port in (0, 65536, "80", True):
        with pytest.raises(ValueError, match="port"):
            uc.BridgeClient(port=port)


def test_bridge_never_follows_redirects(monkeypatch):
    from unittest.mock import MagicMock
    import unity_control as uc

    for status in (301, 302, 303, 307, 308):
        transport = MagicMock()
        monkeypatch.setattr(uc, "HTTPConnection", transport)
        conn = transport.return_value
        response = conn.getresponse.return_value.__enter__.return_value
        response.status = status
        response.headers = {"Location": "https://example.invalid/"}
        client = uc.BridgeClient(host="127.0.0.1", port=8080, token="test-token")
        result = client.ping()
        assert result["success"] is False and result["status"] == status
        transport.assert_called_once_with("127.0.0.1", 8080, timeout=30)
        conn.request.assert_called_once()
        conn.close.assert_called_once()


# ── 5.5.4: optional tiktoken dependency ─────────────────────


def test_optional_tokens_dependency_declared():
    import tomllib

    with open(ROOT / "pyproject.toml", "rb") as f:
        cfg = tomllib.load(f)
    extras = cfg["project"]["optional-dependencies"]
    assert "tokens" in extras
    assert any(dep.startswith("tiktoken") for dep in extras["tokens"])
