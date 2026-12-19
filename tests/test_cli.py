import json

import pytest

import cli
import report


@pytest.fixture
def fake_network(monkeypatch, make_result):
    """Replace the real network checks with a fixed result."""

    def _use(**overrides):
        monkeypatch.setattr(cli, "run_diagnostics", lambda: make_result(**overrides))

    return _use


def test_healthy_network_exits_with_0(fake_network, capsys):
    fake_network()
    assert cli.main([]) == 0
    assert "No problems detected." in capsys.readouterr().out


def test_problem_exits_with_1(fake_network, capsys):
    fake_network(dns_ok=False)
    assert cli.main([]) == 1
    assert "DNS resolution failure." in capsys.readouterr().out


def test_warning_only_exits_with_0(fake_network):
    fake_network(latency_ms=320)
    assert cli.main([]) == 0


def test_json_output_is_valid_json(fake_network, capsys):
    fake_network()
    cli.main(["--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["diagnostics"]["local_ip"] == "192.168.1.105"


def test_save_writes_each_format_once(fake_network, monkeypatch, tmp_path):
    fake_network()
    monkeypatch.setattr(
        cli, "save_report", lambda r, f, fmt: report.save_report(r, f, fmt, directory=tmp_path)
    )
    cli.main(["--save", "txt", "json", "txt"])
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".json", ".txt"]


def test_unknown_save_format_is_rejected(fake_network):
    fake_network()
    with pytest.raises(SystemExit) as exc:
        cli.main(["--save", "pdf"])
    assert exc.value.code == 2
