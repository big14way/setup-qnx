#!/usr/bin/env python3
"""Print the "port mode" pairs one shard of the sweep builds, one pair per line.

Every build is run as QNX's pipeline runs it, at the refs it pins. Builds that pin an upstream
source (not a qnx-ports fork, not a build tool) to a ref are also run with that source at its
current default branch.

Usage: select_ports.py <shard> <shards> [--only name,name] [--ports sweep/ports.json]
"""
import argparse
import json
from pathlib import Path


# Build tools that QNX's jobs check out next to the library. They stay at the pinned version in
# both modes: the sweep is about the libraries, not about the tool that builds them.
TOOLS = ("mesonbuild/meson",)


def moves_at_head(source):
    """True for a source the head build checks out somewhere else than the pinned build does."""
    return (not source["repository"].startswith("qnx-ports/") and source["repository"] not in TOOLS
            and source.get("ref") is not None)


def pairs(ports, shard, shards, only=()):
    chosen = []
    wanted = [port for port in sorted(ports, key=lambda p: p["name"].lower())
              if not only or port["name"] in only]
    for index, port in enumerate(wanted):
        if index % shards != shard:
            continue
        chosen.append((port["name"], "pinned"))
        if any(moves_at_head(s) for s in port["sources"]):
            chosen.append((port["name"], "head"))
    return chosen


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("shard", type=int)
    parser.add_argument("shards", type=int)
    parser.add_argument("--only", default="")
    parser.add_argument("--ports", default=str(Path(__file__).with_name("ports.json")))
    args = parser.parse_args(argv)
    ports = json.loads(Path(args.ports).read_text())["ports"]
    only = tuple(name for name in args.only.split(",") if name)
    for name, mode in pairs(ports, args.shard, args.shards, only):
        print(name, mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
