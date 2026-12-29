"""Streamlit web interface for the network troubleshooter.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from analyzer import ERROR, GOOD_LATENCY_MS, HIGH_LATENCY_MS, WARNING, analyze, fix_steps
from diagnostics import run_diagnostics
from report import format_json, format_text

st.set_page_config(page_title="Network Troubleshooter", page_icon="🌐", layout="wide")


def fix_help(steps: list[str] | None) -> str | None:
    """Format fix steps as tooltip text. Healthy checks have no tooltip."""
    if not steps:
        return None
    if len(steps) == 1:
        return steps[0]
    return "**How to fix**\n\n" + "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))


def status_card(
    column, label: str, icon: str, value: str, detail: str = "", steps: list[str] | None = None
) -> None:
    with column.container(border=True):
        st.caption(label, help=fix_help(steps))
        st.markdown(f"### {icon} {value}")
        st.caption(detail or "\u00a0")  # keep cards the same height


def local_ip_card(local_ip: str | None) -> tuple[str, str]:
    # 169.254.x.x is self-assigned: the computer got no address from the router.
    healthy = local_ip and not local_ip.startswith("169.254.")
    return "✅" if healthy else "❌", local_ip or "None"


def gateway_card(result) -> tuple[str, str]:
    if not result.gateway_ip:
        return "❌", "Not found"
    if result.gateway_reachable:
        return "✅", "Connected"
    if result.internet_reachable:
        return "⚠️", "No reply"
    return "❌", "Unreachable"


def latency_card(latency_ms: float | None) -> tuple[str, str]:
    if latency_ms is None:
        return "❌", "-"
    icon = "✅" if latency_ms <= GOOD_LATENCY_MS else "⚠️" if latency_ms <= HIGH_LATENCY_MS else "❌"
    return icon, f"{latency_ms:.0f} ms"


st.title("🌐 Network Troubleshooter")
st.write("Check your connection step by step and find the cause of network problems.")

if st.button("Run Diagnostics", type="primary"):
    with st.spinner("Running network diagnostics..."):
        result = run_diagnostics()
        st.session_state.result = result
        st.session_state.findings = analyze(result)

if "result" not in st.session_state:
    st.info("Click **Run Diagnostics** to start.")
    st.stop()

result = st.session_state.result
findings = st.session_state.findings

# Status cards
steps = fix_steps(result)
cols = st.columns(5)
status_card(cols[0], "Local IP", *local_ip_card(result.local_ip), result.interface or "", steps.get("local_ip"))
status_card(cols[1], "Gateway", *gateway_card(result), result.gateway_ip or "", steps.get("gateway"))
status_card(
    cols[2], "Internet",
    "✅" if result.internet_reachable else "❌",
    "Connected" if result.internet_reachable else "Offline",
    steps=steps.get("internet"),
)
status_card(
    cols[3], "DNS Resolution",
    "✅" if result.dns_ok else "❌",
    "OK" if result.dns_ok else "Failed",
    result.dns_resolved_ip or "",
    steps.get("dns"),
)
status_card(cols[4], "Latency", *latency_card(result.latency_ms), steps=steps.get("latency"))

# Problems and recommendations
st.subheader("Result")
for finding in findings:
    message = f"**{finding.problem}**\n\n{finding.recommendation}"
    if finding.severity == ERROR:
        st.error(message, icon="🚨")
    elif finding.severity == WARNING:
        st.warning(message, icon="⚠️")
    else:
        st.success(message, icon="✅")

# Report
st.subheader("Report")
text_report = format_text(result, findings)
stamp = result.timestamp.replace(":", "").replace("-", "").replace("T", "_")
left, right, _ = st.columns([1, 1, 4])
left.download_button("Download TXT", text_report, f"network_report_{stamp}.txt", "text/plain")
right.download_button(
    "Download JSON", format_json(result, findings), f"network_report_{stamp}.json", "application/json"
)
with st.expander("Show report"):
    st.code(text_report, language=None)

st.caption(f"Last run: {result.timestamp.replace('T', ' ')} on {result.hostname}")
