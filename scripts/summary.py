#!/usr/bin/env python3
"""Turn the output of a test run on a QNX target into a job summary.

Understands GoogleTest, CTest, TAP, Unity and Check output. Anything else is reported from
the exit code alone. Writes Markdown to stdout (or --summary FILE) and `key=value`
lines for GitHub outputs to --outputs FILE.

Usage: summary.py --log test.log --exit-code N [--target "QNX ..."] [--accel kvm]
                  [--summary FILE] [--outputs FILE] [--title TEXT]
"""
import argparse
import re
import sys

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TAIL_LINES = 40


def clean(text):
    return ANSI.sub("", text).replace("\r\n", "\n").replace("\r", "\n")


def parse_gtest(text):
    ran = re.findall(r"^\[==========\] (\d+) tests? from \d+ test (?:suite|case)s? ran", text, re.M)
    if not ran:
        return None
    total = sum(int(n) for n in ran)
    passed = sum(int(n) for n in re.findall(r"^\[  PASSED  \] (\d+) tests?", text, re.M))
    failed_names = re.findall(r"^\[  FAILED  \] ([A-Za-z0-9_./]+\.[A-Za-z0-9_./]+)(?:,|\s|$)", text, re.M)
    failed_names = list(dict.fromkeys(failed_names))
    failed = sum(int(n) for n in re.findall(r"^\[  FAILED  \] (\d+) tests?, listed below", text, re.M))
    skipped = sum(int(n) for n in re.findall(r"^\[  SKIPPED \] (\d+) tests?", text, re.M))
    return {"format": "GoogleTest", "total": total, "passed": passed, "failed": max(failed, len(failed_names)),
            "skipped": skipped, "failures": failed_names}


def parse_ctest(text):
    found = re.search(r"(\d+)% tests passed, (\d+) tests? failed out of (\d+)", text)
    if not found:
        return None
    failed, total = int(found.group(2)), int(found.group(3))
    names = re.findall(r"^\s*\d+ - (\S+) \((?!Disabled|Skipped)[^)]*\)\s*$", text, re.M)
    return {"format": "CTest", "total": total, "passed": total - failed, "failed": failed,
            "skipped": 0, "failures": names}


def parse_tap(text):
    lines = re.findall(r"^(not ok|ok)\b[ \t]*(\d*)[ \t]*-?[ \t]*(.*)$", text, re.M)
    if not lines or not re.search(r"^1\.\.\d+", text, re.M) and len(lines) < 2:
        return None
    passed = failed = skipped = 0
    failures = []
    for state, number, rest in lines:
        directive = re.search(r"#\s*(skip|todo)", rest, re.I)
        if directive and directive.group(1).lower() == "skip":
            skipped += 1
        elif state == "ok" or directive:
            passed += 1
        else:
            failed += 1
            failures.append((rest.split("#")[0].strip() or f"test {number}").strip())
    return {"format": "TAP", "total": len(lines), "passed": passed, "failed": failed,
            "skipped": skipped, "failures": failures}


def parse_unity(text):
    found = re.findall(r"^(\d+) Tests (\d+) Failures (\d+) Ignored\s*$", text, re.M)
    if not found:
        return None
    total = sum(int(t) for t, _, _ in found)
    failed = sum(int(f) for _, f, _ in found)
    skipped = sum(int(i) for _, _, i in found)
    names = re.findall(r"^[^\n:]+:\d+:([A-Za-z0-9_]+):FAIL", text, re.M)
    return {"format": "Unity", "total": total, "passed": total - failed - skipped, "failed": failed,
            "skipped": skipped, "failures": names}


def parse_check(text):
    """The summary line of the Check framework, and of runners that print the same line (Expat)."""
    found = re.findall(r"^\d+%: Checks: (\d+), (?:Failures|Failed): (\d+)(?:, Errors: (\d+))?", text, re.M)
    if not found:
        return None
    total = sum(int(t) for t, _, _ in found)
    failed = sum(int(f) + int(e or 0) for _, f, e in found)
    names = re.findall(r"^[^\n:]+:\d+:[FE]:[^:\n]*:([A-Za-z0-9_]+):\d+:", text, re.M)
    return {"format": "Check", "total": total, "passed": total - failed, "failed": failed,
            "skipped": 0, "failures": list(dict.fromkeys(names))}


