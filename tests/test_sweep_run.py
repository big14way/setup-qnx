"""End-to-end tests of sweep/run_port.py against local git repositories standing in for GitHub."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sweep"))
import run_port  # noqa: E402


def sh(command, cwd):
    subprocess.run(command, cwd=cwd, shell=True, check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid"))


class Helpers(unittest.TestCase):
    def test_recipes_that_move_commits_need_history(self):
        self.assertTrue(run_port.NEEDS_HISTORY.search("cd memory\ngit checkout 0f07757\n"))
        self.assertTrue(run_port.NEEDS_HISTORY.search("git -C lib reset --hard v1"))
        self.assertFalse(run_port.NEEDS_HISTORY.search("git submodule update --init\ngit apply ../x.patch"))

    def test_last_line_hides_sdp_paths(self):
        log = "configuring\n\n/home/r/qnx800/host/usr/bin/tool: bad option\n\n"
        self.assertEqual(run_port.last_line(log, ("/home/r/qnx800",)), "<QNX SDP>/host/usr/bin/tool: bad option")
        self.assertIn("withheld", run_port.last_line("/home/r/qnx800/t/x.h:3:1: error: words\n", ("/home/r/qnx800",)))

    def test_patch_and_shell_failures_are_error_lines(self):
        log = ("error: patch failed: CMakeLists.txt:12\nerror: CMakeLists.txt: patch does not apply\n"
               "x.sh: line 4: /usr/local/qnx/env/bin/activate: No such file or directory\n")
        self.assertEqual(len(run_port.first_errors(log)), 3)


class Sweep(unittest.TestCase):
    """A fake upstream with two commits and a tag on the first, and fake build files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.base = base
        lib = base / "src" / "upstream" / "lib.git"
        lib.mkdir(parents=True)
        sh("git init -q -b main . && echo 'all:; @echo built v1' > Makefile && echo one > file.txt && git add . "
           "&& git commit -q -m one && git tag v1 "
           "&& echo 'all:; @echo broken at head; exit 1' > Makefile && echo two > file.txt && git commit -q -am two", lib)
        files = base / "src" / "qnx-ports" / "build-files.git"
        (files / "ports" / "lib").mkdir(parents=True)
        (files / "ports" / "lib" / "one.patch").write_text(
            "--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-one\n+patched\n")
        sh("git init -q -b main . && git add . && git commit -q -m files", files)
        self.first = subprocess.run("git rev-parse v1", cwd=lib, shell=True, capture_output=True, text=True).stdout.strip()
        self.ports = base / "ports.json"
        self.environment = dict(os.environ, SWEEP_SOURCE_BASE=f"file://{base}/src/", SETUP_QNX_SDP="/nonexistent/sdp")

    def tearDown(self):
        self.tmp.cleanup()

    def run_port(self, commands, mode, sources=None, timeout="1"):
        sources = sources or [{"repository": "upstream/lib", "ref": "v1", "path": "lib", "submodules": False}]
        self.ports.write_text(json.dumps({"ports": [
            {"name": "lib", "kind": "upstream", "sources": sources, "commands": commands}]}))
        out = self.base / f"result-{mode}.json"
        work = self.base / f"work-{mode}"
        done = subprocess.run([sys.executable, str(ROOT / "sweep" / "run_port.py"), "lib", mode, "--ports", str(self.ports),
                               "--work", str(work), "--out", str(out), "--timeout", timeout, "--show-tail", "5"],
                              capture_output=True, text=True, env=self.environment, cwd=self.base)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(out.read_text()), done.stdout

    def test_pinned_builds_and_head_fails(self):
        commands = ["make -C lib all"]
        pinned, _ = self.run_port(commands, "pinned")
        head, printed = self.run_port(commands, "head")
        self.assertEqual((pinned["status"], pinned["sources"][0]["commit"]), ("built", self.first))
        self.assertEqual(head["status"], "failed")
        self.assertNotEqual(head["sources"][0]["commit"], self.first)
        self.assertEqual(head["sources"][0]["ref"], "main")
        self.assertIn("make: ***", head["errors"][0])
        self.assertIn("broken at head", printed)

    def test_a_patch_that_no_longer_applies_is_named(self):
        commands = ["cd lib && git apply ../build-files/ports/lib/one.patch && make all"]
        pinned, _ = self.run_port(commands, "pinned")
        head, _ = self.run_port(commands, "head")
        self.assertEqual(pinned["status"], "built")
        self.assertEqual(head["status"], "failed")
        self.assertIn("patch failed", head["errors"][0])

    def test_a_recipe_that_pins_its_own_commit_is_not_a_head_build(self):
        commands = [f"cd lib && git checkout -q {self.first[:10]} && make all"]
        head, _ = self.run_port(commands, "head")
        self.assertEqual(head["status"], "recipe-pins-commit")
        pinned, _ = self.run_port(commands, "pinned")
        self.assertEqual(pinned["status"], "built")

    def test_a_ref_that_is_a_commit_is_checked_out(self):
        sources = [{"repository": "upstream/lib", "ref": self.first, "path": "lib", "submodules": False}]
        pinned, _ = self.run_port(["make -C lib all"], "pinned", sources)
        self.assertEqual((pinned["status"], pinned["sources"][0]["commit"]), ("built", self.first))

    def test_a_source_that_cannot_be_cloned(self):
        sources = [{"repository": "upstream/gone", "ref": None, "path": "gone", "submodules": False}]
        result, _ = self.run_port(["true"], "pinned", sources)
        self.assertEqual(result["status"], "checkout-failed")

    def test_an_unhandled_expression_in_a_ref(self):
        sources = [{"repository": "upstream/lib", "ref": "${{ matrix.version.ref }}", "path": "lib", "submodules": False}]
        result, _ = self.run_port(["make -C lib all"], "pinned", sources)
        self.assertEqual(result["status"], "unsupported")

    def test_the_time_limit_stops_the_build_and_its_children(self):
        marker = self.base / "child.pid"
        commands = [f"sh -c 'echo $$ > {marker}; exec sleep 70' & sleep 300"]
        self.ports.write_text(json.dumps({"ports": [{"name": "lib", "kind": "upstream", "sources": [], "commands": commands}]}))
        out = self.base / "result-timeout.json"
        # --timeout is in minutes; patch it down by running main() directly with a fraction of one.
        code = ("import sys, run_port, argparse; "
                "real=argparse.ArgumentParser.parse_args; "
                "argparse.ArgumentParser.parse_args=lambda s,a=None: (lambda n: (setattr(n,'timeout',0.03), n)[1])(real(s,a)); "
                f"run_port.main(['lib','pinned','--ports',{str(self.ports)!r},'--work',{str(self.base / 'work-t')!r},'--out',{str(out)!r}])")
        subprocess.run([sys.executable, "-c", code], cwd=ROOT / "sweep", env=self.environment, capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(out.read_text())["status"], "timeout")
        child = int(marker.read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(child, 0)


if __name__ == "__main__":
    unittest.main()
