import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import filter_build  # noqa: E402

SDP = "/home/runner/qnx800"


def run(text):
    return "".join(filter_build.filtered(text.splitlines(keepends=True), [SDP + "/target/qnx", SDP + "/host"]))


class Filter(unittest.TestCase):
    def test_a_message_inside_the_sdp_keeps_its_place_and_loses_its_text(self):
        out = run("In file included from /work/lib/a.c:3:\n"
                  f"{SDP}/target/qnx/usr/include/sys/x.h:161:26: error: #error secret words\n"
                  "  161 |    #error secret words\n"
                  "      |     ^~~~~\n"
                  "gmake: *** [a.o] Error 1\n")
        self.assertIn(f"{SDP}/target/qnx/usr/include/sys/x.h:161:26: error: (text withheld", out)
        self.assertNotIn("secret words", out)
        self.assertIn("In file included from /work/lib/a.c:3:", out)
        self.assertIn("gmake: *** [a.o] Error 1", out)

    def test_the_projects_own_messages_are_untouched(self):
        text = ("/work/lib/a.c:10:5: error: 'CLOCK_MONOTONIC' undeclared\n"
                "   10 |     clock_gettime(CLOCK_MONOTONIC, &t);\n"
                "      |                   ^~~~~~~~~~~~~~~\n")
        self.assertEqual(run(text), text)

    def test_a_note_pointing_into_the_sdp_is_withheld_too(self):
        out = run("/work/lib/a.c:10:5: error: too few arguments to function 'f'\n"
                  "   10 |     f();\n"
                  f"{SDP}/target/qnx/usr/include/f.h:40:12: note: declared here\n"
                  "   40 | extern int f(int hidden_name);\n"
                  "/work/lib/b.c:1:1: warning: unused\n")
        self.assertNotIn("hidden_name", out)
        self.assertIn("   10 |     f();", out)
        self.assertIn("/work/lib/b.c:1:1: warning: unused", out)

    def test_ordinary_output_passes_through(self):
        text = "[ 10%] Building C object a.o\n-- Configuring done\n| a table | row |\n"
        self.assertEqual(run(text), text)


if __name__ == "__main__":
    unittest.main()
