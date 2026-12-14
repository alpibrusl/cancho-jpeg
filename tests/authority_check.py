#!/usr/bin/env python3
"""A program's authority, diffed against a ceiling file.

    python3 tests/authority_check.py <cancho> <ceiling file> <source files...> [--expect-failure]

Runs `cancho authority --std --output json` over the sources and compares with the ceiling, which has one label a
line. It fails if the program performs a label the ceiling does not list (authority grew: the ceiling is edited in
the same change, in review), if the ceiling lists one the program no longer uses (a ceiling only comes down), if
the report is not bounded, or if it could not be produced. `--expect-failure` inverts the exit status, which is how
CI shows the gate can fail. The same check as cancho-robot's.
"""

import json
import subprocess
import sys


def labels(report):
    out = set()
    for label in report["labels"]:
        out.add(label["name"] if label["argument"] is None else '%s("%s")' % (label["name"], label["argument"]))
    return out


def main():
    args = sys.argv[1:]
    expect_failure = "--expect-failure" in args
    args = [a for a in args if a != "--expect-failure"]
    cancho, ceiling_file, sources = args[0], args[1], args[2:]
    done = subprocess.run([cancho, "authority", "--std", "--output", "json", *sources], capture_output=True, text=True)
    problems = []
    performed = set()
    if done.returncode != 0:
        problems.append("`cancho authority` failed: " + done.stderr.strip()[-300:])
    else:
        report = json.loads(done.stdout)
        lines = [l.strip() for l in open(ceiling_file) if l.strip() and not l.lstrip().startswith("#")]
        allowed_symbols = {l.split()[1] for l in lines if l.startswith("foreign ")}
        ceiling = {l for l in lines if not l.startswith("foreign ")}
        performed = labels(report)
        for label in sorted(performed - ceiling):
            problems.append("performs %s, which the ceiling does not allow" % label)
        for label in sorted(ceiling - performed):
            problems.append("the ceiling allows %s, which nothing performs (a ceiling only comes down)" % label)
        reached = set(report["foreign_symbols"])
        for sym in sorted(reached - allowed_symbols):
            problems.append("reaches the foreign symbol %s, which the ceiling does not allow" % sym)
        for sym in sorted(allowed_symbols - reached):
            problems.append("the ceiling allows the foreign symbol %s, which nothing reaches" % sym)
        if not allowed_symbols and not report["bounded"]:
            problems.append("the report is not bounded: " + ", ".join(report["unbounded_by"]))
    for p in problems:
        print("authority: " + p)
    failed = bool(problems)
    if expect_failure:
        print("authority: the gate refused, as it was meant to" if failed
              else "authority: the gate did NOT refuse a ceiling it should have")
        sys.exit(0 if failed else 1)
    if not failed:
        print("authority: ok (%s)" % ", ".join(sorted(performed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
