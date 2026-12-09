#!/usr/bin/env python3
"""Turn a CMake build directory's CTest list into a script that runs those tests on a QNX target.

The tests were cross-compiled, so `ctest` cannot run them on the runner. This reads the list CTest
would run (`ctest --show-only=json-v1`), and writes a POSIX shell script that runs each test on the
target from the same place in the tree and prints TAP: one `ok` / `not ok` line per CTest test.

On the target the workspace is copied to `$PWD/ws` with the same relative paths, so every path
under the workspace in a command, a working directory or an environment value is rewritten.

Usage: ctest_plan.py --json ctest.json --workspace DIR --out test.sh [--timeout SECONDS]
"""
import argparse
import json
import os
import shlex
import sys

DEFAULT_TIMEOUT = 300

HEADER = r"""# Written by setup-qnx from the CTest list. Runs on the QNX target.
W="$PWD/ws"
out="$PWD/.setup-qnx-test.out"
fails=0
libs="$(find "$W" -name '*.so*' 2> /dev/null | sed 's|/[^/]*$||' | sort -u | tr '\n' ':')"
export LD_LIBRARY_PATH="$libs$LD_LIBRARY_PATH"

if command -v timeout > /dev/null 2>&1; then
  limited=1
else
  limited=0
  echo "# the target has no timeout command, so no test has a time limit of its own"
fi

# run_test <seconds> <directory> <command...>: run one test, output to $out.
run_test() {
  limit="$1"; dir="$2"; shift 2
  mkdir -p "$dir"
  if [ "$limited" -eq 1 ]; then
    ( cd "$dir" && exec timeout -s KILL "$limit" "$@" ) > "$out" 2>&1 < /dev/null
  else
    ( cd "$dir" && exec "$@" ) > "$out" 2>&1 < /dev/null
  fi
}

# report <number> <name> <0 if the test passed> <exit status of the test>
report() {
  if [ "$3" -eq 0 ]; then
    echo "ok $1 - $2"
  else
    echo "not ok $1 - $2"
    if [ "$4" -gt 128 ]; then
      echo "#   exit status $4 (ended by signal $(($4 - 128)))"
    else
      echo "#   exit status $4"
    fi
    tail -n 40 "$out" | sed 's/^/#   /'
    fails=$((fails + 1))
  fi
}
"""


def quote(text, workspace):
    """Shell-quote text, with the workspace path replaced by "$W"."""
    if not workspace or workspace not in text:
        return shlex.quote(text)
    parts = text.split(workspace)
    return '"$W"'.join(shlex.quote(part) if part else "" for part in parts)


def properties(test):
    return {item["name"]: item["value"] for item in test.get("properties", [])}


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def inside(path, workspace):
    return path == workspace or path.startswith(workspace + "/")


def plan(tests, workspace, default_timeout=DEFAULT_TIMEOUT):
    """Return (script text, list of notes for the person reading the log)."""
    workspace = workspace.rstrip("/")
    lines = [HEADER, f'echo "1..{len(tests)}"', ""]
    notes = []
    for number, test in enumerate(tests, 1):
        name = test["name"]
        props = properties(test)
        command = test.get("command") or []
        label = shlex.quote(name)
        if props.get("DISABLED"):
            lines.append(f"echo {shlex.quote(f'ok {number} - {name} # SKIP disabled in CMake')}")
            continue
        if not command:
            lines.append(f"echo {shlex.quote(f'ok {number} - {name} # SKIP its program was not built')}")
            notes.append(f"{name}: skipped, its program was not built.")
            continue
        if not inside(command[0], workspace):
            tool = os.path.basename(command[0])
            lines.append(f"echo {shlex.quote(f'ok {number} - {name} # SKIP runs {tool} on the build machine')}")
            notes.append(f"{name}: skipped, it runs {tool}, which is not a program built for the target.")
            continue

        directory = props.get("WORKING_DIRECTORY") or os.path.dirname(command[0])
        if not inside(directory, workspace):
            directory = os.path.dirname(command[0])
        try:
            limit = int(float(props.get("TIMEOUT") or default_timeout))
        except (TypeError, ValueError):
            limit = default_timeout
        if limit <= 0:
            limit = default_timeout

        argv = " ".join(quote(part, workspace) for part in command)
        environment = [quote(item, workspace) for item in as_list(props.get("ENVIRONMENT")) if "=" in item]
        prefix = ("env " + " ".join(environment) + " ") if environment else ""
        lines.append(f"run_test {limit} {quote(directory, workspace)} {prefix}{argv}; status=$?")

        passes = as_list(props.get("PASS_REGULAR_EXPRESSION"))
        failing = as_list(props.get("FAIL_REGULAR_EXPRESSION"))
        skip_code = props.get("SKIP_RETURN_CODE")
        if passes:
            patterns = " ".join("-e " + shlex.quote(item) for item in passes)
            lines.append(f"if grep -E -q {patterns} \"$out\"; then verdict=0; else verdict=1; fi")
        else:
            lines.append("verdict=$status")
        if failing:
            patterns = " ".join("-e " + shlex.quote(item) for item in failing)
            lines.append(f"if grep -E -q {patterns} \"$out\"; then verdict=1; fi")
        if props.get("WILL_FAIL"):
            lines.append("if [ \"$verdict\" -eq 0 ]; then verdict=1; else verdict=0; fi")
        lines.append(f'if [ "$status" -eq 137 ] || [ "$status" -eq 124 ]; then verdict=1; '
                     f'echo "stopped after {limit} seconds" >> "$out"; fi')
        if skip_code is not None:
            skip_line = shlex.quote(f"ok {number} - {name} # SKIP the test reported that it does not apply")
            lines.append(f'if [ "$status" -eq {int(skip_code)} ]; then echo {skip_line}; else report {number} {label} "$verdict" "$status"; fi')
        else:
            lines.append(f'report {number} {label} "$verdict" "$status"')
        lines.append("")
    lines += ['rm -f "$out"', '[ "$fails" -eq 0 ]', ""]
    return "\n".join(lines), notes


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="output of ctest --show-only=json-v1")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv)

    with open(args.json, encoding="utf-8") as handle:
        tests = json.load(handle).get("tests", [])
    if not tests:
        print("::error title=setup-qnx::CTest lists no tests in this build directory. "
              "Was the project configured with its tests enabled?")
        return 1
    script, notes = plan(tests, os.path.abspath(args.workspace), args.timeout)
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(script)
    print(f"CTest lists {len(tests)} tests.")
    for note in notes[:20]:
        print("  " + note)
    if len(notes) > 20:
        print(f"  and {len(notes) - 20} more skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
