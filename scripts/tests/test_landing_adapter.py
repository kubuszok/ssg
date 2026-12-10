"""Offline adapter tests: temporary git sources and a fake SDKMAN launcher; no JVMs."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ADAPTER = Path(__file__).resolve().parents[1] / "landing-adapter.py"
SPEC = importlib.util.spec_from_file_location("adapter", ADAPTER)
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)
OLD = "a" * 40 + "-SNAPSHOT"
NEW = "b" * 40 + "-SNAPSHOT"
LLS = "d" * 40 + "-SNAPSHOT"
CONSUMER_VERSION = "0.3.0-42-gabcdef1-SNAPSHOT"

FAKE = r'''
import json, os, pathlib, subprocess, sys
assert sys.argv[1] == "--ivy-home"
root, tasks = pathlib.Path(sys.argv[3]), sys.argv[4]
target = root / "target"
target.mkdir(exist_ok=True)
with (target / "calls.jsonl").open("a") as out:
    out.write(json.dumps(sys.argv[1:]) + "\n")
config = json.loads((target / "fake-config.json").read_text())
if tasks == "shutdown":
    prior = target / "fake-server-ivy"
    if config.get("old_reports_on_stop") and prior.exists() and prior.read_text() == "/previous/local/ivy":
        for module in ("ssg-graphs-commons", "ssg-katex", "ssg-js"):
            xml = target / "out/native0.5/scala-3.9.0" / module / "test-reports/TEST-Suite.xml"
            xml.parent.mkdir(parents=True, exist_ok=True)
            xml.write_text('<testsuite tests="1" failures="0" errors="0"><testcase name="old local proof"/></testsuite>')
    (target / "fake-server-ivy").unlink(missing_ok=True)
    sys.exit(0)
server = target / "fake-server-ivy"
if server.exists():
    assert server.read_text() == sys.argv[2], "attached stale server with wrong Ivy home"
else:
    server.write_text(sys.argv[2])
if config.get("fail"):
    print("fake build failed")
    sys.exit(7)
head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
if tasks == "show ssg/version":
    print("[info] " + config["version"])
    sys.exit(0)
if tasks == "show ThisBuild / version":
    print("[info] " + config["pin"])
    sys.exit(0)
if tasks == "root/publishLocal":
    version = config["version"]
    for module in ["ssg"] + ["ssg-" + m for m in ("commons", "data-commons", "graphs-commons", "graphviz", "highlight", "js", "katex", "liquid", "md", "mermaid", "minify", "sass", "site")]:
        for suffix in ("_3", "_sjs1_3", "_native0.5_3"):
            if config.get("missing_artifact") and module == "ssg" and suffix == "_native0.5_3":
                continue
            base = pathlib.Path(config["ivy"]) / "local/com.kubuszok" / (module + suffix) / version
            (base / "ivys").mkdir(parents=True, exist_ok=True)
            (base / "jars").mkdir(exist_ok=True)
            (base / "poms").mkdir(exist_ok=True)
            (base / "ivys/ivy.xml").write_text("<ivy-module/>")
            (base / "jars/library.jar").write_bytes(b"mock jar")
            (base / "poms/library.pom").write_text(f"<project><groupId>com.kubuszok</groupId><artifactId>{module}{suffix}</artifactId><version>{version}</version></project>")
    sys.exit(0)
assert tasks == "verifyLocal", tasks
(target / "local-verification").write_text(head)
for module, total in (("ssg-graphs-commons", 126), ("ssg-katex", 496), ("ssg-js", 1066)):
    base = target / "balticporter" / module
    report = base / "report"
    report.mkdir(parents=True, exist_ok=True)
    (base / ".generated-marker").write_text("engine=" + config["pin"] + " other=recorded")
    (report / "bodies.tsv").write_text("file\tmember\toccurrence\tsource\twhy\n" + "".join(f"F.scala\tm{i}\t0\ttranslated\t\n" for i in range(total)))
    (report / "bodies-summary.txt").write_text(f"translated {total}/{total}\n")
    (report / "bodies-translations.txt").write_text("mock translations\n")
    for axis in ("jvm", "sjs1", "native0.5"):
        if config.get("missing_native") and axis == "native0.5":
            continue
        xml = target / "out" / axis / "scala-3.9.0" / module / "test-reports/TEST-Suite.xml"
        xml.parent.mkdir(parents=True, exist_ok=True)
        xml.write_text('<testsuite tests="2" failures="0" errors="0" skipped="0"><testcase name="a"/><testcase name="b"/></testsuite>')
        if config.get("bad_xml"):
            xml.write_text('<testsuite tests="2" failures="0" errors="0"><testcase name="a"><failure/></testcase><testcase name="b"/></testsuite>')
        if config.get("stale_xml"):
            os.utime(xml, (1, 1))
if config.get("mutate_source"):
    (root / "build.sbt").write_text((root / "build.sbt").read_text() + "// unexpected edit\n")
'''


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ssg adapter ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "checkout with spaces"
        self.root.mkdir()
        self.root = self.root.resolve()
        (self.root / "project").mkdir()
        (self.root / "project/plugins.sbt").write_text(
            f'libraryDependencies += "com.kubuszok" %% "{adapter.ENGINE}" % "{OLD}"\n'
            f'libraryDependencies += "com.kubuszok" %% "{adapter.FRONTEND}" % "{OLD}"\n'
            'addSbtPlugin("com.kubuszok" % "sbt-kubuszok" % "0.2.6")\n')
        (self.root / "build.sbt").write_text(
            f'  "com.kubuszok" %% "{adapter.RUNTIME}" % "{OLD}",\n' * 2 + 'val scalaVersion = "3.9.0"\n')
        (self.root / "project/Versions.scala").write_text(f'val lls = "{LLS}"\n')
        (self.root / ".gitignore").write_text("target/\n")
        (self.root / ".sdkmanrc").write_text("java=25.0.2-zulu\n")
        self.ivy = (Path(self.temp.name) / "private ivy").resolve()
        (self.root / ".jvmopts").write_text("-Xmx6G\n")
        self.fake = Path(self.temp.name) / "fake sdkman.py"
        self.fake.write_text(FAKE)
        self.git("init", "-q")
        self.git("config", "user.name", "Adapter Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.commit()
        self.configure()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.head = self.git("rev-parse", "HEAD")

    def configure(self, **changes):
        self.config = {"pin": OLD, "ivy": str(self.ivy), "version": CONSUMER_VERSION, **changes}
        (self.root / "target").mkdir(exist_ok=True)
        (self.root / "target/fake-config.json").write_text(json.dumps(self.config))

    def request(self, **changes):
        return {"schema_version": 1, "checkout": str(self.root), "head": self.head,
                "mode": "local", "ivy_home": str(self.ivy), "artifacts_dir": str(self.root / "target/evidence"),
                "dependencies": {"producer": {"head": "a" * 40, "version": OLD}, "base": {"head": "d" * 40, "version": LLS}},
                "sdkman_launcher": [sys.executable, str(self.fake)],
                "adapter_options": {"runtime_policy": "align", "dependency_nodes": {"engine": "producer", "lls": "base"}}, **changes}

    def call(self, operation, success=True, **changes):
        run = subprocess.run([sys.executable, str(ADAPTER), operation], input=json.dumps(self.request(**changes)), text=True, capture_output=True)
        self.assertEqual(run.returncode, 0 if success else 1, run.stderr)
        return json.loads(run.stdout)

    def calls(self):
        raw = [json.loads(line) for line in (self.root / "target/calls.jsonl").read_text().splitlines()]
        self.assertTrue(all(call[:2] == ["--ivy-home", str(self.ivy)] for call in raw))
        return [call[2:] for call in raw]

    def test_describe_is_dynamic_and_read_only(self):
        result = self.call("describe")
        self.assertEqual(result["pins"], {**dict.fromkeys(adapter.ENGINE_KEYS, OLD), "lls": LLS})
        self.assertEqual(result["toolchain"]["java"], "25.0.2-zulu")
        self.assertFalse(self.git("status", "--porcelain"))

    def test_version_probe_returns_normal_consumer_version_not_engine_hash(self):
        result = self.call("version", adapter_options={})
        self.assertEqual((result["head"], result["version"]), (self.head, CONSUMER_VERSION))
        self.assertNotEqual(result["version"], self.head + "-SNAPSHOT")
        self.assertEqual(self.calls(), [[str(self.root), "shutdown"], [str(self.root), "show ssg/version"], [str(self.root), "shutdown"]])

    def test_repin_moves_four_explicit_declarations_and_retries(self):
        args = {"pins": {**dict.fromkeys(adapter.ENGINE_KEYS, NEW), "lls": LLS}, "expected_pins": {**dict.fromkeys(adapter.ENGINE_KEYS, OLD), "lls": LLS}}
        result = self.call("repin", **args)
        self.assertEqual(result["changed_paths"], ["build.sbt", "project/plugins.sbt"])
        self.assertEqual(self.call("describe")["pins"], args["pins"])
        self.assertEqual(self.call("repin", **args)["pins"], args["pins"])
        self.assertIn('"0.2.6"', (self.root / "project/plugins.sbt").read_text())
        self.assertIn('"3.9.0"', (self.root / "build.sbt").read_text())

    def test_upstream_pin_has_its_own_version_and_requires_dependency_proof(self):
        upstream = "e" * 40 + "-SNAPSHOT"
        target = {**dict.fromkeys(adapter.ENGINE_KEYS, OLD), "lls": upstream}
        result = self.call("repin", pins=target, expected_pins={**dict.fromkeys(adapter.ENGINE_KEYS, OLD), "lls": LLS})
        self.assertEqual(result["changed_paths"], ["project/Versions.scala"])
        self.assertEqual(result["pins"][adapter.ENGINE], OLD)
        self.commit()
        self.call("gate", success=False)
        self.assertFalse((self.root / "target/calls.jsonl").exists())

    def test_missing_policy_mismatch_and_injection_refuse_without_writes(self):
        args = {"pins": dict.fromkeys(adapter.PIN_FILES, NEW), "expected_pins": {**dict.fromkeys(adapter.ENGINE_KEYS, OLD), "lls": LLS}}
        self.call("repin", success=False, **args, adapter_options={})
        bad = dict(args["pins"], **{adapter.RUNTIME: OLD})
        self.call("repin", success=False, **{**args, "pins": bad})
        self.call("repin", success=False, **{**args, "pins": dict.fromkeys(adapter.PIN_FILES, 'x"; bad')})
        self.call("repin", success=False, **{**args, "expected_pins": dict.fromkeys(adapter.PIN_FILES, NEW)})
        self.assertFalse(self.git("status", "--porcelain"))

    def test_ambiguous_runtime_declaration_refuses_before_other_file_edit(self):
        path = self.root / "build.sbt"
        path.write_text(path.read_text() + f'"com.kubuszok" %% "{adapter.RUNTIME}" % "{OLD}",\n')
        self.commit()
        original = (self.root / "project/plugins.sbt").read_text()
        self.call("repin", success=False, pins=dict.fromkeys(adapter.PIN_FILES, NEW), expected_pins=dict.fromkeys(adapter.PIN_FILES, OLD))
        self.assertEqual((self.root / "project/plugins.sbt").read_text(), original)

    def test_full_gate_preserves_single_argument_and_censuses_all_platforms(self):
        result = self.call("gate")
        self.assertEqual(self.calls(), [[str(self.root), "shutdown"], [str(self.root), "verifyLocal"], [str(self.root), "shutdown"]])
        self.assertEqual(result["head"], self.head)
        self.assertEqual(result["evidence"]["platforms"], ["jvm", "js", "native"])
        census = result["evidence"]["test_census"]["modules"]
        self.assertEqual(census["native0.5"]["ssg-js"]["tests"], 2)
        self.assertEqual(census["sjs1"]["ssg-js"]["suites"], 1)

    def body_rows(self):
        # Actual KaTeX report shape: 59 nodeType and two bodyNodes unoffered declarations.
        fields = [dict(file="ssg/katex/parse/ParseNode.scala", member=name, occurrence="-", source="reference",
                       why="reference-only:type-discriminator-field") for name, count in (("nodeType", 59), ("bodyNodes", 2)) for _ in range(count)]
        return fields + [dict(file="Parser.scala", member="fetch", occurrence="0", source="reference",
                              why="translator-refusal:optional-at-required-slot+strict-null-optional+optional-at-required-slot")] + [
            dict(file="Parser.scala", member=f"m{i}", occurrence="0", source="translated", why="") for i in range(434)]

    def body_census(self, rows):
        module = "ssg-katex"
        root = self.root / "target/balticporter" / module
        report = root / "report"
        report.mkdir(parents=True, exist_ok=True)
        (root / ".generated-marker").write_text("engine=" + OLD + " upstream=fixture")
        fields = ("file", "member", "occurrence", "source", "why")
        original = "\t".join(fields) + "\n" + "".join("\t".join(row[key] for key in fields) + "\n" for row in rows)
        (report / "bodies.tsv").write_text(original)
        (report / "bodies-summary.txt").write_text("translated 434/496\n")
        (report / "bodies-translations.txt").write_text("fixture translated bodies\n")
        evidence = self.root / "target/body-census-evidence"
        evidence.mkdir(exist_ok=True)
        with patch.dict(adapter.TS_TOTALS, {module: 496}, clear=True):
            result = adapter.ts_census(self.root, evidence, {adapter.ENGINE: OLD})[module]
        self.assertEqual((evidence / (module + "-bodies.tsv")).read_text(), original)
        return result

    def test_unoffered_declarations_preserve_full_row_and_reason_multiplicities(self):
        census = self.body_census(self.body_rows())
        self.assertEqual((census["total"], census["numbered"], census["unoffered"], census["translated"]), (496, 435, 61, 434))
        self.assertEqual(census["reference_reasons"], {"reference-only": 61, "translator-refusal": 1})
        self.assertEqual(census["refusals"], {"optional-at-required-slot": 1, "strict-null-optional": 1})
        self.assertEqual({row["member"]: row["count"] for row in census["unoffered_rows"]}, {"nodeType": 59, "bodyNodes": 2})
        self.assertEqual(census["translated"] + sum(census["reference_reasons"].values()), census["total"])

    def test_duplicate_numbered_occurrences_still_fail_with_unchanged_denominator(self):
        rows = self.body_rows()
        rows[-1] = dict(rows[-2])
        with self.assertRaisesRegex(ValueError, "duplicate numbered body rows"):
            self.body_census(rows)

    def test_unoffered_sentinel_cannot_hide_a_translated_body(self):
        rows = self.body_rows()
        rows[0] = {**rows[0], "source": "translated", "why": ""}
        with self.assertRaisesRegex(ValueError, "unoffered member cannot be translated"):
            self.body_census(rows)

    def test_only_numbered_occurrences_or_unoffered_sentinel_are_accepted(self):
        rows = self.body_rows()
        rows[-1] = {**rows[-1], "occurrence": "-2"}
        with self.assertRaisesRegex(ValueError, "invalid body occurrence"):
            self.body_census(rows)

    def test_failed_build_always_shuts_down_owned_server(self):
        self.configure(fail=True)
        self.call("gate", success=False)
        self.assertEqual(self.calls()[-1], [str(self.root), "shutdown"])

    def test_missing_platform_and_changed_source_never_pass(self):
        self.configure(missing_native=True)
        self.call("gate", success=False)
        self.configure(mutate_source=True)
        self.call("gate", success=False)

    def test_stale_xml_and_failure_children_never_count_as_green(self):
        self.configure(stale_xml=True)
        self.call("gate", success=False)
        self.configure(bad_xml=True)
        self.call("gate", success=False)

    def test_wrong_head_dirty_tree_jdk_and_private_ivy_fail_before_launch(self):
        self.call("gate", success=False, head="c" * 40)
        (self.root / "untracked.scala").write_text("class Sneaky")
        self.call("gate", success=False)
        (self.root / "untracked.scala").unlink()
        (self.root / ".sdkmanrc").write_text("java=22.0.2-graalce\n")
        self.commit()
        self.call("gate", success=False)
        self.assertFalse((self.root / "target/calls.jsonl").exists())

    def test_central_shadow_artifact_refuses(self):
        shadow = self.ivy / "local/com.kubuszok" / (adapter.ENGINE + "_3") / OLD
        shadow.mkdir(parents=True)
        self.call("gate", success=False, mode="central")
        self.assertFalse((self.root / "target/calls.jsonl").exists())

    def test_central_checks_separate_upstream_version(self):
        shadow = self.ivy / "local/com.kubuszok/lls_3" / LLS
        shadow.mkdir(parents=True)
        self.call("gate", success=False, mode="central")
        self.assertFalse((self.root / "target/calls.jsonl").exists())

    def test_missing_or_collapsed_dependency_mapping_never_launches(self):
        self.call("gate", success=False, adapter_options={"runtime_policy": "align"})
        self.call("gate", success=False, adapter_options={"runtime_policy": "align", "dependency_nodes": {"engine": "producer", "lls": "producer"}})
        self.assertFalse((self.root / "target/calls.jsonl").exists())

    def test_publication_uses_exact_normal_consumer_version_and_all_artifacts(self):
        self.call("publish-local", success=False, version=NEW)
        self.assertNotIn("root/publishLocal", [call[1] for call in self.calls()])
        result = self.call("publish-local", version=CONSUMER_VERSION)
        self.assertEqual(len(result["artifacts"]), 42)
        self.assertEqual(result["version"], CONSUMER_VERSION)
        self.assertTrue(all(a["version"] == CONSUMER_VERSION for a in result["artifacts"]))
        self.assertEqual([call[1] for call in self.calls()[-5:]], ["shutdown", "show ssg/version", "shutdown", "root/publishLocal", "shutdown"])

    def test_central_gate_clears_surviving_wrong_ivy_server_before_task(self):
        (self.root / "target/fake-server-ivy").write_text("/previous/local/ivy")
        self.call("gate", mode="central")
        self.assertEqual([call[1] for call in self.calls()], ["shutdown", "verifyLocal", "shutdown"])
        self.assertFalse((self.root / "target/fake-server-ivy").exists())

    def test_reports_written_by_old_server_during_pre_stop_do_not_prove_new_gate(self):
        self.configure(old_reports_on_stop=True, missing_native=True)
        (self.root / "target/fake-server-ivy").write_text("/previous/local/ivy")
        self.call("gate", success=False, mode="central")

    def test_missing_published_platform_artifact_never_passes(self):
        self.configure(missing_artifact=True)
        self.call("publish-local", success=False, version=CONSUMER_VERSION)
        self.assertEqual(self.calls()[-1][1], "shutdown")

    def test_completed_receipt_reconciles_without_republishing_and_detects_drift(self):
        result = self.call("publish-local", version=CONSUMER_VERSION)
        again = self.call("publish-local", version=CONSUMER_VERSION)
        self.assertTrue(again["reconciled"])
        self.assertEqual(sum(call[1] == "root/publishLocal" for call in self.calls()), 1)
        Path(result["artifacts"][0]["jar"]).write_bytes(b"corrupt")
        self.call("publish-local", success=False, version=CONSUMER_VERSION)
        self.assertEqual(sum(call[1] == "root/publishLocal" for call in self.calls()), 1)

    def test_owned_partial_publication_is_preserved_then_retried(self):
        self.configure(missing_artifact=True)
        self.call("publish-local", success=False, version=CONSUMER_VERSION)
        first = self.ivy / "local/com.kubuszok/ssg_3" / CONSUMER_VERSION / "jars/library.jar"
        first.write_bytes(b"partial attempt preserved")
        self.configure()
        result = self.call("publish-local", version=CONSUMER_VERSION)
        self.assertEqual(len(result["artifacts"]), 42)
        archived = list((self.ivy / "landing-archives").glob("*/ssg_3/jars/library.jar"))
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].read_bytes(), b"partial attempt preserved")
        self.assertEqual(first.read_bytes(), b"mock jar")

    def test_foreign_unmarked_version_directory_is_not_moved_or_overwritten(self):
        foreign = self.ivy / "local/com.kubuszok/ssg_3" / CONSUMER_VERSION
        foreign.mkdir(parents=True)
        (foreign / "keep").write_text("foreign")
        self.call("publish-local", success=False, version=CONSUMER_VERSION)
        self.assertEqual((foreign / "keep").read_text(), "foreign")
        self.assertNotIn("root/publishLocal", [call[1] for call in self.calls()])


if __name__ == "__main__":
    unittest.main()
