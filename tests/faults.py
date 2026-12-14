#!/usr/bin/env python3
"""Shows that the judge can fail: each fault is planted in a copy of src/jpeg.cho, built, and judged.

    python3 tests/faults.py <cancho> <directory for the builds>

One `ok` line a fault when exactly the checks named for it FAIL and the others named still pass; exit status is how
many did not. A fault whose text is no longer in the source is a failure too: the list is kept with the code.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FAULTS = [
    # (what, the text, what replaces it, the checks that must fail, checks that must still pass)
    ("two places of the zigzag exchanged", 'return "000108', 'return "000801', ["coefficients", "annex K", "grey", "4:2:0"], ["segments"]),
    ("one value wrong in annex K's AC luminance table", "0002010303020403050504040000017D0102030004", "0002010303020403050504040000017D0102030400", ["annex K", "camera"], ["coefficients", "grey", "4:2:2"]),
    ("one count wrong in annex K's DC chrominance table", '"000301010101', '"000201020101', ["annex K", "camera"], ["coefficients", "4:4:4"]),
    ("restart markers not handled", "if interval > 0 && done > 0 && done % interval == 0 {", "if interval > 0 && done < 0 {", ["restart"], ["segments"]),
    ("the DC prediction kept across a restart", "                c = 0;\n                while c < count {\n                    st[component(c) + 9] = 0;", "                c = count;\n                while c < count {\n                    st[component(c) + 9] = 0;", ["restart", "grey"], ["segments"]),
    ("a constant of the inverse DCT one off", "let z1 = (d2 + d6) * 4433;\n            let e2", "let z1 = (d2 + d6) * 4434;\n            let e2", ["grey", "4:4:4"], ["coefficients", "annex K"]),
    ("the inverse DCT's last rounding left out", "t10 + o3 + 131072 >> 18", "t10 + o3 + 131071 >> 18", ["grey"], ["coefficients"]),
    ("4:2:2's odd columns rounded like the even ones", "int_of(planes[row + cx + 1]) + 2 >> 2", "int_of(planes[row + cx + 1]) + 1 >> 2", ["4:2:2"], ["grey", "4:4:4", "4:2:0"]),
    ("4:2:0 always takes the row below", "    if y & 1 == 0 {\n        other = cy - 1;\n    }", "    if y & 1 == 2 {\n        other = cy - 1;\n    }", ["4:2:0"], ["grey", "4:4:4", "4:2:2"]),
    ("narrow colour filtered like wide colour", "    if wide <= 2 {\n        return int_of(planes[near + cx]);", "    if wide <= 0 {\n        return int_of(planes[near + cx]);", ["4:2:0"], ["4:2:2", "4:4:4"]),
    ("the colour conversion's rounding left out of red", "91881 * cr + 32768 >> 16", "91881 * cr >> 16", ["4:4:4", "4:2:2", "4:2:0"], ["grey", "coefficients"]),
    ("a scan that ran out of bytes taken as whole", "    if st[24] > st[22] {\n        return data_short();\n    }\n    if marker_after", "    if marker_after", ["broken"], ["grey"]),
    ("a comment passed over like an APP segment", "if marker >= 224 && marker <= 239 {", "if marker >= 224 && marker <= 239 || marker == 254 {", ["not taken"], ["segments"]),
    ("a table's length not judged before it is read", "if total > 256 || i + 17 + total > end {", "if total > 256 {", ["hostile"], ["coefficients"]),
    ("a coefficient placed past the block's end", "            if k > 63 {\n                return bad_coefficient();\n            }\n", "", ["hostile"], ["coefficients", "grey"]),
]


def main():
    cancho, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    source = (ROOT / "src" / "jpeg.cho").read_text()
    failures = 0
    for i, (what, old, new, must_fail, must_pass) in enumerate(FAULTS):
        verdict = "its text is not in src/jpeg.cho once"
        if source.count(old) == 1:
            planted = out / "jpeg.cho"
            planted.write_text(source.replace(old, new))
            tool = out / ("fault%d" % i)
            built = subprocess.run([cancho, "build", "--std", str(ROOT / "tools" / "jpegtool.cho"), str(planted), "-o", str(tool)], capture_output=True, text=True)
            if built.returncode != 0:
                verdict = "did not build: " + (built.stdout + built.stderr)[-200:]
            else:
                judged = subprocess.run([sys.executable, str(ROOT / "tests" / "judge.py"), str(tool), *must_fail, *must_pass], capture_output=True, text=True)
                state = {line[5:].split(": ")[0]: line[:4].strip() for line in judged.stdout.splitlines() if line[:5] in ("ok   ", "FAIL ")}
                wrong = [c for c in must_fail if state.get(c) != "FAIL"] + [c for c in must_pass if state.get(c) != "ok"]
                verdict = "" if not wrong else "not as expected: " + ", ".join("%s %s" % (c, state.get(c)) for c in wrong)
        print(("ok   " if not verdict else "FAIL ") + what + ": " + (verdict or "caught by " + ", ".join(must_fail)), flush=True)
        failures += 1 if verdict else 0
    sys.exit(failures)


if __name__ == "__main__":
    main()
