import json

import pytest

from analyzer import analyze
from report import format_json, format_text, save_report


def test_text_report_matches_expected_format(make_result):
    result = make_result(dns_ok=False)
    text = format_text(result, analyze(result))

    assert text.startswith("NETWORK DIAGNOSTICS\n")
    assert "Local IP        192.168.1.105" in text
    assert "Gateway         ✅ Connected (192.168.1.1)" in text
    assert "Internet        ✅ Connected" in text
    assert "DNS Resolution  ❌ Failed" in text
    assert "Latency         24 ms" in text
    assert "Detected problem:\nDNS resolution failure." in text
    assert "Recommendation:\nCheck your DNS configuration." in text


def test_text_report_for_healthy_network(make_result):
    result = make_result()
    text = format_text(result, analyze(result))
    assert "Result:\nNo problems detected." in text
    assert "Detected problem" not in text


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"gateway_reachable": False}, "⚠️ No reply (192.168.1.1)"),
        ({"gateway_reachable": False, "internet_reachable": False}, "❌ Unreachable (192.168.1.1)"),
        ({"gateway_ip": None, "gateway_reachable": False}, "❌ Not found"),
    ],
)
def test_gateway_status_text(make_result, overrides, expected):
    result = make_result(**overrides)
    assert f"Gateway         {expected}" in format_text(result, analyze(result))


def test_missing_latency_is_shown_as_dash(make_result):
    result = make_result(latency_ms=None)
    assert "Latency         -" in format_text(result, analyze(result))


def test_json_report_contains_results_and_findings(make_result):
    result = make_result(dns_ok=False)
    data = json.loads(format_json(result, analyze(result)))

    assert data["diagnostics"]["local_ip"] == "192.168.1.105"
    assert data["diagnostics"]["dns_ok"] is False
    assert data["findings"][0]["severity"] == "error"


@pytest.mark.parametrize("fmt", ["txt", "json"])
def test_save_report_writes_timestamped_file(make_result, tmp_path, fmt):
    result = make_result()
    path = save_report(result, analyze(result), fmt, directory=tmp_path)

    assert path == tmp_path / f"network_report_20261218_214515.{fmt}"
    assert path.read_text(encoding="utf-8")


def test_save_report_rejects_unknown_format(make_result, tmp_path):
    result = make_result()
    with pytest.raises(ValueError):
        save_report(result, analyze(result), "pdf", directory=tmp_path)
