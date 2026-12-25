import json
import subprocess
import sys

from canary_config_diff import compare, parse_config


def test_kv_parse_ignores_comments_and_export():
    text = "# comment\nexport PORT=8080\nDEBUG=\"true\"\n\nINVALID LINE\n"
    cfg = parse_config(text)
    assert cfg == {"PORT": "8080", "DEBUG": "true"}


def test_json_parse_flattens_nested():
    cfg = parse_config('{"server":{"host":"x","port":80},"debug":true}')
    assert cfg["server.host"] == "x" and cfg["server.port"] == "80" and cfg["debug"] == "true"


def test_noise_key_suppressed():
    a = {"generated_at": "1", "PORT": "80"}
    b = {"generated_at": "2", "PORT": "8080"}
    d = compare(a, b)
    assert d.noise_suppressed == 1
    assert [c for c in d.changes if c.behaviour_impact] == [
        c for c in d.changes if c.key == "PORT"]


def test_equivalent_values_not_impactful():
    a = {"DEBUG": "true", "URL": "https://x/"}
    b = {"DEBUG": "1", "URL": "https://x"}
    d = compare(a, b)
    assert len(d.changes) == 2
    assert all(not c.behaviour_impact for c in d.changes)


def test_added_and_removed_are_impactful():
    d = compare({"A": "1"}, {"B": "2"})
    kinds = {c.kind for c in d.changes}
    assert kinds == {"removed", "added"}
    assert all(c.behaviour_impact for c in d.changes)


def test_identical_configs_have_note():
    d = compare({"A": "1"}, {"A": "1"})
    assert d.changes == []
    assert any("no behaviour-impacting" in n for n in d.notes)


def test_cli_formats_and_gate(tmp_path):
    a = tmp_path / "a.env"
    b = tmp_path / "b.env"
    a.write_text("PORT=80\ngenerated_at=1\n", encoding="utf-8")
    b.write_text("PORT=8080\ngenerated_at=2\n", encoding="utf-8")
    base = [sys.executable, "-m", "canary_config_diff", str(a), str(b)]
    txt = subprocess.run(base + ["--format", "text"], capture_output=True, text=True, encoding="utf-8")
    js = subprocess.run(base + ["--format", "json"], capture_output=True, text=True, encoding="utf-8")
    gate = subprocess.run(base + ["--fail-on-impact"], capture_output=True, text=True, encoding="utf-8")
    assert txt.returncode == 0 and "IMPACT" in txt.stdout
    data = json.loads(js.stdout)
    assert data["impactful_count"] == 1
    assert gate.returncode == 1


def test_missing_input_exits_two_without_traceback(tmp_path, capsys):
    from canary_config_diff.__main__ import main
    rc = main([str(tmp_path / "a.env"), str(tmp_path / "b.env")])
    assert rc == 2
    assert "error:" in capsys.readouterr().err
