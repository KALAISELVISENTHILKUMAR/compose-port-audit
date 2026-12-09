"""Watch one authorized local export; atomically replace a separate audit report."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import csv
import json
import math
import os
from pathlib import Path
import stat
import sys
import tempfile
import time

from audit import inspect

MAX = 4 * 1024 * 1024


def read_export(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("export must be a regular non-symlink file")
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("export must be a regular file")
        data = stream.read(MAX + 1)
        if len(data) > MAX:
            raise ValueError("export exceeds 4 MiB")
        return data


def measure(path):
    try:
        raw = read_export(path)
    except FileNotFoundError:
        return "input-missing", None, [], "selected export does not exist"
    except (OSError, ValueError) as exc:
        return "input-invalid", None, [], str(exc)
    digest = sha256(raw).hexdigest()
    try:
        results = inspect(raw.decode("utf-8-sig"))
    except (ValueError, csv.Error, RecursionError) as exc:
        return "input-invalid", digest, [], str(exc)
    return "review" if results else "pass", digest, results, None


def diff(old, new):
    def counts(values):
        return Counter(json.dumps(v, sort_keys=True) for v in values)
    old_count, new_count = counts(old), counts(new)
    return {"added": [json.loads(item) for item in sorted((new_count-old_count).elements())],
            "resolved": [json.loads(item) for item in sorted((old_count-new_count).elements())]}


def atomic_report(path, report):
    fd, temp = tempfile.mkstemp(prefix=".audit-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def check_output(source, target):
    if source == target or target.is_symlink():
        raise ValueError("report must be a separate non-symlink path")
    if target.exists():
        if not target.is_file():
            raise ValueError("report must be a regular file path")
        try:
            if target.samefile(source):
                raise ValueError("report and export cannot refer to the same file")
        except FileNotFoundError:
            pass


def seconds(value, low, high):
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"duration or interval outside {low}–{high} seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--duration", type=float, required=True)
    args = parser.parse_args()
    try:
        seconds(args.interval, 0.05, 3600)
        seconds(args.duration, 0.05, 86400)
        source = args.export.parent.resolve(strict=True) / args.export.name
        target = args.report.parent.resolve(strict=True) / args.report.name
        check_output(source, target)
        deadline = time.monotonic() + args.duration
        revision, previous, valid = 0, None, None
        while True:
            status, digest, findings, error = measure(source)
            key = status, digest, error
            if key != previous:
                check_output(source, target)
                revision += 1
                current_valid = status in {"pass", "review"}
                report = {"revision": revision, "status": status, "observed_utc": datetime.now(timezone.utc).isoformat(),
                          "export_sha256": digest, "finding_count": len(findings) if current_valid else None,
                          "findings": findings if current_valid else None, "error": error,
                          "diff_from_previous_valid": diff(valid, findings) if valid is not None and current_valid else None}
                atomic_report(target, report)
                print(json.dumps(report, sort_keys=True), flush=True)
                if current_valid:
                    valid = findings
                previous = key
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(args.interval, remaining))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Cannot watch export: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return {"pass": 0, "review": 1, "input-invalid": 2, "input-missing": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
