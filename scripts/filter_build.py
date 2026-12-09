#!/usr/bin/env python3
"""Pass build output through, leaving out text that comes from inside the QNX SDP.

A compiler message about a line in an SDP header quotes that line. The SDP is licensed software
and this action's logs are often public, so for those messages only the place is printed:
the file, the line and the kind of message. Everything about the project's own files is untouched.

Usage: some-build 2>&1 | filter_build.py SDP_DIR [SDP_DIR...]
"""
import re
import sys

MESSAGE = re.compile(r"^(?P<place>(?P<path>/[^:\s]+):\d+(?::\d+)?): (?P<kind>fatal error|error|warning|note): ")
EXCERPT = re.compile(r"^\s*(\d+\s*)?\|")
WITHHELD = "(text withheld: it is inside the QNX SDP)"


def filtered(lines, sdp_dirs):
    roots = tuple(root.rstrip("/") + "/" for root in sdp_dirs if root)
    hiding = False
    for line in lines:
        text = line.rstrip("\n")
        found = MESSAGE.match(text)
        if found and roots and found.group("path").startswith(roots):
            hiding = True
            yield f"{found.group('place')}: {found.group('kind')}: {WITHHELD}\n"
            continue
        if hiding and EXCERPT.match(text):
            continue
        hiding = False
        yield line


def main(argv=None):
    sdp_dirs = (argv if argv is not None else sys.argv[1:])
    for line in filtered(sys.stdin, sdp_dirs):
        sys.stdout.write(line)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
