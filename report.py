"""Build and save diagnostic reports as plain text or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from analyzer import OK, Finding
from diagnostics import DiagnosticsResult

REPORTS_DIR = Path(__file__).parent / "reports"
LINE = "─" * 30


def _status(ok: bool, ok_text: str, fail_text: str) -> str:
    return f"✅ {ok_text}" if ok else f"❌ {fail_text}"


def _gateway_status(result: DiagnosticsResult) -> str:
    if not result.gateway_ip:
        return "❌ Not found"
    if result.gateway_reachable:
        return f"✅ Connected ({result.gateway_ip})"
    if result.internet_reachable:
        # The router works (we are online) but ignores ping.
        return f"⚠️ No reply ({result.gateway_ip})"
    return f"❌ Unreachable ({result.gateway_ip})"


def format_text(result: DiagnosticsResult, findings: list[Finding]) -> str:
    rows = [
        ("Date", result.timestamp.replace("T", " ")),
        ("Hostname", result.hostname),
        ("Local IP", result.local_ip or "❌ None"),
        ("Interface", result.interface or "-"),
        ("Gateway", _gateway_status(result)),
        ("Internet", _status(result.internet_reachable, "Connected", "Not connected")),
        ("DNS Resolution", _status(result.dns_ok, "OK", "Failed")),
        ("Latency", f"{result.latency_ms:.0f} ms" if result.latency_ms is not None else "-"),
    ]
    lines = ["NETWORK DIAGNOSTICS", LINE]
    lines += [f"{label:<16}{value}" for label, value in rows]

    for finding in findings:
        if finding.severity == OK:
            lines += ["", "Result:", finding.problem, "", finding.recommendation]
        else:
            lines += ["", "Detected problem:", finding.problem, "", "Recommendation:", finding.recommendation]
    return "\n".join(lines) + "\n"


def to_dict(result: DiagnosticsResult, findings: list[Finding]) -> dict:
    return {"diagnostics": result.to_dict(), "findings": [asdict(f) for f in findings]}


def format_json(result: DiagnosticsResult, findings: list[Finding]) -> str:
    return json.dumps(to_dict(result, findings), indent=2, ensure_ascii=False)


def save_report(
    result: DiagnosticsResult,
    findings: list[Finding],
    fmt: str = "txt",
    directory: Path = REPORTS_DIR,
) -> Path:
    """Write the report to `directory` and return the file path."""
    if fmt not in ("txt", "json"):
        raise ValueError(f"Unsupported format: {fmt}")
    stamp = datetime.fromisoformat(result.timestamp).strftime("%Y%m%d_%H%M%S")
    path = Path(directory) / f"network_report_{stamp}.{fmt}"
    path.parent.mkdir(parents=True, exist_ok=True)
    content = format_text(result, findings) if fmt == "txt" else format_json(result, findings)
    path.write_text(content, encoding="utf-8")
    return path


if __name__ == "__main__":
    from analyzer import analyze
    from diagnostics import run_diagnostics

    result = run_diagnostics()
    findings = analyze(result)
    print(format_text(result, findings))
    for fmt in ("txt", "json"):
        print(f"Saved: {save_report(result, findings, fmt)}")
