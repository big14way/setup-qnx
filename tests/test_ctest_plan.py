"""Tests for scripts/ctest_plan.py: the generated script is run here with sh against a small tree."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import ctest_plan  # noqa: E402

WS = "/home/runner/work/lib/lib"


def test(name, command, **props):
    return {"name": name, "command": command,
            "properties": [{"name": key, "value": value} for key, value in props.items()]}


class Quote(unittest.TestCase):
    def test_workspace_paths_are_rewritten(self):
        self.assertEqual(ctest_plan.quote(WS + "/build/t", WS), '"$W"/build/t')
        self.assertEqual(ctest_plan.quote("--data=" + WS + "/data dir", WS), "--data=\"$W\"'/data dir'")

    def test_other_text_is_only_quoted(self):
        self.assertEqual(ctest_plan.quote("a b", WS), "'a b'")
        self.assertEqual(ctest_plan.quote("/usr/bin/python3", WS), "/usr/bin/python3")


class Run(unittest.TestCase):
    """Write the plan, copy a tiny 'workspace' to ./ws and run the script the way the target would."""

    def run_plan(self, tests, programs, with_timeout=True):
        with tempfile.TemporaryDirectory() as tmp:
            for relative, body in programs.items():
                path = os.path.join(tmp, "ws", relative)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as handle:
                    handle.write("#!/bin/sh\n" + body + "\n")
                os.chmod(path, 0o755)
            # A stand-in for the target's timeout command: timeout -s KILL <seconds> <command...>
            os.makedirs(os.path.join(tmp, "bin"))
            stub = os.path.join(tmp, "bin", "timeout")
            with open(stub, "w") as handle:
                handle.write("#!/bin/sh\nshift 2\nexec perl -e '$p = fork; if (!$p) { exec @ARGV[1..$#ARGV] } "
                             "$SIG{ALRM} = sub { kill 9, $p; waitpid $p, 0; exit 137 }; alarm $ARGV[0]; "
                             "waitpid $p, 0; exit(($? & 127) ? 128 + ($? & 127) : $? >> 8)' \"$@\"\n")
            os.chmod(stub, 0o755)
            path = os.path.join(tmp, "bin") + ":/usr/bin:/bin"
            if not with_timeout:
                # Only the tools the script needs, so that no timeout command is found.
                os.remove(stub)
                for tool in ("find", "sed", "sort", "tr", "tail", "mkdir", "rm", "grep", "env", "sleep", "basename"):
                    os.symlink(shutil.which(tool), os.path.join(tmp, "bin", tool))
                path = os.path.join(tmp, "bin")
            environment = dict(os.environ, PATH=path)
            script, notes = ctest_plan.plan(tests, WS)
            with open(os.path.join(tmp, "test.sh"), "w") as handle:
                handle.write(script)
            done = subprocess.run(["/bin/sh", "./test.sh"], cwd=tmp, capture_output=True, text=True, timeout=60,
                                  env=environment)
            return done.returncode, done.stdout, notes

    def test_pass_fail_and_exit_status(self):
        code, out, _ = self.run_plan(
            [test("good", [WS + "/build/good"]), test("bad", [WS + "/build/bad"])],
            {"build/good": "exit 0", "build/bad": "echo boom; exit 3"})
        self.assertIn("1..2", out)
        self.assertIn("ok 1 - good", out)
        self.assertIn("not ok 2 - bad", out)
        self.assertIn("#   boom", out)
        self.assertIn("#   exit status 3", out)

    def test_a_crash_is_reported_with_its_signal(self):
        code, out, _ = self.run_plan([test("crash", [WS + "/b/crash"])], {"b/crash": "kill -SEGV $$"})
        self.assertIn("not ok 1 - crash", out)
        self.assertIn("#   exit status 139 (ended by signal 11)", out)
        self.assertNotEqual(code, 0)

    def test_all_passing_exits_zero(self):
        code, out, _ = self.run_plan([test("good", [WS + "/build/good"])], {"build/good": "exit 0"})
        self.assertEqual(code, 0)
        self.assertNotIn("not ok", out)

    def test_working_directory_arguments_and_environment(self):
        code, out, _ = self.run_plan(
            [test("data", [WS + "/build/reader", WS + "/tests/data/in.txt", "two words"],
                  WORKING_DIRECTORY=WS + "/tests", ENVIRONMENT=["MODE=strict", "ROOT=" + WS + "/tests"])],
            {"build/reader": '[ "$(basename "$PWD")" = tests ] && [ -f "$1" ] && [ "$2" = "two words" ] '
                             '&& [ "$MODE" = strict ] && [ -d "$ROOT" ]',
             "tests/data/in.txt": ""})
        self.assertEqual(code, 0, out)

    def test_will_fail_and_regular_expressions(self):
        code, out, _ = self.run_plan(
            [test("expected-failure", [WS + "/b/fails"], WILL_FAIL=True),
             test("pass-by-output", [WS + "/b/fails"], PASS_REGULAR_EXPRESSION=["all [0-9]+ checks passed"]),
             test("fail-by-output", [WS + "/b/leaks"], FAIL_REGULAR_EXPRESSION=["LEAK"])],
            {"b/fails": "echo 'all 12 checks passed'; exit 1", "b/leaks": "echo LEAK; exit 0"})
        self.assertIn("ok 1 - expected-failure", out)
        self.assertIn("ok 2 - pass-by-output", out)
        self.assertIn("not ok 3 - fail-by-output", out)

    def test_host_tools_missing_programs_and_disabled_tests_are_skipped(self):
        code, out, notes = self.run_plan(
            [test("script", ["/usr/bin/cmake", "-P", WS + "/t.cmake"]),
             {"name": "not-built", "properties": []},
             test("off", [WS + "/b/x"], DISABLED=True),
             test("skips-itself", [WS + "/b/skip"], SKIP_RETURN_CODE=77)],
            {"b/skip": "exit 77"})
        self.assertEqual(code, 0, out)
        self.assertIn("ok 1 - script # SKIP runs cmake on the build machine", out)
        self.assertIn("ok 2 - not-built # SKIP its program was not built", out)
        self.assertIn("ok 3 - off # SKIP disabled in CMake", out)
        self.assertIn("ok 4 - skips-itself # SKIP", out)
        self.assertEqual(len(notes), 2)

    def test_a_test_that_hangs_is_stopped(self):
        code, out, _ = self.run_plan([test("hangs", [WS + "/b/hang"], TIMEOUT=1)], {"b/hang": "sleep 30"})
        self.assertIn("not ok 1 - hangs", out)
        self.assertIn("stopped after 1 seconds", out)

    def test_without_a_timeout_command_tests_still_run(self):
        code, out, _ = self.run_plan([test("good", [WS + "/b/good"]), test("bad", [WS + "/b/bad"])],
                                     {"b/good": "exit 0", "b/bad": "exit 1"}, with_timeout=False)
        self.assertIn("# the target has no timeout command", out)
        self.assertIn("ok 1 - good", out)
        self.assertIn("not ok 2 - bad", out)

    def test_shared_libraries_in_the_tree_are_found(self):
        code, out, _ = self.run_plan(
            [test("lib", [WS + "/b/uses"])],
            {"b/uses": 'case "$LD_LIBRARY_PATH" in *"/ws/b/lib:"*) exit 0 ;; *) exit 1 ;; esac',
             "b/lib/libdemo.so.1": ""})
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
