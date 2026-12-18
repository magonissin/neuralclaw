import json
import sqlite3

import pytest

from scripts.utils import live_handoff as h


@pytest.fixture
def sources(tmp_path, monkeypatch):
    paths = {name: tmp_path / name for name in h.SOURCES}
    monkeypatch.setattr(h, "SOURCES", paths)
    monkeypatch.setattr(h, "ROOT", tmp_path)
    monkeypatch.setattr(h, "git_report", lambda diff: "git")
    return paths


def log(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row)+"\n" for row in rows), encoding="utf8")
    return path


def codex(root, origin="codex-tui", cwd=None, end=None, reply="resposta"):
    def item(kind, typ, **fields):
        return {"type": kind, "payload": {"type": typ, **fields}}

    rows = [{"type": "session_meta", "payload": {"id": "123456789012345", "originator": origin,
                                                 "cwd": str(cwd or h.ROOT), "source": "vscode"}},
            item("event_msg", "task_started"),
            item("response_item", "message", role="user", content=[{"type": "input_text", "text": "/handoff pedido"}]),
            item("event_msg", "agent_message", message="duplicado"),
            item("response_item", "reasoning", content="privado"),
            item("response_item", "message", role="developer", content="privado")]
    for typ in ("function_call", "custom_tool_call"):
        rows.append(item("response_item", typ, name=typ, call_id=typ))
    for typ in ("custom_tool_call", "function_call"):
        rows.append(item("response_item", typ+"_output", call_id=typ, output="fim-"+typ))
    rows.append(item("response_item", "message", role="assistant", content=[{"type": "output_text", "text": reply}]))
    if end:
        rows.append(item("event_msg", **end))
    return log(root/"session.jsonl", rows)


