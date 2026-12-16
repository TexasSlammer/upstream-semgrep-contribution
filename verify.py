"""Recheck the two rule revisions on inert fixtures without executing fixture code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
PIN = "16b9e6d45f10649f6a531ec4838ed9924372c3bc"
SHA256 = "a1ae4abf7e9476d4a440236d2d8743263e7fb39e1c68f2680467cbc66b3f7431"
URL = (f"https://raw.githubusercontent.com/semgrep/semgrep-rules/{PIN}/"
       "python/lang/security/deserialization/avoid-pyyaml-load.yaml")
PATCHED = ROOT / "rule/avoid-pyyaml-load.yaml"
ENV = dict(os.environ, SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0")


def compare(rule, section, expected_count):
    # Preserve probe line numbers. Unannotated probes produce "unexpected" matches
    # in test mode. Compare those line numbers with the checked-in evidence instead.
    expected = {(name, int(line)) for name, line in re.findall(r"(?m)^  ([\w.-]+\.py):(\d+)$", section)}
    if len(expected) != expected_count:
        raise RuntimeError("invalid probe evidence")
    actual = set()
    for probe in sorted((ROOT / "reproduction/probes").glob("*.py")):
        run = subprocess.run(["semgrep", "test", "--json", "--config", str(rule), str(probe)],
                             env=ENV, capture_output=True, timeout=90)
        if run.returncode not in (0, 1):
            raise RuntimeError(f"Semgrep failed for {probe.name}: {run.stderr.decode(errors='replace')}")
        report = json.loads(run.stdout)
        if report["config_with_errors"] or len(report["results"]) != 1:
            raise RuntimeError(f"configuration error on {probe.name}")
        checks = next(iter(report["results"].values()))["checks"]
        if run.returncode and not checks:
            raise RuntimeError(f"no result for {probe.name}")
        for name, check in checks.items():
            if name != "avoid-pyyaml-load" or check["errors"]:
                raise RuntimeError(f"unexpected rule or errors for {probe.name}")
            for filename, match in check["matches"].items():
                if Path(filename).name != probe.name:
                    raise RuntimeError("wrong test target")
                actual.update((probe.name, line) for line in match["reported_lines"])
    if actual != expected:
        raise RuntimeError(f"probe mismatches: {sorted(actual ^ expected)}")
    return actual


def check_archive():
    # Check the final three-way table, not the earlier two-way capture.
    text = (ROOT / "measurement/fp-scan-results.txt").read_text(encoding="utf-8")
    table = text.split("Findings per rule variant")[-1]
    rows = re.findall(r"(?m)^([a-z0-9-]+) +(\d+) +(\d+) +(\d+) +(\d+) +(\d+) *$", table)
    if (len(rows) != 6 or sum(int(r[1]) for r in rows) != 3578
            or any(a != b or b != c or delta != "0" for _, _, a, b, c, delta in rows)):
        raise RuntimeError("archived corpus totals differ")
    print("Archived table verified: 3,578 files, 6 projects, 0 new findings (no new corpus scan)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, help="use a local copy of the pinned upstream YAML")
    args = parser.parse_args()
    check_archive()
    subprocess.run(["semgrep", "test", "--config", str(PATCHED), str(PATCHED.with_suffix(".py"))],
                   env=ENV, check=True, timeout=120)
    if args.baseline:
        data = args.baseline.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise RuntimeError("unexpected baseline digest")
    evidence = (ROOT / "reproduction/evidence-probe-corpus.txt").read_text(encoding="utf-8")
    a, b = evidence.split("IMPROVED rule matches")
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp) / PATCHED.name
        original.write_bytes(data)
        before = compare(original, a, 7)
        after = compare(PATCHED, b, 17)
    if not before <= after:
        raise RuntimeError("lost probe matches")
    print(f"Live probe comparison: {len(before)} -> {len(after)}, {len(before - after)} lost")


if __name__ == "__main__":
    main()
