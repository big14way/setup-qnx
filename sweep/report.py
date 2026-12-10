#!/usr/bin/env python3
"""Merge the sweep's result files into one JSON file and a Markdown report.

The headline counts only ports whose pinned build passed in the same sweep: if QNX's own pinned
recipe does not build here, a failure at upstream head says nothing about upstream.

Usage: report.py <results dir> [--json merged.json] [--markdown report.md]
"""
import argparse
import json
from collections import Counter
from pathlib import Path


def load(directory):
    results = []
    for path in sorted(Path(directory).rglob("*.json")):
        try:
            data = json.loads(path.read_text())
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            data = data["results"]  # a merged file written by an earlier report
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and {"port", "mode", "status"} <= item.keys():
                results.append(item)
    return results


def summarise(results):
    by_port = {}
    for result in results:
        by_port.setdefault(result["port"], {})[result["mode"]] = result
    # Comparable: QNX's pinned build passed here, and the head build ran to a verdict of its own.
    # A head build that timed out, could not be checked out or was moved back by the recipe says
    # nothing either way, so it is listed separately and left out of the count.
    def commits(result):
        return [source.get("commit") for source in result.get("sources", [])]

    # The same commits in both runs: the ref QNX pins is where upstream's default branch is today.
    same = sorted(name for name, modes in by_port.items()
                  if "pinned" in modes and "head" in modes and commits(modes["pinned"]) == commits(modes["head"])
                  and all(commits(modes["head"])))
    comparable = {name: modes for name, modes in by_port.items()
                  if modes.get("pinned", {}).get("status") == "built"
                  and modes.get("head", {}).get("status") in ("built", "failed") and name not in same}
    drifted = {name: modes["head"] for name, modes in comparable.items() if modes["head"]["status"] == "failed"}
    undecided = sorted(name for name, modes in by_port.items()
                       if modes.get("pinned", {}).get("status") == "built" and "head" in modes
                       and name not in comparable and name not in same)
    return {
        "ports": len(by_port),
        "pinned": dict(Counter(m["pinned"]["status"] for m in by_port.values() if "pinned" in m)),
        "head": dict(Counter(m["head"]["status"] for m in by_port.values() if "head" in m)),
        "comparable": len(comparable),
        "drifted": sorted(drifted),
        "undecided": undecided,
        "same_commit": same,
    }, by_port


def short(commit):
    return (commit or "")[:10]


def markdown(summary, by_port):
    lines = ["## Upstream sweep", ""]
    if summary["comparable"]:
        lines.append(f"**{len(summary['drifted'])} of {summary['comparable']}** builds that pass at the ref QNX pins "
                     "no longer pass from their upstream default branch.")
    else:
        lines.append("No build has both a passing pinned run and an upstream-head run in this sweep yet.")
    lines += ["", f"Builds in this sweep: {summary['ports']} (one per build job in QNX's port workflows).", "",
              "| Build | " + " | ".join(sorted(set(summary["pinned"]) | set(summary["head"]))) + " |",
              "|---|" + "---|" * len(set(summary["pinned"]) | set(summary["head"]))]
    statuses = sorted(set(summary["pinned"]) | set(summary["head"]))
    for mode in ("pinned", "head"):
        lines.append(f"| {mode} | " + " | ".join(str(summary[mode].get(s, 0)) for s in statuses) + " |")
    if summary["drifted"]:
        lines += ["", "### Builds at QNX's pinned ref, fails at upstream head", "",
                  "| Port | Upstream commit | First error |", "|---|---|---|"]
        for name in summary["drifted"]:
            head = by_port[name]["head"]
            moved = [s for s in head["sources"] if not s["repository"].startswith("qnx-ports/")]
            where = ", ".join(f"{s['repository']}@{short(s['commit'])}" for s in moved) or "-"
            error = (head["errors"][0] if head["errors"] else head["status"]).replace("|", "\\|")[:160]
            lines.append(f"| {name} | {where} | `{error}` |")
    if summary.get("same_commit"):
        lines += ["", "Not counted, because the ref QNX pins is the commit upstream's default branch is at today: "
                  + ", ".join(summary["same_commit"]) + "."]
    if summary.get("undecided"):
        lines += ["", "### Builds at QNX's pinned ref, no verdict at upstream head", "",
                  "| Port | Head status | Detail |", "|---|---|---|"]
        for name in summary["undecided"]:
            head = by_port[name]["head"]
            detail = (head["errors"][0] if head["errors"] else "").replace("|", "\\|")
            lines.append(f"| {name} | {head['status']} | `{detail}` |")
    other = sorted(name for name, modes in by_port.items()
                   if modes.get("pinned", {}).get("status") not in (None, "built"))
    if other:
        lines += ["", "### Did not build at QNX's pinned ref on this runner", "",
                  "These say nothing about upstream; the recipe or this runner's host tools need a look.", "",
                  "| Port | Status | First error |", "|---|---|---|"]
        for name in other:
            pinned = by_port[name]["pinned"]
            error = (pinned["errors"][0] if pinned["errors"] else "").replace("|", "\\|")
            lines.append(f"| {name} | {pinned['status']} | `{error}` |")
    lines += ["", "### Every port", "", "| Port | Source | Pinned ref | Upstream head |", "|---|---|---|---|"]
    for name in sorted(by_port, key=str.lower):
        modes = by_port[name]
        kind = next(iter(modes.values())).get("kind", "")
        lines.append(f"| {name} | {kind} | {modes.get('pinned', {}).get('status', '-')} "
                     f"| {modes.get('head', {}).get('status', '-')} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    args = parser.parse_args(argv)
    results = load(args.directory)
    summary, by_port = summarise(results)
    text = markdown(summary, by_port)
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "results": results}, indent=2) + "\n")
    if args.markdown:
        with open(args.markdown, "a") as handle:
            handle.write(text)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
