import pytest

from analyzer import ERROR, OK, WARNING, analyze

OFFLINE = dict(internet_reachable=False, dns_ok=False, latency_ms=None)


def test_healthy_network_has_no_problems(make_result):
    findings = analyze(make_result())
    assert len(findings) == 1
    assert findings[0].severity == OK


@pytest.mark.parametrize(
    "overrides, expected_problem",
    [
        ({"local_ip": None, "gateway_reachable": False, **OFFLINE}, "no IP address"),
        ({"local_ip": "169.254.10.20", **OFFLINE}, "DHCP"),
        ({"gateway_ip": None, "gateway_reachable": False, **OFFLINE}, "No default gateway"),
        ({"gateway_reachable": False, **OFFLINE}, "Cannot reach the router"),
        (OFFLINE, "no internet access"),
        ({"dns_ok": False}, "DNS resolution failure"),
    ],
    ids=["no-ip", "apipa", "no-gateway", "router-down", "isp-down", "dns"],
)
def test_root_cause_is_detected(make_result, overrides, expected_problem):
    findings = analyze(make_result(**overrides))
    # Only the root cause is reported, not every failed check after it.
    assert len(findings) == 1
    assert findings[0].severity == ERROR
    assert expected_problem in findings[0].problem
    assert findings[0].recommendation


def test_router_ignoring_ping_is_not_a_problem_when_online(make_result):
    findings = analyze(make_result(gateway_reachable=False))
    assert [f.severity for f in findings] == [OK]


def test_high_latency_is_a_warning(make_result):
    findings = analyze(make_result(latency_ms=320))
    assert [f.severity for f in findings] == [WARNING]
    assert "320 ms" in findings[0].problem


def test_latency_at_threshold_is_fine(make_result):
    assert analyze(make_result(latency_ms=150))[0].severity == OK


def test_dns_failure_and_high_latency_are_both_reported(make_result):
    findings = analyze(make_result(dns_ok=False, latency_ms=320))
    assert [f.severity for f in findings] == [ERROR, WARNING]
