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