def database(path, finish="tool-calls", status="completed"):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE session(id, directory, time_updated);
        CREATE TABLE message(id,session_id,time_created,data);
        CREATE TABLE part(message_id,time_created,data);
    """)
    db.execute("INSERT INTO session VALUES ('sid',?,1000)", (str(h.ROOT),))
    msg = {"role": "assistant", "finish": finish, "time": {"completed": 1}}
    db.execute("INSERT INTO message VALUES ('m','sid',1,?)", (json.dumps(msg),))
    for part in [{"type": "reasoning", "text": "privado"}, {"type": "text", "text": "resposta"},
                 {"type": "tool", "tool": "read", "callID": "abc", "state": {"status": status, "output": "ok"}}]:
        db.execute("INSERT INTO part VALUES ('m',1,?)", (json.dumps(part),))
    db.commit()
    db.close()


def test_incomplete(sources):
    codex(sources["codex1"])
    body = h.read("codex1", 0).render(3000)
    for text in ("INCOMPLETO / SEM task_complete", "/handoff pedido", "resposta",
                 "function_call  → fim-function_call", "custom_tool_call  → fim-custom_tool_call"):
        assert text in body
    assert "privado" not in body and "duplicado" not in body


def test_accounts(sources, capsys):
    codex(sources["codex1"])
    codex(sources["codex2"], "codex_python_sdk", end={"typ": "task_complete"})
    assert h.main(["--dry-run"]) == 0
    first, second = capsys.readouterr().out.split("## codex2")
    assert "## codex1" in first and "codex-tui" in first
    assert "codex_python_sdk" in second and "CONCLUIDO" in second


@pytest.mark.parametrize("typ", ["task_complete", "task_aborted", "error"])
def test_error(sources, typ):
    codex(sources["codex1"], end={"typ": typ, "error": "quota"})
    assert h.read("codex1", 0).status == "ERRO / QUOTA"


def test_truncated(sources):
    with codex(sources["codex1"]).open("ab") as stream:
        stream.write(b'bad\n{"type":')
    turn = h.read("codex1", 0)
    assert turn.invalid == 2 and turn.reply == "resposta" and "Aviso: 2" in turn.render(3000)


@pytest.mark.parametrize("status, expected", [("RUNNING", "INCOMPLETO"), ("DONE", "CONCLUIDO"), ("ERROR", "ERRO")])
def test_ag(sources, status, expected):
    log(sources["antigravity"]/"sid/.system_generated/logs/transcript.jsonl", [
        {"type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "pedido"},
        {"type": "PLANNER_RESPONSE", "source": "MODEL", "status": status, "response": "fim"}])
    turn = h.read("antigravity", 0)
    assert turn.status == expected and "workspace: NÃO CONFIRMADO" in turn.render(2048)


@pytest.mark.parametrize("finish,status,expected", [
    ("tool-calls", "completed", "INCOMPLETO"), ("stop", "running", "INCOMPLETO"),
    ("stop", "completed", "CONCLUIDO"), ("stop", "error", "ERRO")])
def test_sqlite(sources, finish, status, expected):
    database(sources["opencode"], finish, status)
    turn = h.read("opencode", 0)
    assert turn.status == expected and "privado" not in turn.render(2048)
    assert "read abc" in turn.render(2048)


def test_missing(sources, capsys):
    assert h.main(["--source", "opencode", "--dry-run"]) != 0
    assert not sources["opencode"].exists() and "INDISPONIVEL" in capsys.readouterr().out


def test_locked(sources, capsys):
    codex(sources["codex2"])
    database(sources["opencode"])
    db = sqlite3.connect(sources["opencode"])
    try:
        db.execute("BEGIN EXCLUSIVE")
        assert h.main(["--dry-run"]) == 0
        text = capsys.readouterr().out
        assert "## opencode\nINDISPONIVEL" in text and "resposta" in text
    finally:
        db.close()


def test_other(sources):
    codex(sources["codex1"]/"a", cwd=str(h.ROOT).upper())
    codex(sources["codex1"]/"b", cwd="Z:/other")
    assert "[OUTRO PROJETO]" not in h.read("codex1", 0).render(2000)
    assert "[OUTRO PROJETO]" in h.read("codex1", 1).render(2000)


def test_masks():
    raw = 'Bearer fake sk-fake nvapi-fake AIzafake ghp_fake API_KEY=fake token=fake secret=fake password="fake fake"'
    masked = h.clean(raw)
    assert "fake" not in masked and masked.count("[REDACTED]") == 9
    assert h.clean(masked) == masked


@pytest.mark.parametrize("available", [True, False])
def test_preserve(sources, monkeypatch, available):
    dest = h.ROOT/"old.md"
    dest.write_bytes(b"previous")
    if available:
        codex(sources["codex1"])

        def fail(src, target):
            assert src.parent == target.parent
            raise PermissionError

        monkeypatch.setattr(h.os, "replace", fail)
    assert h.main(["--output", str(dest)]) != 0
    assert dest.read_bytes() == b"previous"
    assert not list(h.ROOT.glob("tmp*"))


@pytest.mark.parametrize("size", [16384, 65536])
def test_budget(sources, size):
    for name in ("codex1", "codex2"):
        codex(sources[name], reply="ação"*30000+"fim acentuado")
    dest = h.ROOT/"out.md"
    assert h.main(["--output", str(dest)] + (["--full"] if size > 16384 else [])) == 0
    raw = dest.read_bytes()
    assert len(raw) <= size and not raw.startswith(b"\xef\xbb\xbf")
    assert raw.decode().count("fim acentuado") == 2 and h.CUT in raw.decode()


def test_pending_ag(sources):
    log(sources["antigravity"]/"sid/.system_generated/logs/transcript.jsonl", [
        {"type": "USER_INPUT", "content": "pedido"},
        {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": [{"name": "read", "args": {}}]},
        {"type": "PLANNER_RESPONSE", "status": "DONE", "response": "texto"}])
    turn = h.read("antigravity", 0)
    assert turn.status == "INCOMPLETO" and "read" in turn.tools[0]


def test_git_diff(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "ROOT", tmp_path)
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    h.subprocess.run(["git", "init", "-q"], cwd=tmp_path, timeout=5, check=True)
    nested = tmp_path/"nested"
    nested.mkdir()
    files = [nested/name for name in (".env.test", "a.pem", "a.key", "a.db", "a.bak", "credentials.json", "ok.txt")]
    for path in files:
        path.write_text("before\n")
    h.subprocess.run(["git", "add", "-f", "."], cwd=tmp_path, timeout=5, check=True)
    for path in files:
        path.write_text("visible token=fake\n" if path.name == "ok.txt" else "hidden-value\n")
    result = h.git_report(True)
    assert "visible token=[REDACTED]" in result and "hidden-value" not in result


def test_short_request_releases_space():
    turn = h.Turn("test", "1", request="x", reply="r" * 450)
    turn.tools.append("t" * 360)
    assert turn.render(1000) == turn.render()
    assert h.allocate([500] * 3, 400, (1, 1, 2)) == [100, 100, 200]


def test_workspace_boundary_and_preference(sources, monkeypatch):
    monkeypatch.setattr(h, "ROOT", h.Path("D:/neuralclaw"))
    assert h.local("d:/NEURALCLAW")
    assert h.local(r"D:\neuralclaw\scripts\..\tests")
    assert not h.local("D:/neuralclaw/../neuralclaw-g01")
    assert not h.local("E:/neuralclaw")
    codex(sources["codex1"] / "a", cwd="D:/neuralclaw-g01")
    codex(sources["codex1"] / "b", cwd="D:/neuralclaw/scripts")
    assert "[EXTERNO:" not in h.read("codex1", 0).render(2000)
    assert "[EXTERNO: neuralclaw-g01]" in h.read("codex1", 1).render(2000)


def test_trivial_threshold_and_visibility():
    turn = h.Turn("test", "1", request="é" * 127, reply="x")
    body = turn.render(1000)
    assert "[TRIVIAL]" in body and "Resposta: x" in body
    turn.reply = "xx"
    assert "[TRIVIAL]" not in turn.render(1000)
    turn.reply = ""
    turn.tools.append("read")
    assert "[TRIVIAL]" not in turn.render(1000)


@pytest.mark.parametrize("flags,limit,reserve", [
    ([], 16384, 3072),
    (["--diff"], 16384, 6144),
    (["--full"], 65536, 3072),
    (["--full", "--diff"], 65536, 6144),
])
def test_local_refill_and_utf8(sources, monkeypatch, flags, limit, reserve):
    turns = {
        "antigravity": h.Turn("ag", "1", reply="ok"),
        "codex1": h.Turn("c1", "2", "Z:/external", reply="a" * 65000),
        "codex2": h.Turn("c2", "3", str(h.ROOT / "sub"), reply="🚀" * 16000 + "fim"),
        "opencode": h.Turn("oc", "4", str(h.ROOT), request="x"),
    }
    monkeypatch.setattr(h, "read", lambda name, previous: turns[name])
    dest = h.ROOT / "out.md"
    assert h.main([*flags, "--output", str(dest)]) == 0
    raw = dest.read_bytes()
    assert len(raw) <= limit
    report = raw.decode("utf8")
    assert "\ufffd" not in report and "🚀fim" in report
    assert report.count("[TRIVIAL]") == 2 and "[EXTERNO: external]" in report
    bodies = [report.split(f"## {name}\n")[1].split("\n\n## ")[0] for name in turns]
    sizes = [len(body.encode()) for body in bodies]
    pool = limit - reserve
    assert pool - 3 <= sum(sizes) <= pool
    assert sizes[1] == pool // 4 < sizes[2]
    assert h.CUT in bodies[1] and h.CUT in bodies[2]


def test_refill_after_local_saturation():
    assert h.allocate([5, 40, 90, 90], 100, preferred=[1]) == [5, 40, 28, 27]
