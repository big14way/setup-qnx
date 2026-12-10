#!/usr/bin/env python3
"""Build sweep/ports.json from the workflows in qnx-ports/build-files.

Each workflow there checks out one or more source repositories and runs QNX's own
build command for that port. This script reads those workflows and writes, per port:
which repositories it builds from, at which ref, with which command, and whether the
source is the upstream project or a qnx-ports fork.

Usage: gen_ports.py <path to a clone of qnx-ports/build-files> [output.json]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

BUILD_FILES = "qnx-ports/build-files"
# Workflows that are infrastructure, not a port.
SKIP = {"sdp-build-env", "codeql"}


def steps_of(job):
    return [s for s in (job.get("steps") or []) if isinstance(s, dict)]


def step_is_off(step):
    """True for a step whose `if:` is written to never run (QNX disables some steps with `false && ...`)."""
    condition = str(step.get("if", "")).replace("${{", "").replace("}}", "").strip()
    return condition.startswith("false")


def read_job(job):
    """Sources, build commands and SDP versions of one job, or None if it does not build a port."""
    sources, commands, sdp = [], [], set()
    matrix = ((job.get("strategy") or {}).get("matrix") or {})
    for value in matrix.get("qnx_env", []) or []:
        sdp.add(str(value))
    for step in steps_of(job):
        if step_is_off(step):
            continue
        uses = str(step.get("uses", ""))
        if uses.startswith("actions/checkout"):
            with_ = step.get("with") or {}
            repo = with_.get("repository")
            if repo and repo != BUILD_FILES and "${{" not in str(repo):
                sources.append({
                    "repository": str(repo),
                    "ref": None if with_.get("ref") is None else str(with_.get("ref")),
                    "path": str(with_.get("path") or repo.split("/")[-1]),
                    "submodules": bool(with_.get("submodules")),
                })
        run = step.get("run")
        if isinstance(run, str) and "make" in run and "build-files/ports" in run:
            commands.append(run.strip())
    if not commands:
        return None
    text = "\n".join(commands)
    if not sdp and "qnx/710" in text and "800" not in text:
        sdp.add("710")
    elif "800" in text or not sdp:
        sdp.add("800")
    return {"sources": sources, "commands": commands, "sdp": sorted(sdp)}


def read_workflow(path):
    """One entry per job that builds a port. A workflow's jobs are separate builds with their own sources."""
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
    except yaml.YAMLError as err:
        return None, f"yaml error: {err.__class__.__name__}"
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return None, "no jobs"
    jobs = []
    for job_id, job in doc["jobs"].items():
        info = read_job(job) if isinstance(job, dict) else None
        if info:
            info["job"] = str(job_id)
            jobs.append(info)
    if not jobs:
        return None, "no build command"
    return jobs, None


def port_dir(commands):
    for command in commands:
        found = re.search(r"build-files/ports/([A-Za-z0-9_.+-]+)", command)
        if found:
            return found.group(1)
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("ports.json")
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    ports, skipped = [], []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        name = path.stem
        if name.lower() in SKIP:
            continue
        jobs, why = read_workflow(path)
        if jobs is None:
            skipped.append({"workflow": path.name, "reason": why})
            continue
        jobs = [info for info in jobs if "800" in info["sdp"]]
        if not jobs:
            skipped.append({"workflow": path.name, "reason": "does not build for QNX 8.0"})
            continue
        for info in jobs:
            sources = info["sources"]
            upstream = [s for s in sources if not s["repository"].startswith("qnx-ports/")]
            forks = [s for s in sources if s["repository"].startswith("qnx-ports/")]
            if not sources:
                kind = "no-source"          # the port's Makefile fetches the source itself
            elif upstream and not forks:
                kind = "upstream"           # builds the upstream project directly
            elif forks and not upstream:
                kind = "fork"               # builds only from a qnx-ports fork
            else:
                kind = "mixed"
            ports.append({
                # A workflow with several build jobs gives several entries: name.job
                "name": name if len(jobs) == 1 else f"{name}.{info['job']}",
                "workflow": path.name,
                "job": info["job"],
                "port_dir": port_dir(info["commands"]),
                "kind": kind,
                "sources": sources,
                "commands": info["commands"],
            })
    counts = {}
    for port in ports:
        counts[port["kind"]] = counts.get(port["kind"], 0) + 1
    out.write_text(json.dumps({
        "generated_from": f"https://github.com/{BUILD_FILES}/tree/{commit}",
        "counts": counts,
        "workflows": len({port["workflow"] for port in ports}),
        "ports": ports,
        "skipped": skipped,
    }, indent=2) + "\n")
    print(f"{len(ports)} builds from {len({p['workflow'] for p in ports})} workflows -> {out}  {counts}  skipped {len(skipped)}")


if __name__ == "__main__":
    main()
