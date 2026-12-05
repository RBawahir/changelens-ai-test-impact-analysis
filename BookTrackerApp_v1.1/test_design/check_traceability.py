"""Fails loudly if TEST_CASES' test_ref entries drift from the real,
collectible pytest test functions -- run as part of CI / before claiming
A4/A5 done. Real verification, not aspirational."""
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_cases import TEST_CASES  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


def collect(suite_dir):
    out = subprocess.run(
        ["python3", "-m", "pytest", "--collect-only", "-q"],
        cwd=ROOT / suite_dir, capture_output=True, text=True,
    )
    ids = set()
    for line in out.stdout.splitlines():
        line = line.strip()
        if "::" in line and not line.startswith("="):
            ids.add(f"{suite_dir}/{line.split(' ')[0]}")
    return ids


def main():
    collected = collect("tests/api") | collect("tests/ui")
    # normalize UI ids which pytest-playwright suffixes with [chromium]
    collected_normalized = {c.split("[")[0] for c in collected}

    declared = {tc["test_ref"] for tc in TEST_CASES}
    missing_in_code = sorted(declared - collected_normalized)
    uncollected_but_declared_present = sorted(declared & collected_normalized)

    print(f"TEST_CASES declares {len(declared)} test_ref entries")
    print(f"pytest actually collects {len(collected_normalized)} test functions")
    print(f"Matched: {len(uncollected_but_declared_present)}")
    if missing_in_code:
        print(f"DRIFT -- declared in TEST_CASES but not found by pytest ({len(missing_in_code)}):")
        for m in missing_in_code:
            print("   ", m)
        sys.exit(1)

    extra = sorted(collected_normalized - declared)
    if extra:
        print(f"NOTE -- collected by pytest but not in TEST_CASES ({len(extra)}, likely helpers):")
        for e in extra:
            print("   ", e)

    print("OK: no traceability drift between TEST_CASES and the real test suite.")


if __name__ == "__main__":
    main()
