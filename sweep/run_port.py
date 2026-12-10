#!/usr/bin/env python3
"""Build one port from sweep/ports.json with QNX's own build files and record the result.

Two modes:
  pinned  check out each source at the ref QNX's pipeline uses (does QNX's recipe still work?)
  head    check out upstream sources at their current default branch (does upstream still build?)

In head mode only upstream sources move. qnx-ports forks and build tools (Meson) stay where QNX
pinned them.

The result file holds the status, the commits that were built and the first error lines.
It never holds anything from the QNX SDP: source excerpts are not copied, and diagnostics
that point inside the SDP are reported by file name only.

Usage: run_port.py <port> <pinned|head> [--ports sweep/ports.json] [--work DIR]
                   [--out result.json] [--timeout MINUTES] [--dry-run]
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

# Where repositories are cloned from. The tests point this at local repositories.
SOURCE_BASE = os.environ.get("SWEEP_SOURCE_BASE", "https://github.com/")
BUILD_FILES_URL = SOURCE_BASE + "qnx-ports/build-files.git"
EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
ERROR_LINE = re.compile(
    r"^(?P<where>[^\s:][^:\n]*):(?P<line>\d+)(?::\d+)?: (?:fatal )?error: (?P<what>.*)$")
OTHER_ERRORS = (
    re.compile(r"^CMake Error.*$"),
    re.compile(r"^make(?:\[\d+\])?: \*\*\* .*$"),
    re.compile(r"^.*: undefined reference to .*$"),
    re.compile(r"^ninja: build stopped: .*$"),
    re.compile(r"^(?:configure|meson\.build:\d+:\d+): (?:error|ERROR): .*$"),
    re.compile(r"^ERROR: .*$"),
    re.compile(r"^error: .*$"),                       # git apply, rustc and others
    re.compile(r"^fatal: .*$"),                       # git
    re.compile(r"^patch: \*\*\*\* .*$"),
    re.compile(r"^\d+ out of \d+ hunks? FAILED.*$"),
    re.compile(r"^.*: command not found$"),
    re.compile(r"^.*: No such file or directory$"),
)
TOOLS = ("mesonbuild/meson",)   # build tools stay at the pinned version in both modes
NEEDS_HISTORY = re.compile(r"\bgit\s+(?:-C\s+\S+\s+)?(?:checkout|reset|describe|cherry-pick|merge|revert)\b")
NOT_PUBLIC = re.compile(r"could not read Username|Repository not found|Authentication failed", re.I)
MAX_ERRORS = 5


def rewrite(command, sdp_env="$SETUP_QNX_SDP/qnxsdp-env.sh"):
    """Make a command from QNX's workflow runnable outside QNX's own runners."""
    unsupported = []

    def expression(match):
        inner = match.group(1)
        if inner.replace(" ", "") == "matrix.qnx_env":
            return "800"
        unsupported.append(inner)
        return match.group(0)

    command = EXPRESSION.sub(expression, command)
    command = re.sub(r"(?:~|\$HOME|\$\{HOME\})/qnx/?800/qnxsdp-env\.sh", sdp_env, command)
    command = re.sub(r"(?:~|\$HOME|\$\{HOME\})/qnx800/qnxsdp-env\.sh", sdp_env, command)
    return command, unsupported


def first_errors(log, sdp_dirs=()):
    """Pick the first error lines from a build log without copying SDP content."""
    found = []
    for raw in log.splitlines():
        line = raw.rstrip()
        match = ERROR_LINE.match(line)
        if match:
            where = match.group("where")
            if any(where.startswith(d) for d in sdp_dirs if d):
                line = f"<QNX SDP>/{Path(where).name}:{match.group('line')}: error: (inside the SDP, text withheld)"
            found.append(line)
        elif any(pattern.match(line) for pattern in OTHER_ERRORS):
            for directory in sdp_dirs:
                if directory:
                    line = line.replace(directory, "<QNX SDP>")
            found.append(line)
        if len(found) >= MAX_ERRORS:
            break
    return [entry[:300] for entry in found]


def last_line(log, sdp_dirs=()):
    """The last line a failed build printed, for logs with no recognisable error line."""
    for raw in reversed(log.splitlines()):
        line = raw.strip()
        if not line:
            continue
        if ERROR_LINE.match(line) and any(line.startswith(d) for d in sdp_dirs if d):
            return "(the last line is a message inside the SDP, text withheld)"
        for directory in sdp_dirs:
            if directory:
                line = line.replace(directory, "<QNX SDP>")
        return line[:300]
    return ""


def git(*args, cwd=None):
    # No prompt for a password: a repository that is not public fails at once instead of waiting.
    environment = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=environment,
                          stdin=subprocess.DEVNULL)


def checkout(source, mode, work, history=False):
    """Clone one source. Returns (ref used, commit, error).

    history=True fetches every commit (without file contents until they are needed), for recipes
    that move to another commit themselves.
    """
    url = f"{SOURCE_BASE}{source['repository']}.git"
    dest = work / source["path"]
    stays = source["repository"].startswith("qnx-ports/") or source["repository"] in TOOLS
    ref = source["ref"] if (mode == "pinned" or stays) else None
    depth = ["--filter=blob:none"] if history else ["--depth", "1"]
    args = ["clone", "--quiet", *depth]
    if source.get("submodules"):
        args += ["--recurse-submodules", "--shallow-submodules"]
    if ref:
        args += ["--branch", ref]
    done = git(*args, url, str(dest))
    if done.returncode != 0 and ref and not NOT_PUBLIC.search(done.stderr):
        # The ref may be a commit rather than a branch or tag.
        done = git("clone", "--quiet", "--filter=blob:none", url, str(dest))
        if done.returncode == 0:
            done = git("checkout", "--quiet", ref, cwd=dest)
            if done.returncode == 0 and source.get("submodules"):
                done = git("submodule", "update", "--init", "--recursive", "--depth", "1", cwd=dest)
    if done.returncode != 0:
        return ref, None, (done.stderr.strip().splitlines() or ["clone failed"])[-1][:200]
    commit = git("rev-parse", "HEAD", cwd=dest).stdout.strip()
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=dest).stdout.strip()
    return ref or branch, commit, None


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("mode", choices=["pinned", "head"])
    parser.add_argument("--ports", default=str(Path(__file__).with_name("ports.json")))
    parser.add_argument("--work", default="work")
    parser.add_argument("--out")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--dry-run", action="store_true", help="print the script that would run")
    parser.add_argument("--show-tail", type=int, default=0, metavar="LINES",
                        help="on failure, print this many last lines of the build output")
    args = parser.parse_args(argv)

    ports = {p["name"]: p for p in json.loads(Path(args.ports).read_text())["ports"]}
    if args.port not in ports:
        sys.exit(f"unknown port: {args.port}")
    port = ports[args.port]

    script_parts, unsupported = [], []
    for command in port["commands"]:
        rewritten, bad = rewrite(command)
        script_parts.append(rewritten)
        unsupported += bad
    script = "set -eo pipefail\n" + "\n".join(script_parts) + "\n"
    if args.dry_run:
        print(script)
        return 0

    result = {"port": port["name"], "mode": args.mode, "kind": port["kind"], "sources": [],
              "status": None, "seconds": 0, "errors": []}
    out = Path(args.out or f"result-{port['name']}-{args.mode}.json")

    def finish(status, errors=()):
        result["status"] = status
        result["errors"] = list(errors)
        out.write_text(json.dumps(result, indent=2) + "\n")
        print(f"{port['name']} [{args.mode}]: {status}")
        for line in result["errors"]:
            print("  " + line)
        return 0

    for source in port["sources"]:
        unsupported += EXPRESSION.findall(source["ref"] or "")
    if unsupported:
        return finish("unsupported", [f"workflow expression not handled: {u}" for u in unsupported[:MAX_ERRORS]])

    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    if not (work / "build-files").exists():
        cloned = git("clone", "--quiet", "--depth", "1", BUILD_FILES_URL, str(work / "build-files"))
        if cloned.returncode != 0:
            return finish("setup-error", ["could not clone qnx-ports/build-files"])
    result["build_files"] = git("rev-parse", "HEAD", cwd=work / "build-files").stdout.strip()

    history = bool(NEEDS_HISTORY.search(script))
    for source in port["sources"]:
        ref, commit, error = checkout(source, args.mode, work, history)
        result["sources"].append({"repository": source["repository"], "ref": ref, "commit": commit,
                                  "path": source["path"]})
        if error:
            status = "source-not-public" if NOT_PUBLIC.search(error) else "checkout-failed"
            return finish(status, [f"{source['repository']}: {error}"])

    script_path = work / ".sweep-build.sh"
    script_path.write_text(script)
    log_path = work / ".sweep-build.log"
    started = time.time()
    with open(log_path, "w") as log:
        try:
            # Its own process group, so a build stopped at the time limit takes its children with it.
            process = subprocess.Popen(["bash", str(script_path)], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, start_new_session=True)
            code = process.wait(timeout=args.timeout * 60)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            code = None
    result["seconds"] = round(time.time() - started)

    # A recipe that moves a source to a commit of its own choosing does not build upstream's head,
    # whatever was checked out for it.
    moved = []
    for source in result["sources"]:
        now = git("rev-parse", "HEAD", cwd=work / source.pop("path")).stdout.strip()
        if now and source["commit"] and now != source["commit"]:
            moved.append(f"{source['repository']}: the recipe moved it to {now[:10]}")
            source["built_commit"] = now
    if args.mode == "head" and moved and code is not None:
        return finish("recipe-pins-commit", moved)

    if code == 0:
        return finish("built")
    text = log_path.read_text(errors="replace")
    sdp_dirs = tuple(filter(None, (os.environ.get("SETUP_QNX_SDP"), os.environ.get("QNX_TARGET"),
                                   os.environ.get("QNX_HOST"))))
    if code is None:
        return finish("timeout", [f"stopped after {args.timeout} minutes"])
    errors = first_errors(text, sdp_dirs)
    if not errors:
        errors = [f"build exited with status {code}; its last line: {last_line(text, sdp_dirs) or '(no output)'}"]
    if args.show_tail:
        # For reading in the job log. Goes through the same filter as the action's build step.
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import filter_build
        tail = text.splitlines(keepends=True)[-args.show_tail:]
        # Build output comes from other people's projects: tell the runner not to act on anything
        # in it that looks like a workflow command.
        token = f"sweep-{os.getpid()}-{int(time.time())}"
        print(f"--- last lines of the build output of {port['name']} [{args.mode}] ---")
        print(f"::stop-commands::{token}")
        sys.stdout.writelines(filter_build.filtered(tail, sdp_dirs))
        print(f"\n::{token}::")
        print("---")
    return finish("failed", errors)


if __name__ == "__main__":
    sys.exit(main())
