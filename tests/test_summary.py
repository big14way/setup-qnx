import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("summary", ROOT / "scripts" / "summary.py")
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)

GTEST_PASS = """[==========] Running 3 tests from 1 test suite.
[ RUN      ] Math.Adds
[       OK ] Math.Adds (0 ms)
[==========] 3 tests from 1 test suite ran. (1 ms total)
[  PASSED  ] 3 tests.
"""

GTEST_FAIL = """[==========] Running 4 tests from 2 test suites.
[  FAILED  ] Net.Connects (12 ms)
[==========] 4 tests from 2 test suites ran. (20 ms total)
[  PASSED  ] 2 tests.
[  SKIPPED ] 1 test, listed below:
[  SKIPPED ] Net.Ipv6
[  FAILED  ] 1 test, listed below:
[  FAILED  ] Net.Connects

 1 FAILED TEST
"""

CTEST_FAIL = """      Start 1: parse
1/3 Test #1: parse ............................   Passed    0.01 sec
2/3 Test #2: print ............................***Failed    0.02 sec
3/3 Test #3: misc .............................   Passed    0.01 sec

67% tests passed, 1 tests failed out of 3

The following tests FAILED:
\t  2 - print (Failed)
"""

TAP = """1..4
ok 1 - opens
not ok 2 - reads back
ok 3 - closes # SKIP no device
not ok 4 - flaky # TODO known
"""

UNITY = """tests/parse_examples.c:120:file_test1_should_be_parsed_and_printed:PASS
tests/parse_examples.c:131:file_test2_should_be_parsed_and_printed:FAIL: Expected 1 Was 0

-----------------------
2 Tests 1 Failures 0 Ignored
FAIL
"""


class ParseTests(unittest.TestCase):
    def test_gtest_pass(self):
        result = summary.parse(GTEST_PASS)
        self.assertEqual((result["format"], result["total"], result["passed"], result["failed"]),
                         ("GoogleTest", 3, 3, 0))

    def test_gtest_fail_names_the_test(self):
        result = summary.parse(GTEST_FAIL)
        self.assertEqual((result["total"], result["passed"], result["failed"], result["skipped"]), (4, 2, 1, 1))
        self.assertEqual(result["failures"], ["Net.Connects"])

    def test_ctest(self):
        result = summary.parse(CTEST_FAIL)
        self.assertEqual((result["format"], result["total"], result["passed"], result["failed"]), ("CTest", 3, 2, 1))
        self.assertEqual(result["failures"], ["print"])

    def test_tap_skip_and_todo(self):
        result = summary.parse(TAP)
        self.assertEqual((result["format"], result["total"], result["passed"], result["failed"], result["skipped"]),
                         ("TAP", 4, 2, 1, 1))
        self.assertEqual(result["failures"], ["reads back"])

    def test_unity(self):
        result = summary.parse(UNITY)
        self.assertEqual((result["format"], result["total"], result["passed"], result["failed"]), ("Unity", 2, 1, 1))
        self.assertEqual(result["failures"], ["file_test2_should_be_parsed_and_printed"])

    def test_check_and_expat_summary_lines(self):
        result = summary.parse("Running suite(s): basic\n100%: Checks: 12, Failures: 0, Errors: 0\n")
        self.assertEqual((result["format"], result["total"], result["failed"]), ("Check", 12, 0))
        result = summary.parse("Expat version: expat_2.7.3\n100%: Checks: 345, Failed: 0\n")
        self.assertEqual((result["total"], result["passed"]), (345, 345))
        result = summary.parse("83%: Checks: 6, Failures: 1, Errors: 0\n"
                               "check_x.c:20:F:Core:test_wrap:0: Assertion 'a == b' failed\n")
        self.assertEqual((result["failed"], result["failures"]), (1, ["test_wrap"]))

    def test_unknown_output(self):
        self.assertIsNone(summary.parse("hello\nworld\n"))

    def test_ansi_is_stripped(self):
        self.assertEqual(summary.clean("\x1b[32mok\x1b[0m 1 - a\r\n"), "ok 1 - a\n")


class AnnotationTests(unittest.TestCase):
    TARGET = "QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64"

    def test_pass_is_a_notice_with_counts(self):
        result = summary.parse("ok 1 - a\nok 2 - b # SKIP no tty\n1..2\n")
        self.assertEqual(summary.annotation(result, 0, self.TARGET, True),
                         "::notice title=Tests on QNX 8.0.0::1 passed, 0 failed, 1 skipped of 2 (TAP)")

    def test_failure_is_an_error_that_names_the_tests(self):
        result = summary.parse("ok 1 - a\nnot ok 2 - reads back\n1..2\n")
        self.assertEqual(summary.annotation(result, 1, self.TARGET, False),
                         "::error title=Tests failed on QNX 8.0.0::1 passed, 1 failed of 2 (TAP). Failed: reads back")

    def test_uncounted_output_reports_the_exit_status(self):
        self.assertEqual(summary.annotation(None, 3, "", False),
                         "::error title=Tests failed on QNX::the test command exited with status 3")

    def test_percent_and_newlines_cannot_break_out_of_the_annotation(self):
        result = {"format": "TAP", "total": 1, "passed": 0, "failed": 1, "skipped": 0, "failures": ["100%\n::warning::x"]}
        line = summary.annotation(result, 1, self.TARGET, False)
        self.assertNotIn("\n", line)
        self.assertIn("100%25%0A::warning::x", line)


class RunTests(unittest.TestCase):
    def run_main(self, text, code):
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp, "test.log")
            log.write_text(text)
            out, outputs = pathlib.Path(tmp, "summary.md"), pathlib.Path(tmp, "outputs")
            status = summary.main(["--log", str(log), "--exit-code", str(code), "--target", "QNX qemu 8.0.0",
                                   "--accel", "kvm", "--summary", str(out), "--outputs", str(outputs)])
            return status, out.read_text(), outputs.read_text()

    def test_pass(self):
        status, markdown, outputs = self.run_main(GTEST_PASS, 0)
        self.assertEqual(status, 0)
        self.assertIn("✅", markdown)
        self.assertIn("| 3 | 3 | 0 | 0 | GoogleTest |", markdown)
        self.assertIn("result=pass", outputs)

    def test_fail_shows_name_and_tail(self):
        status, markdown, outputs = self.run_main(GTEST_FAIL, 1)
        self.assertEqual(status, 1)
        self.assertIn("`Net.Connects`", markdown)
        self.assertIn("Last lines of output", markdown)
        self.assertIn("failed=1", outputs)

    def test_nonzero_exit_with_all_passing_is_a_failure(self):
        status, markdown, _ = self.run_main(GTEST_PASS, 3)
        self.assertEqual(status, 1)
        self.assertIn("exited with status 3", markdown)

    def test_unknown_format_uses_exit_code(self):
        self.assertEqual(self.run_main("all good\n", 0)[0], 0)
        status, markdown, outputs = self.run_main("segfault\n", 139)
        self.assertEqual(status, 1)
        self.assertIn("status 139", markdown)
        self.assertIn("total=\n", outputs)

    def test_missing_log(self):
        status = summary.main(["--log", "/nonexistent/log", "--exit-code", "1", "--summary", "/dev/null"])
        self.assertEqual(status, 1)

    def test_timeout_is_stated(self):
        _, markdown, _ = self.run_main("partial\n", 124)
        self.assertIn("time limit", markdown)


if __name__ == "__main__":
    unittest.main()
