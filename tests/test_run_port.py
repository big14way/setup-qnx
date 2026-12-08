import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("run_port", ROOT / "sweep" / "run_port.py")
run_port = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_port)


class RewriteTests(unittest.TestCase):
    def test_matrix_and_sdp_path(self):
        command = ('if [[ "${{ matrix.qnx_env }}" == "800" ]]; then\n  source ~/qnx/800/qnxsdp-env.sh\n'
                   'else\n  source ~/qnx/710/qnxsdp-env.sh\nfi\nmake -C build-files/ports/zlib install')
        rewritten, unsupported = run_port.rewrite(command)
        self.assertEqual(unsupported, [])
        self.assertIn('if [[ "800" == "800" ]]', rewritten)
        self.assertIn("source $SETUP_QNX_SDP/qnxsdp-env.sh", rewritten)
        self.assertIn("~/qnx/710/qnxsdp-env.sh", rewritten)

    def test_unknown_expression_is_reported(self):
        _, unsupported = run_port.rewrite("echo ${{ secrets.TOKEN }} ${{matrix.qnx_env}}")
        self.assertEqual(unsupported, ["secrets.TOKEN"])

    def test_every_port_in_the_list_can_be_rewritten_or_is_flagged(self):
        ports = json.loads((ROOT / "sweep" / "ports.json").read_text())["ports"]
        self.assertGreater(len(ports), 100)
        for port in ports:
            for command in port["commands"]:
                rewritten, unsupported = run_port.rewrite(command)
                if not unsupported:
                    self.assertNotIn("${{", rewritten, port["name"])


class ErrorTests(unittest.TestCase):
    def test_compiler_error(self):
        log = "cc1: note: x\nsrc/net.c:41:10: fatal error: sys/epoll.h: No such file or directory\n   41 | #include <sys/epoll.h>\n"
        self.assertEqual(run_port.first_errors(log),
                         ["src/net.c:41:10: fatal error: sys/epoll.h: No such file or directory"])

    def test_source_excerpts_are_not_copied(self):
        log = "a.c:3:1: error: unknown type name 'foo'\n    3 | foo bar;\n      | ^~~\n"
        self.assertEqual(len(run_port.first_errors(log)), 1)

    def test_errors_inside_the_sdp_are_withheld(self):
        log = "/home/r/qnx800/target/qnx/usr/include/sys/x.h:12:3: error: conflicting types for 'y'\n"
        errors = run_port.first_errors(log, sdp_dirs=("/home/r/qnx800",))
        self.assertEqual(errors, ["<QNX SDP>/x.h:12: error: (inside the SDP, text withheld)"])

    def test_make_and_linker_lines(self):
        log = ("ld: t.o: undefined reference to `epoll_create1'\n"
               "make[2]: *** [Makefile:10: all] Error 1\nCMake Error at CMakeLists.txt:5 (find_package):\n")
        self.assertEqual(len(run_port.first_errors(log)), 3)

    def test_at_most_five(self):
        log = "\n".join(f"a.c:{n}:1: error: e{n}" for n in range(1, 20))
        self.assertEqual(len(run_port.first_errors(log)), 5)


if __name__ == "__main__":
    unittest.main()
