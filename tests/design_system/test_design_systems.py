"""Deterministic tests for the five MedOrqis design systems and gates."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "gates"))

from design_system.compiler import emit_css, load_system  # noqa: E402
from _core.contrast import REF, contrast_ratio, hex_to_rgb, system_tokens  # noqa: E402


class TestDesignSystems(unittest.TestCase):
    def test_five_unique_systems(self):
        systems = [load_system(p) for p in sorted((ROOT / "design_system/systems").glob("*.json"))]
        self.assertEqual([s["id"] for s in systems], ["asepsis", "atlas", "cobalt", "meridian", "serein", "triage", "vitals"])
        self.assertEqual(len({s["signature"]["motif"] for s in systems}), 7)
        self.assertEqual(len({s["name"] for s in systems}), 7)

    def test_compiler_is_reproducible_and_logical(self):
        for src in sorted((ROOT / "design_system/systems").glob("*.json")):
            css = emit_css(load_system(src))
            self.assertIn("--md-sys-canvas", css)
            self.assertNotIn("margin-left:", css)
            self.assertNotIn("padding-right:", css)

    def test_every_declared_contrast_pair_meets_threshold(self):
        for src in sorted((ROOT / "design_system/systems").glob("*.json")):
            system = load_system(src)
            _, semantics = system_tokens(system)
            for pair in system["contrastPairs"]:
                minimum = 7.0 if pair["tier"] == "text" else 4.5
                for theme in pair["themes"]:
                    ratio = contrast_ratio(
                        hex_to_rgb(semantics[theme][pair["bg"]]),
                        hex_to_rgb(semantics[theme][pair["fg"]]),
                    )
                    self.assertGreaterEqual(
                        ratio, minimum,
                        f"{system['id']} {pair['name']} [{theme}]: {ratio:.2f} < {minimum}",
                    )

    def test_generated_css_matches_compiler(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "design_system/compiler.py"), "--check"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_all_seventeen_gates_pass(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "gates/run_all_gates.py"), "--json"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[:1000] + proc.stderr[:1000])
        evidence = json.loads(proc.stdout)
        self.assertEqual(evidence["summary"]["gates"], 17)
        self.assertEqual(evidence["summary"]["failed"], 0)

    def test_cli_design_commands(self):
        cli = ROOT / "bin/medorqis.js"
        source = cli.read_text(encoding="utf-8")
        for command in ("design:compile", "design:verify", "design:gates"):
            self.assertIn(f"case '{command}'", source)
        proc = subprocess.run(
            ["node", str(cli), "design:verify"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)

    def test_showcase_surfaces_are_safe(self):
        showcase = ROOT / "examples/golden-showcase"
        for name in ("index.html", "ar.html", "tokens.html"):
            page = showcase / name
            self.assertTrue(page.is_file(), f"missing showcase page: {name}")
            text = page.read_text(encoding="utf-8")
            self.assertIn("<html", text)
            self.assertIn('lang=', text)
            self.assertNotIn(".innerHTML", text)
        registry = (showcase / "tokens.html").read_text(encoding="utf-8")
        self.assertIn("replaceChildren", registry)
        self.assertIn("createElement", registry)

    def test_signature_tokens_are_emitted(self):
        """Signature motifs must only reference tokens the compiler emits."""
        sources = sorted((ROOT / "design_system/systems").glob("*.json"))
        for src in sources:
            system = load_system(src)
            css = (ROOT / "design_system/generated" / f"{src.stem}.css").read_text(encoding="utf-8")
            for prop, value in system["signature"]["css"].items():
                for ref in re.findall(r"var\((--[a-z0-9-]+)", value):
                    self.assertIn(ref, css, f"{src.name}: {prop} uses undeclared {ref}")

    def test_junit_evidence_is_well_formed(self):
        """Gate evidence must be consumable by CI as JUnit XML."""
        import xml.etree.ElementTree as ET
        junit = ROOT / "gates/evidence/junit.xml"
        if not junit.exists():
            subprocess.run(
                [sys.executable, str(ROOT / "gates/run_all_gates.py")],
                cwd=ROOT, check=True, capture_output=True,
            )
        root = ET.parse(junit).getroot()
        self.assertEqual(root.tag, "testsuites")
        self.assertEqual(int(root.attrib["tests"]), 17)
        self.assertEqual(int(root.attrib["failures"]), 0)
        self.assertEqual(len(root.findall("testsuite")), 17)

    def test_browser_token_resolver_matches_compiler(self):
        """Regression: the token registry previously resolved DTCG refs to 'undefined'."""
        registry = (ROOT / "examples/golden-showcase/tokens.html").read_text(encoding="utf-8")
        self.assertIn("token && typeof token === 'object' ? token.$value : token", registry)
        self.assertIn("async function load(id)", registry)  # page performs a render pass
        for src in sorted((ROOT / "design_system/systems").glob("*.json")):
            system = load_system(src)
            flat, semantics = system_tokens(system)
            for theme in ("light", "dark"):
                for name, token in system["tokens"]["semantic"][theme].items():
                    raw = str(token.get("$value", token.get("value")))
                    match = REF.fullmatch(raw)
                    self.assertIsNotNone(match, f"{src.name}:{theme}:{name}")
                    self.assertIn(match.group(1), flat)

    def test_fsm_graph_properties(self):
        spec = json.loads((ROOT / "design_system/fsm/component-states.json").read_text(encoding="utf-8"))
        for machine in spec["machines"]:
            states = machine["states"]
            for name, definition in states.items():
                for event, target in definition.get("on", {}).items():
                    self.assertIn(target, states, f"{machine['name']}:{name}:{event}")
                if definition.get("isAsync"):
                    self.assertIs(definition.get("allowClick"), False)
                    self.assertGreaterEqual(len(definition["on"]), 2)


if __name__ == "__main__":
    unittest.main()