def parse(text):
    for parser in (parse_gtest, parse_ctest, parse_unity, parse_check, parse_tap):
        result = parser(text)
        if result:
            return result
    return None


def render(result, exit_code, target, accel, tail, title):
    ok = exit_code == 0 and not (result and result["failed"])
    lines = [f"### {'✅' if ok else '❌'} {title}", ""]
    if target:
        lines.append(f"Target: `{target}`" + (f" ({'KVM' if accel == 'kvm' else 'software emulation'})" if accel else ""))
        lines.append("")
    if result:
        lines += ["| Tests | Passed | Failed | Skipped | Format |", "|---|---|---|---|---|",
                  f"| {result['total']} | {result['passed']} | {result['failed']} | {result['skipped']} | {result['format']} |", ""]
        if result["failures"]:
            lines.append("Failed on QNX:")
            lines += [f"- `{name}`" for name in result["failures"][:50]]
            if len(result["failures"]) > 50:
                lines.append(f"- and {len(result['failures']) - 50} more")
            lines.append("")
    else:
        lines += [f"The test command exited with status {exit_code}. Its output was not in a format this action counts.", ""]
    if exit_code == 124:
        lines += ["The test command was stopped at the time limit.", ""]
    elif result and exit_code != 0 and not result["failed"]:
        lines += [f"Every counted test passed, but the test command exited with status {exit_code}.", ""]
    if not ok and tail:
        lines += ["<details><summary>Last lines of output</summary>", "", "```", *tail, "```", "", "</details>", ""]
    return "\n".join(lines), ok


def annotation(result, exit_code, target, ok):
    """One workflow annotation line. Annotations show on the run page to everyone, signed in or not."""
    def escape(text):
        return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    where = " ".join(target.split()[:1] + target.split()[2:3]) if target else "QNX"   # e.g. "QNX 8.0.0"
    if result:
        counts = f"{result['passed']} passed, {result['failed']} failed"
        if result["skipped"]:
            counts += f", {result['skipped']} skipped"
        counts += f" of {result['total']} ({result['format']})"
    else:
        counts = f"the test command exited with status {exit_code}"
    if ok:
        return f"::notice title=Tests on {where}::{escape(counts)}"
    names = ""
    if result and result["failures"]:
        shown = result["failures"][:10]
        names = ". Failed: " + ", ".join(shown) + (f" and {len(result['failures']) - 10} more" if len(result["failures"]) > 10 else "")
    elif result and not result["failed"]:
        names = f". Every counted test passed, but the test command exited with status {exit_code}"
    return f"::error title=Tests failed on {where}::{escape(counts + names)}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--target", default="")
    parser.add_argument("--accel", default="")
    parser.add_argument("--title", default="Tests on QNX 8.0")
    parser.add_argument("--summary")
    parser.add_argument("--outputs")
    parser.add_argument("--annotate", action="store_true", help="also print a workflow annotation with the counts")
    args = parser.parse_args(argv)

    try:
        with open(args.log, encoding="utf-8", errors="replace") as handle:
            text = clean(handle.read())
    except FileNotFoundError:
        text = ""
    result = parse(text)
    tail = [line for line in text.split("\n") if line.strip()][-TAIL_LINES:]
    markdown, ok = render(result, args.exit_code, args.target, args.accel, tail, args.title)

    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n")
    else:
        sys.stdout.write(markdown + "\n")
    if args.annotate:
        print(annotation(result, args.exit_code, args.target, ok))
    if args.outputs:
        with open(args.outputs, "a", encoding="utf-8") as handle:
            handle.write(f"passed={result['passed'] if result else ''}\n")
            handle.write(f"failed={result['failed'] if result else ''}\n")
            handle.write(f"total={result['total'] if result else ''}\n")
            handle.write(f"result={'pass' if ok else 'fail'}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
