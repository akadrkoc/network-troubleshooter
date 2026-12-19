import pytest

from diagnostics import DiagnosticsResult


@pytest.fixture
def make_result():
    """Build a DiagnosticsResult for a healthy network, with optional overrides."""

    def _make(**overrides) -> DiagnosticsResult:
        values = dict(
            timestamp="2026-12-18T21:45:15",
            hostname="test-pc",
            local_ip="192.168.1.105",
            interface="en0",
            gateway_ip="192.168.1.1",
            gateway_reachable=True,
            internet_reachable=True,
            dns_ok=True,
            dns_resolved_ip="142.250.74.46",
            latency_ms=24.0,
        )
        values.update(overrides)
        return DiagnosticsResult(**values)

    return _make
