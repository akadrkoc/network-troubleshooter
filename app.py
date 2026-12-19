"""Streamlit web interface for the network troubleshooter.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from analyzer import ERROR, WARNING, analyze
from diagnostics import run_diagnostics
from report import format_json, format_text

st.set_page_config(page_title="Network Troubleshooter", page_icon="🌐", layout="wide")


def status_card(column, label: str, icon: str, value: str, detail: str = "") -> None:
    with column.container(border=True):
        st.caption(label)
        st.markdown(f"### {icon} {value}")
        st.caption(detail or "\u00a0")  # keep cards the same height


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
    icon = "✅" if latency_ms <= 50 else "⚠️" if latency_ms <= 150 else "❌"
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
cols = st.columns(5)
status_card(cols[0], "Local IP", "✅" if result.local_ip else "❌", result.local_ip or "None", result.interface or "")
status_card(cols[1], "Gateway", *gateway_card(result), result.gateway_ip or "")
status_card(
    cols[2], "Internet",
    "✅" if result.internet_reachable else "❌",
    "Connected" if result.internet_reachable else "Offline",
)
status_card(
    cols[3], "DNS Resolution",
    "✅" if result.dns_ok else "❌",
    "OK" if result.dns_ok else "Failed",
    result.dns_resolved_ip or "",
)
status_card(cols[4], "Latency", *latency_card(result.latency_ms))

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
