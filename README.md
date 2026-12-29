# Network Troubleshooter

A tool that helps employees diagnose internet connectivity problems and find the root cause, with a command-line interface and a web interface.

```
NETWORK DIAGNOSTICS
──────────────────────────────
Date            2026-12-18 21:45:15
Hostname        office-laptop
Local IP        192.168.1.105
Interface       en0
Gateway         ✅ Connected (192.168.1.1)
Internet        ✅ Connected
DNS Resolution  ❌ Failed
Latency         24 ms

Detected problem:
DNS resolution failure.

Recommendation:
Check your DNS configuration. Try a public DNS server such as 1.1.1.1 or 8.8.8.8, and flush the DNS cache.
```

## Screenshots

Hovering over the **?** icon on a failed check shows how to fix it:

![DNS failure with the fix steps open](docs/dns-failure.png)

A healthy network:

![All checks passed](docs/healthy.png)

*The screenshots use sample data.*

## Features

- Local IP address and network interface detection
- Default gateway detection and connectivity check
- Internet connectivity check
- DNS resolution test
- Latency measurement
- Root cause detection with recommendations
- Step-by-step fix instructions for failed checks in the web interface
- Reports in TXT and JSON format
- Command-line and Streamlit web interface
- Works on macOS, Linux and Windows

## Tech Stack

Python · psutil · socket · Streamlit · pytest

## Setup

Requires Python 3.10 or newer.

```bash
git clone https://github.com/akadrkoc/network-troubleshooter.git
cd network-troubleshooter
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### Web interface

```bash
streamlit run app.py
```

Open http://localhost:8501 and click **Run Diagnostics**. The results are shown as status cards, followed by the detected problem and a recommendation. The report can be downloaded as TXT or JSON.

Cards that need attention have a **?** icon. Hover over it to see the steps to fix the problem, including commands for Windows, macOS and Linux where needed. If a check fails only because of another problem, the box says which one to fix first.

### Command line

```bash
python cli.py                    # print the report
python cli.py --save txt         # also save it to reports/
python cli.py --save txt json    # save in both formats
python cli.py --json             # print JSON instead of text
```

The exit code is `0` when no problem is found and `1` when a problem is detected, so the tool can be used in scripts:

```bash
python cli.py || echo "Network problem detected"
```

## How It Works

The checks follow the network layers from the bottom up:

| Check | How |
|---|---|
| Local IP | Asks the OS which address it uses for outgoing traffic (psutil for the interface name) |
| Gateway | Reads the default route (`route` / `ip route`), then pings the router, falling back to a TCP check if ping is blocked |
| Internet | TCP connection to 1.1.1.1 and 8.8.8.8 by IP address, so it does not depend on DNS |
| DNS | Resolves `google.com` |
| Latency | Average TCP connect time to 1.1.1.1 over 3 attempts |

Because each layer depends on the one below it, the analyzer reports the **first failing layer** as the root cause instead of listing every failed check:

| Situation | Detected problem |
|---|---|
| No IP address | No network connection |
| IP starts with `169.254.` | No IP address from DHCP |
| No default route | No default gateway configured |
| Router does not respond | Cannot reach the router |
| Router works, internet does not | No internet access (ISP / modem issue) |
| Internet works, DNS does not | DNS resolution failure |
| Latency above 150 ms | High latency (warning) |

## Project Structure

```
network-troubleshooter/
├── diagnostics.py    # network checks
├── analyzer.py       # root cause detection, recommendations and fix steps
├── report.py         # TXT / JSON reports
├── cli.py            # command-line interface
├── app.py            # Streamlit web interface
├── docs/             # screenshots
├── reports/          # saved reports (not tracked by git)
└── tests/            # pytest tests
```

## Tests

```bash
pytest
```

Network calls are mocked, so the tests run offline and give the same result on every machine.
