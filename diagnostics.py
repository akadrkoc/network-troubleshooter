"""Network diagnostic checks: local IP, gateway, internet, DNS and latency.

Every check is a small standalone function so it can be tested and reused
by the CLI and the Streamlit app. `run_diagnostics()` runs them all and
returns a single `DiagnosticsResult`.
"""

from __future__ import annotations

import platform
import re
import socket
import subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime

import psutil

# Public resolvers used as "is the internet reachable?" targets.
# We connect by IP so this check does not depend on DNS.
INTERNET_TARGETS = [("1.1.1.1", 53), ("8.8.8.8", 53)]
DNS_TEST_HOST = "google.com"
DEFAULT_TIMEOUT = 2.0


@dataclass
class DiagnosticsResult:
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    hostname: str = field(default_factory=socket.gethostname)
    local_ip: str | None = None
    interface: str | None = None
    gateway_ip: str | None = None
    gateway_reachable: bool = False
    internet_reachable: bool = False
    dns_ok: bool = False
    dns_resolved_ip: str | None = None
    latency_ms: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def tcp_connect(host: str, port: int, timeout: float = DEFAULT_TIMEOUT) -> float | None:
    """Open a TCP connection and return the time it took in ms, or None on failure."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError:
        return None
    return (time.perf_counter() - start) * 1000


def get_local_ip() -> tuple[str | None, str | None]:
    """Return (local IPv4 address, interface name).

    Connecting a UDP socket sends no packets, but makes the OS pick the
    outgoing interface, so getsockname() gives the IP actually in use.
    """
    ip = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
    except OSError:
        pass

    stats = psutil.net_if_stats()
    for name, addrs in psutil.net_if_addrs().items():
        for addr in addrs:
            if addr.family != socket.AF_INET or addr.address.startswith("127."):
                continue
            if ip is None and stats.get(name) and stats[name].isup:
                # No route out: fall back to the first active interface.
                return addr.address, name
            if addr.address == ip:
                return ip, name
    return ip, None


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def get_default_gateway() -> str | None:
    """Read the default gateway IP from the OS routing table."""
    system = platform.system()
    if system == "Darwin":
        match = re.search(r"gateway:\s*(\S+)", _run(["route", "-n", "get", "default"]))
    elif system == "Linux":
        match = re.search(r"default via (\S+)", _run(["ip", "route", "show", "default"]))
    elif system == "Windows":
        # Line looks like: 0.0.0.0  0.0.0.0  192.168.1.1  192.168.1.105  25
        match = re.search(r"0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", _run(["route", "print", "0.0.0.0"]))
    else:
        return None
    return match.group(1) if match else None


def ping(host: str, timeout: float = DEFAULT_TIMEOUT) -> bool:
    """Send a single ICMP ping using the system ping command."""
    system = platform.system()
    if system == "Windows":
        cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), host]
    elif system == "Darwin":
        cmd = ["ping", "-c", "1", "-t", str(max(1, int(timeout))), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(max(1, int(timeout))), host]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout + 2).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_gateway(gateway_ip: str | None) -> bool:
    """Is the router reachable? Tries ping first, then common TCP ports
    (some routers block ping but still answer on port 53/80/443)."""
    if not gateway_ip:
        return False
    if ping(gateway_ip):
        return True
    for port in (53, 80, 443):
        try:
            with socket.create_connection((gateway_ip, port), timeout=1):
                return True
        except ConnectionRefusedError:
            return True  # The router answered with a refusal, so it is up.
        except OSError:
            continue
    return False


def check_internet() -> bool:
    """True if any public server is reachable by IP address."""
    return any(tcp_connect(host, port) is not None for host, port in INTERNET_TARGETS)


def check_dns(hostname: str = DNS_TEST_HOST) -> tuple[bool, str | None]:
    """Resolve a hostname. Returns (success, first resolved IP)."""
    try:
        infos = socket.getaddrinfo(hostname, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        return False, None
    return True, infos[0][4][0]


def measure_latency(host: str = "1.1.1.1", port: int = 53, attempts: int = 3) -> float | None:
    """Average TCP connect time in ms over several attempts, or None if all fail."""
    times = [t for _ in range(attempts) if (t := tcp_connect(host, port)) is not None]
    return round(sum(times) / len(times), 1) if times else None


def run_diagnostics() -> DiagnosticsResult:
    result = DiagnosticsResult()
    result.local_ip, result.interface = get_local_ip()
    result.gateway_ip = get_default_gateway()
    result.gateway_reachable = check_gateway(result.gateway_ip)
    result.internet_reachable = check_internet()
    result.dns_ok, result.dns_resolved_ip = check_dns()
    if result.internet_reachable:
        result.latency_ms = measure_latency()
    return result


if __name__ == "__main__":
    for key, value in run_diagnostics().to_dict().items():
        print(f"{key:<18} {value}")
