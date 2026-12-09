"""Review published port bindings in a local Docker Compose JSON export; flag bindings that are not explicitly loopback-only."""
import argparse
import json
from pathlib import Path
import sys

import ipaddress


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def inspect(data):
    obj = json.loads(data, object_pairs_hook=unique_object)
    services = obj.get("services") if isinstance(obj, dict) else None
    if not isinstance(services, dict) or not services:
        raise ValueError("Expected a nonempty services object")
    findings = []
    for name, service in services.items():
        if not isinstance(service, dict):
            raise ValueError(f"{name}: service must be an object")
        if service.get("network_mode") == "host":
            findings.append({"service": name, "rule": "host_network_mode"})
        ports = service.get("ports", [])
        if not isinstance(ports, list):
            raise ValueError(f"{name}: ports must be a list")
        for port in ports:
            if not isinstance(port, dict):
                raise ValueError(f"{name}: use normalized long-form port objects")
            target = port.get("target")
            if type(target) is not int or not 1 <= target <= 65535:
                raise ValueError(f"{name}: target must be an integer from 1 to 65535")
            host = port.get("host_ip")
            if host is not None and not isinstance(host, str):
                raise ValueError(f"{name}: host_ip must be a string")
            try:
                local = bool(host) and ipaddress.ip_address(host).is_loopback
            except ValueError as error:
                raise ValueError(f"{name}: host_ip is not an IP literal") from error
            if not local:
                findings.append({"service": name, "rule": "review_host_binding",
                                 "target": target, "host_ip": host or "(not specified)"})
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local file to review")
    args = parser.parse_args()
    try:
        data = args.input.read_text(encoding="utf-8-sig")
        findings = inspect(data)
    except (OSError, ValueError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"finding_count": len(findings), "findings": findings}, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
