"""Turn raw diagnostic results into detected problems and recommendations.

Network layers depend on each other: no IP -> no router -> no internet -> no DNS.
So we walk the layers from the bottom and report the first one that fails
as the root cause, instead of listing every check that failed as a side effect.
"""

from __future__ import annotations

from dataclasses import dataclass

from diagnostics import DiagnosticsResult

GOOD_LATENCY_MS = 50
HIGH_LATENCY_MS = 150

ERROR = "error"
WARNING = "warning"
OK = "ok"

RUN_AGAIN = "Run the diagnostics again."
RENEW_DHCP = (
    "Renew the DHCP lease:\n"
    "    - Windows: `ipconfig /renew`\n"
    "    - macOS: System Settings > Network > Details > TCP/IP > Renew DHCP Lease\n"
    "    - Linux: reconnect to the network"
)

NO_IP_STEPS = [
    "Check that Wi-Fi is turned on or the Ethernet cable is plugged in.",
    "Turn off airplane mode.",
    "Check that the network adapter is enabled in the network settings.",
    "Disconnect from the network and connect again.",
    RUN_AGAIN,
]
NO_DHCP_STEPS = [
    "Disconnect from the network and connect again.",
    RENEW_DHCP,
    "Restart the router.",
    RUN_AGAIN,
]
NO_GATEWAY_STEPS = [
    "Disconnect from the network and connect again.",
    RENEW_DHCP,
    "If the IP address is set manually, check the gateway address in the network settings.",
    RUN_AGAIN,
]
GATEWAY_UNREACHABLE_STEPS = [
    "Move closer to the router, or check the Ethernet cable.",
    "Check whether other devices can connect to the same network.",
    "Unplug the router for 30 seconds, then plug it in again.",
    RUN_AGAIN,
]
NO_INTERNET_STEPS = [
    "Check whether other devices on the network have internet access.",
    "Restart the modem and the router.",
    "Turn off any VPN or proxy, and check the firewall settings.",
    "Check whether your internet provider has an outage.",
    RUN_AGAIN,
]
DNS_STEPS = [
    "Flush the DNS cache:\n"
    "    - Windows: `ipconfig /flushdns`\n"
    "    - macOS: `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`\n"
    "    - Linux: `resolvectl flush-caches`",
    "Set the DNS server to `1.1.1.1` or `8.8.8.8` in the network settings.",
    "Turn off any VPN and try again.",
    RUN_AGAIN,
]
LATENCY_STEPS = [
    "Move closer to the Wi-Fi router, or use an Ethernet cable.",
    "Pause downloads, video calls and cloud backups.",
    "Turn off any VPN and try again.",
    "Check whether other devices on the network are also slow.",
    RUN_AGAIN,
]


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


def fix_steps(result: DiagnosticsResult) -> dict[str, list[str]]:
    """Return the steps to fix each failed check, keyed by check name.

    Checks that fail only because a lower layer is down point to that layer,
    so the user does not change DNS settings when the router is the problem.
    Healthy checks are left out.
    """
    if not result.local_ip:
        return {"local_ip": NO_IP_STEPS, **_blocked_by("Local IP", "gateway", "internet", "dns", "latency")}
    if result.local_ip.startswith("169.254."):
        return {"local_ip": NO_DHCP_STEPS, **_blocked_by("Local IP", "gateway", "internet", "dns", "latency")}

    if not result.internet_reachable:
        if result.gateway_reachable:
            return {"internet": NO_INTERNET_STEPS, **_blocked_by("Internet", "dns", "latency")}
        steps = GATEWAY_UNREACHABLE_STEPS if result.gateway_ip else NO_GATEWAY_STEPS
        return {"gateway": steps, **_blocked_by("Gateway", "internet", "dns", "latency")}

    steps_by_check: dict[str, list[str]] = {}
    if not result.gateway_reachable:
        steps_by_check["gateway"] = [
            "No action needed. The internet works, so the router is fine; it probably ignores ping."
            if result.gateway_ip
            else "No action needed. The internet works, but the gateway address could not be detected."
        ]
    if not result.dns_ok:
        steps_by_check["dns"] = DNS_STEPS
    if result.latency_ms is None:
        steps_by_check["latency"] = ["Latency could not be measured. " + RUN_AGAIN]
    elif result.latency_ms > GOOD_LATENCY_MS:
        steps_by_check["latency"] = LATENCY_STEPS
    return steps_by_check


def _blocked_by(cause: str, *checks: str) -> dict[str, list[str]]:
    return {check: [f"Fix the {cause} problem first, then run the diagnostics again."] for check in checks}
