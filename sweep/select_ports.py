#!/usr/bin/env python3
"""Print the "port mode" pairs one shard of the sweep builds, one pair per line.

Every port is built at the ref QNX's pipeline pins. Ports with at least one source that is not a
qnx-ports fork are also built at that source's current default branch.

Usage: select_ports.py <shard> <shards> [--only name,name] [--ports sweep/ports.json]
"""
import argparse
import json
from pathlib import Path


def pairs(ports, shard, shards, only=()):
    chosen = []
    for index, port in enumerate(sorted(ports, key=lambda p: p["name"].lower())):
        if only:
            if port["name"] not in only:
                continue
        elif index % shards != shard:
            continue
        if not port["sources"]:
            continue
        chosen.append((port["name"], "pinned"))
        if any(not s["repository"].startswith("qnx-ports/") for s in port["sources"]):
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
    if only and args.shard != 0:
        return 0
    for name, mode in pairs(ports, args.shard, args.shards, only):
        print(name, mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
