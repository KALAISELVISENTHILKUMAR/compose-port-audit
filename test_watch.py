import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

ROOT = Path(__file__).resolve().parent
if (ROOT / "demo.csv").is_file():
    INITIAL = b"resource_id,environment,owner,cost_center\nreal-fixture,dev,team,code\n"
    VIOLATION = b"resource_id,environment,owner,cost_center\nreal-fixture,dev,,code\n"
else:
    INITIAL = b'{"services":{"api":{"ports":[{"target":8080,"host_ip":"127.0.0.1"}]}}}'
    VIOLATION = b'{"services":{"api":{"ports":[{"target":8080,"host_ip":"0.0.0.0"}]}}}'


def launch(source, target, seconds):
    return [sys.executable, str(ROOT / "watch.py"), str(source), "--report", str(target),
            "--interval", "0.05", "--duration", str(seconds)]


def replace(path, data):
    staged = path.with_suffix(".next")
    staged.write_bytes(data)
    os.replace(staged, path)


def await_report(path, revision):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
            if result["revision"] >= revision:
                return result
        except FileNotFoundError:
            pass
        time.sleep(0.02)
    raise AssertionError(f"cannot see report revision {revision}")


class WatchTests(unittest.TestCase):
    def test_observes_replacement_invalid_and_recovery(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "export"
            target = Path(folder) / "report"
            source.write_bytes(INITIAL)
            with subprocess.Popen(launch(source, target, 1.5), stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as running:
                try:
                    self.assertEqual(await_report(target, 1)["status"], "pass")
                    replace(source, VIOLATION)
                    reviewed = await_report(target, 2)
                    self.assertEqual(reviewed["status"], "review")
                    self.assertEqual(len(reviewed["diff_from_previous_valid"]["added"]), 1)
                    replace(source, b"")
                    self.assertEqual(await_report(target, 3)["status"], "input-invalid")
                    replace(source, INITIAL)
                    recovered = await_report(target, 4)
                    self.assertEqual(recovered["status"], "pass")
                    self.assertEqual(len(recovered["diff_from_previous_valid"]["resolved"]), 1)
                    stdout, stderr = running.communicate(timeout=4)
                    self.assertEqual(running.returncode, 0, stderr)
                    self.assertEqual([json.loads(line)["status"] for line in stdout.splitlines()],
                                     ["pass", "review", "input-invalid", "pass"])
                    self.assertEqual(json.loads(target.read_text())["revision"], 4)
                finally:
                    if running.poll() is None:
                        running.kill()

    def test_missing_input_and_exit(self):
        with TemporaryDirectory() as folder:
            source, target = Path(folder)/"missing", Path(folder)/"report"
            status = subprocess.run(launch(source, target, 0.05), capture_output=True, text=True, timeout=4)
            self.assertEqual(status.returncode, 2, status.stderr)
            self.assertEqual(json.loads(target.read_text())["status"], "input-missing")

    def test_report_cannot_replace_export(self):
        with TemporaryDirectory() as folder:
            source = Path(folder)/"export"
            source.write_bytes(INITIAL)
            bad = subprocess.run(launch(source, source, 0.05), capture_output=True, text=True, timeout=4)
            self.assertEqual(bad.returncode, 2, bad.stdout)
            self.assertEqual(source.read_bytes(), INITIAL)
