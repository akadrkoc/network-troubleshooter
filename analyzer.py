"""Turn raw diagnostic results into detected problems and recommendations.

Network layers depend on each other: no IP -> no router -> no internet -> no DNS.
So we walk the layers from the bottom and report the first one that fails
as the root cause, instead of listing every check that failed as a side effect.
"""

from __future__ import annotations

from dataclasses import dataclass

from diagnostics import DiagnosticsResult

HIGH_LATENCY_MS = 150

ERROR = "error"
WARNING = "warning"
OK = "ok"


@dataclass
class Finding:
    severity: str  # ERROR, WARNING or OK
    problem: str
    recommendation: str


def analyze(result: DiagnosticsResult) -> list[Finding]:
    findings: list[Finding] = []

    root_cause = _find_root_cause(result)
    if root_cause:
        findings.append(root_cause)

    if result.latency_ms is not None and result.latency_ms > HIGH_LATENCY_MS:
        findings.append(Finding(
            WARNING,
            f"High latency ({result.latency_ms:.0f} ms).",
            "Move closer to the Wi-Fi router or use a cable, close bandwidth-heavy "
            "applications, and check whether others on the network are affected.",
        ))

    if not findings:
        findings.append(Finding(OK, "No problems detected.", "Your network connection looks healthy."))
    return findings


def _find_root_cause(result: DiagnosticsResult) -> Finding | None:
    if not result.local_ip:
        return Finding(
            ERROR,
            "No network connection: the computer has no IP address.",
            "Check that Wi-Fi is turned on or the Ethernet cable is plugged in, "
            "and that the network adapter is enabled.",
        )

    if result.local_ip.startswith("169.254."):
        return Finding(
            ERROR,
            f"No IP address from DHCP (self-assigned {result.local_ip}).",
            "The router did not hand out an address. Reconnect to the network, "
            "renew the DHCP lease, or restart the router.",
        )

    # Some routers ignore ping and closed ports. If the internet works,
    # the router is clearly fine, so only blame it when the internet is down too.
    if not result.internet_reachable:
        if not result.gateway_ip:
            return Finding(
                ERROR,
                "No default gateway configured.",
                "Reconnect to the network or renew the DHCP lease. If the IP is set "
                "manually, check the gateway in the network settings.",
            )
        if not result.gateway_reachable:
            return Finding(
                ERROR,
                f"Cannot reach the router ({result.gateway_ip}).",
                "Check the Wi-Fi signal or cable, then restart the router.",
            )
        return Finding(
            ERROR,
            "The router is reachable, but there is no internet access.",
            "The problem is likely between the router and the ISP. Restart the "
            "modem/router, check for an ISP outage, or check firewall/proxy settings.",
        )

    if not result.dns_ok:
        return Finding(
            ERROR,
            "DNS resolution failure.",
            "Check your DNS configuration. Try a public DNS server such as "
            "1.1.1.1 or 8.8.8.8, and flush the DNS cache.",
        )

    return None
