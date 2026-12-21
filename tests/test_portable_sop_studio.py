"""Regression tests for Folder-to-SOP Studio source and packaging invariants."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sop_studio.py"
WORKFLOW = ROOT / ".github" / "workflows" / "build-sop-studio.yml"


class PortableSOPStudioTests(unittest.TestCase):
    def test_application_source_compiles(self):
        source = SOURCE.read_text(encoding="utf-8")
        ast.parse(source, filename=str(SOURCE))

    def test_shutdown_method_is_real_python_not_escaped_text(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertRegex(
            source,
            r"(?m)^    def destroy\(self\):\n        stop_local_ai\(\)\n        super\(\)\.destroy\(\)$",
        )
        self.assertNotIn(r"def destroy(self):\n", source)

    def test_ollama_dependency_removed_from_sop_studio(self):
        source = SOURCE.read_text(encoding="utf-8").lower()
        self.assertNotIn("ollama_available", source)
        self.assertNotIn("localhost:11434", source)
        self.assertIn("llama-server.exe", source)
        self.assertIn("mmproj", source)

    def test_inventory_is_preserved_in_each_scan_checkpoint(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('"inventory":manifest.get("inventory",[])', source)

    def test_finalization_is_incremental_and_resumable_per_subject(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('subject_summaries.json', source)
        self.assertIn('call_model(prompt,timeout=240)', source)
        self.assertIn('FINALIZE SKIP saved subject', source)
        self.assertIn('retaining source analyses', source)

    def test_pdf_pages_are_loaded_inside_open_document_context(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('with fitz.open(str(path)) as pdf:', source)
        self.assertIn('page = pdf.load_page(i)', source)
        self.assertIn('page_count = pdf.page_count', source)

    def test_sop_template_has_fixed_sections_and_structured_ai_contract(self):
        source = SOURCE.read_text(encoding="utf-8")
        for field in ("purpose", "scope", "prerequisites", "roles", "systems",
                      "procedure", "decisions", "outputs", "escalation", "records",
                      "controls", "related", "gaps"):
            self.assertIn(f'("{field}",', source)
        self.assertIn("PRE-DESIGNED SOP TEMPLATE", source)
        self.assertIn("parse_subject_sop(summary[\"summary\"])", source)
        self.assertIn("pre,.editable", source)

    def test_packaging_workflow_bundles_models_and_runtime(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("llama-server.exe", workflow)
        self.assertIn("gemma-4-E2B-it-Q4_0.gguf", workflow)
        self.assertIn("mmproj-gemma-4-E2B-it-Q8_0.gguf", workflow)
        self.assertIn("Folder-to-SOP-Studio-Portable-Windows", workflow)
        self.assertIn("python -m py_compile sop_studio.py", workflow)


if __name__ == "__main__":
    unittest.main()
