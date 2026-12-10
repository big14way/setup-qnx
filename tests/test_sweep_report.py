import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "sweep" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


report = load("report")
select_ports = load("select_ports")


def result(port, mode, status, errors=(), repository="madler/zlib", commit=None):
    commit = commit or ("0123456789abcdef" if mode == "head" else "fedcba9876543210")
    return {"port": port, "mode": mode, "status": status, "errors": list(errors), "kind": "upstream",
            "sources": [{"repository": repository, "ref": "develop", "commit": commit}], "seconds": 1}


class ReportTests(unittest.TestCase):
    def test_headline_counts_only_ports_whose_pinned_build_passed(self):
        results = [
            result("a", "pinned", "built"), result("a", "head", "failed", ["x.c:1:1: error: boom"]),
            result("b", "pinned", "built"), result("b", "head", "built"),
            result("c", "pinned", "failed", ["CMake Error at CMakeLists.txt:1"]), result("c", "head", "failed"),
            result("d", "pinned", "built", repository="qnx-ports/d"),
        ]
        summary, by_port = report.summarise(results)
        self.assertEqual(summary["comparable"], 2)
        self.assertEqual(summary["drifted"], ["a"])
        text = report.markdown(summary, by_port)
        self.assertIn("**1 of 2** builds", text)
        self.assertIn("madler/zlib@0123456789", text)
        self.assertIn("| c | failed |", text)

    def test_empty_sweep_makes_no_claim(self):
        summary, by_port = report.summarise([])
        self.assertIn("No build has both", report.markdown(summary, by_port))

    def test_load_ignores_other_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory)
            (path / "shard-0").mkdir()
            (path / "shard-0" / "result-a-pinned.json").write_text(json.dumps(result("a", "pinned", "built")))
            (path / "other.json").write_text("[1, 2]")
            (path / "broken.json").write_text("{")
            self.assertEqual(len(report.load(directory)), 1)


    def test_a_head_build_without_a_verdict_is_not_counted(self):
        results = [
            result("a", "pinned", "built"), result("a", "head", "failed", ["x.c:1:1: error: boom"]),
            result("t", "pinned", "built"), result("t", "head", "timeout", ["stopped after 45 minutes"]),
            result("r", "pinned", "built"), result("r", "head", "recipe-pins-commit", ["up/r: the recipe moved it"]),
        ]
        summary, by_port = report.summarise(results)
        self.assertEqual((summary["comparable"], summary["drifted"], summary["undecided"]), (1, ["a"], ["r", "t"]))
        self.assertIn("| t | timeout |", report.markdown(summary, by_port))


    def test_a_pinned_ref_that_is_already_head_is_not_counted(self):
        results = [
            result("a", "pinned", "built"), result("a", "head", "built"),
            result("s", "pinned", "built", commit="aaaa"), result("s", "head", "built", commit="aaaa"),
        ]
        summary, by_port = report.summarise(results)
        self.assertEqual((summary["comparable"], summary["same_commit"]), (1, ["s"]))
        self.assertIn("Not counted", report.markdown(summary, by_port))

    def test_same_commit_needs_a_verdict_on_both_sides(self):
        unsupported = {"port": "u", "status": "unsupported", "errors": ["workflow expression not handled"],
                       "kind": "upstream", "sources": []}
        results = [dict(unsupported, mode="pinned"), dict(unsupported, mode="head")]
        summary, _ = report.summarise(results)
        self.assertEqual((summary["same_commit"], summary["comparable"]), ([], 0))

    def test_first_error_skips_lines_that_do_not_stop_a_build(self):
        results = [
            result("g", "pinned", "built"),
            result("g", "head", "failed", ["chmod: cannot access './x/install_all.sh': No such file or directory",
                                          "glib-unix.c:1017:4: error: #error not supported"]),
            result("b", "pinned", "built"), result("b", "head", "built"),
        ]
        summary, by_port = report.summarise(results)
        text = report.markdown(summary, by_port)
        self.assertIn("| g | madler/zlib@0123456789 | `glib-unix.c:1017:4: error: #error not supported` |", text)
        self.assertIn("### Builds at QNX's pinned ref and at upstream head", text)
        self.assertIn("| b | madler/zlib@0123456789 |", text)

    def test_merged_file_leaves_out_build_durations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory)
            (path / "in").mkdir()
            (path / "in" / "r.json").write_text(json.dumps([result("a", "pinned", "built")]))
            report.main([str(path / "in"), "--json", str(path / "merged.json"), "--markdown", str(path / "r.md")])
            merged = json.loads((path / "merged.json").read_text())
            self.assertNotIn("seconds", merged["results"][0])


class SelectTests(unittest.TestCase):
    PORTS = [
        {"name": "b", "sources": [{"repository": "qnx-ports/b", "ref": "qnx"}]},
        {"name": "a", "sources": [{"repository": "up/a", "ref": "v1"}]},
        {"name": "c", "sources": []},
        {"name": "d", "sources": [{"repository": "qnx-ports/d", "ref": None}, {"repository": "up/d", "ref": "v2"}]},
        {"name": "e", "sources": [{"repository": "mesonbuild/meson", "ref": "1.7.0"}]},
        {"name": "f", "sources": [{"repository": "up/f", "ref": None}]},
    ]

    def test_shards_cover_every_port_once(self):
        seen = [pair for shard in range(3) for pair in select_ports.pairs(self.PORTS, shard, 3)]
        self.assertEqual(sorted(seen), [("a", "head"), ("a", "pinned"), ("b", "pinned"), ("c", "pinned"),
                                        ("d", "head"), ("d", "pinned"), ("e", "pinned"), ("f", "pinned")])

    def test_only(self):
        self.assertEqual(select_ports.pairs(self.PORTS, 0, 3, only=("b",)), [("b", "pinned")])


if __name__ == "__main__":
    unittest.main()
