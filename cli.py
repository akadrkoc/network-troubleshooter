"""Command-line interface for the network troubleshooter.

Examples:
    python cli.py                    # print the report
    python cli.py --save txt         # print and save as TXT
    python cli.py --save txt json    # save in both formats
    python cli.py --json             # print JSON instead of text

Exit code is 0 when no problem was found and 1 otherwise,
so the tool can also be used from scripts.
"""

from __future__ import annotations

import argparse
import sys

from analyzer import ERROR, analyze
from diagnostics import run_diagnostics
from report import format_json, format_text, save_report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose network connectivity problems.")
    parser.add_argument(
        "--save",
        nargs="+",
        choices=["txt", "json"],
        metavar="FORMAT",
        help="save the report to the reports/ folder (txt, json or both)",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    print("Running network diagnostics...", file=sys.stderr)
    result = run_diagnostics()
    findings = analyze(result)

    print(format_json(result, findings) if args.json else format_text(result, findings))

    for fmt in dict.fromkeys(args.save or []):  # drop duplicates, keep order
        print(f"Report saved: {save_report(result, findings, fmt)}", file=sys.stderr)

    return 1 if any(f.severity == ERROR for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
