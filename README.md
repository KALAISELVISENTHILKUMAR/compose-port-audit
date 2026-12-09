# Compose Port Audit

Review published port bindings in a local Docker Compose JSON export; flag bindings that are not explicitly loopback-only. This is an AI-assisted starter with synthetic sample data, not a deployed service.

## Requirements and setup

Python 3.10 or later. No packages, credentials, or setup scripts are needed. Download or clone this repository, then open a terminal in its root. On Windows, use `py -3` if `python3` is unavailable.

## Run the demo

```bash
python3 audit.py demo.json
```

The synthetic demo produces **1 finding** and exits with status `1`. Replace `demo.json` with your own local file using the same format.

Long-form entries with loopback `host_ip` pass. An omitted, wildcard, or non-loopback `host_ip` raises a finding; `network_mode: host` is a separate finding.

| Exit code | Meaning |
| --- | --- |
| 0 | Valid input with no findings |
| 1 | Valid input with findings; see JSON on stdout |
| 2 | Missing or invalid input; see stderr |

## Tests

```bash
python3 -m unittest discover -v
```

## Limits

Reads normalized JSON only, not YAML or short port strings. Does not connect to Docker or the network, infer effective firewall policy, or audit runtime state.

## Practice task

Change one value in the sample, predict the result, and explain the checker’s decision. Add a new test before extending a rule.

## Monitor an actual local export

Run a bounded watch session on the one file you choose:

```sh
python3 watch.py demo.json --report watch-report.json --interval 0.5 --duration 5
python3 -m unittest discover -v
```

Point the watcher at a trusted exporter that writes normalized Docker Compose JSON. It does not run Docker, inspect running containers, touch sockets, or verify network reachability.

Start an exporter separately or atomically replace the file while the watch runs. The watcher audits the initial state and every sampled content change, records a SHA-256 digest, streams one JSON line per revision, and atomically updates the separate JSON report. Added/resolved findings are compared to the previous **valid** export. A missing or malformed export overwrites the old report with an explicit invalid state, not a clean audit. Short-lived intermediate changes between polls can be missed; choose the interval and have your exporter use atomic replacement.

Exit status is the final state: 0 clean, 1 review needed, 2 invalid or missing (or setup error), 130 interrupted. Keep the input and output directories under trusted local control and use a dedicated output file. Audited input is bounded to 4 MiB. No hosted or cloud execution tested; the CLI and live file replacements were tested locally. AI-assisted implementation.
