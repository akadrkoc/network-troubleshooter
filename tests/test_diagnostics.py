"""Tests for the network checks. The OS and network are mocked,
so these tests run offline and give the same result on every machine."""

import socket

import pytest

import diagnostics


@pytest.mark.parametrize(
    "system, output",
    [
        ("Darwin", "   route to: default\n    gateway: 192.168.1.1\n  interface: en0\n"),
        ("Linux", "default via 192.168.1.1 dev wlan0 proto dhcp metric 600\n"),
        (
            "Windows",
            "Network Destination        Netmask          Gateway       Interface  Metric\n"
            "          0.0.0.0          0.0.0.0      192.168.1.1    192.168.1.105     25\n",
        ),
    ],
)
def test_default_gateway_is_parsed_per_os(monkeypatch, system, output):
    monkeypatch.setattr(diagnostics.platform, "system", lambda: system)
    monkeypatch.setattr(diagnostics, "_run", lambda cmd: output)
    assert diagnostics.get_default_gateway() == "192.168.1.1"


def test_no_default_route_returns_none(monkeypatch):
    monkeypatch.setattr(diagnostics.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(diagnostics, "_run", lambda cmd: "route: writing to routing socket: not in table\n")
    assert diagnostics.get_default_gateway() is None


def test_gateway_check_without_gateway():
    assert diagnostics.check_gateway(None) is False


def test_gateway_reachable_by_ping(monkeypatch):
    monkeypatch.setattr(diagnostics, "ping", lambda host: True)
    assert diagnostics.check_gateway("192.168.1.1") is True


def test_gateway_refusing_connection_counts_as_reachable(monkeypatch):
    def refuse(*args, **kwargs):
        raise ConnectionRefusedError

    monkeypatch.setattr(diagnostics, "ping", lambda host: False)
    monkeypatch.setattr(diagnostics.socket, "create_connection", refuse)
    assert diagnostics.check_gateway("192.168.1.1") is True


def test_gateway_unreachable(monkeypatch):
    def timeout(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(diagnostics, "ping", lambda host: False)
    monkeypatch.setattr(diagnostics.socket, "create_connection", timeout)
    assert diagnostics.check_gateway("192.168.1.1") is False


def test_dns_failure(monkeypatch):
    def fail(*args, **kwargs):
        raise socket.gaierror("Name or service not known")

    monkeypatch.setattr(diagnostics.socket, "getaddrinfo", fail)
    assert diagnostics.check_dns("example.com") == (False, None)


def test_dns_success(monkeypatch):
    answer = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
    monkeypatch.setattr(diagnostics.socket, "getaddrinfo", lambda *a, **k: answer)
    assert diagnostics.check_dns("example.com") == (True, "93.184.216.34")


def test_internet_is_up_if_any_target_answers(monkeypatch):
    monkeypatch.setattr(diagnostics, "tcp_connect", lambda host, port: 10.0 if host == "8.8.8.8" else None)
    assert diagnostics.check_internet() is True


def test_internet_is_down_if_no_target_answers(monkeypatch):
    monkeypatch.setattr(diagnostics, "tcp_connect", lambda host, port: None)
    assert diagnostics.check_internet() is False


def test_latency_averages_successful_attempts(monkeypatch):
    times = iter([10.0, None, 20.0])
    monkeypatch.setattr(diagnostics, "tcp_connect", lambda host, port: next(times))
    assert diagnostics.measure_latency(attempts=3) == 15.0


def test_latency_is_none_when_all_attempts_fail(monkeypatch):
    monkeypatch.setattr(diagnostics, "tcp_connect", lambda host, port: None)
    assert diagnostics.measure_latency() is None
