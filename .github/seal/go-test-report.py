"""Summarise gotestsum JSON files: per-file pass/fail/skip counts and every
skipped test grouped by its skip reason (the t.Skip message)."""
import collections
import glob
import json
import os
import sys

NOISE = ("=== RUN", "=== PAUSE", "=== CONT", "=== NAME", "--- SKIP", "--- PASS", "--- FAIL")


def load(path):
    outputs = collections.defaultdict(list)
    results = {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            test = ev.get("Test")
            if not test:
                continue
            key = (ev.get("Package", ""), test)
            action = ev.get("Action")
            if action == "output":
                outputs[key].append(ev.get("Output", ""))
            elif action in ("pass", "fail", "skip"):
                results[key] = action
    return outputs, results


def reason_for(lines):
    msgs = []
    for raw in lines:
        text = raw.replace("\r", "").strip()
        if not text or text.startswith(NOISE):
            continue
        msgs.append(text)
    return msgs[-1] if msgs else "(t.Skip/SkipNow without a message)"


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    files = sorted(glob.glob(os.path.join(root, "*-gotest.json")))
    if not files:
        print("No gotestsum JSON files in this leg (no go test phase ran here).")
        return
    totals = collections.Counter()
    for path in files:
        outputs, results = load(path)
        counts = collections.Counter(results.values())
        totals.update(counts)
        name = os.path.basename(path)
        print(f"== {name}: {counts['pass']} passed, {counts['fail']} failed, "
              f"{counts['skip']} skipped ({len(results)} tests incl. subtests)")
        by_reason = collections.defaultdict(list)
        for (pkg, test), action in sorted(results.items()):
            if action == "skip":
                short = pkg.replace("github.com/containerd/containerd/", "")
                by_reason[reason_for(outputs[(pkg, test)])].append(f"{short}.{test}")
        for reason, tests in sorted(by_reason.items(), key=lambda kv: -len(kv[1])):
            print(f"  SKIP [{len(tests)}] reason: {reason} -> {', '.join(tests)}")
        for (pkg, test), action in sorted(results.items()):
            if action == "fail":
                print(f"  FAIL {pkg}.{test}")
    print(f"TOTAL: {totals['pass']} passed, {totals['fail']} failed, {totals['skip']} skipped")


if __name__ == "__main__":
    main()
