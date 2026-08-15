import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

from actions.file_processor import file_processor


class DataSuiteFeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.csv = self.root / "sales.csv"
        pd.DataFrame({
            "department": ["Engineering", "Engineering", "Sales", "Sales"],
            "revenue": [100.0, 150.0, 80.0, None],
            "email": ["a@example.com", "bad", "c@example.com", "d@example.com"],
        }).to_csv(self.csv, index=False)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_profile_filter_query_clean_visualize_and_convert(self):
        profile = self.root / "quality.md"
        result = file_processor({"file_path": str(self.csv), "action": "profile", "output_path": str(profile)})
        self.assertIn("Data profiling complete", result)
        payload = json.loads(profile.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(payload["profiles"][0]["invalid_emails"]["email"], 1)
        self.assertGreater(payload["profiles"][0]["missing_values"]["revenue"], 0)

        filtered = self.root / "filtered.csv"
        result = file_processor({"file_path": str(self.csv), "action": "filter", "column": "revenue", "condition": "gt", "value": "90", "output_path": str(filtered)})
        self.assertIn("2 row(s)", result)
        self.assertEqual(len(pd.read_csv(filtered)), 2)

        summary = self.root / "summary.csv"
        result = file_processor({"file_path": str(self.csv), "action": "query", "query": "create a summary by department", "output_path": str(summary)})
        self.assertIn("Summary by department", result)
        self.assertEqual(len(pd.read_csv(summary)), 2)

        filled = self.root / "filled.csv"
        result = file_processor({"file_path": str(self.csv), "action": "fill_missing", "fill_strategy": "mean", "output_path": str(filled)})
        self.assertIn("fill_missing complete", result)
        self.assertEqual(int(pd.read_csv(filled)["revenue"].isna().sum()), 0)

        dashboard = self.root / "dashboard.html"
        result = file_processor({"file_path": str(self.csv), "action": "visualize", "chart_type": "bar", "x": "department", "y": "revenue", "output_path": str(dashboard)})
        self.assertIn("dashboard created", result)
        self.assertTrue(dashboard.exists())

        workbook = self.root / "sales.xlsx"
        result = file_processor({"file_path": str(self.csv), "action": "convert", "format": "xlsx", "output_path": str(workbook)})
        self.assertIn("Converted to XLSX", result)
        self.assertEqual(load_workbook(workbook).active.max_row, 5)

    def test_formula_audit(self):
        path = self.root / "formulas.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["A", "B", "Total"])
        sheet.append([1, 2, "=A2+B2"])
        sheet.append([3, 4, 99])
        sheet.append([5, 6, "=A4-B4"])
        sheet.row_dimensions[3].hidden = True
        workbook.create_sheet("Hidden").sheet_state = "hidden"
        workbook.save(path)
        report = self.root / "audit.md"

        result = file_processor({"file_path": str(path), "action": "audit", "output_path": str(report)})
        self.assertIn("Formula audit complete", result)
        payload = json.loads(report.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertIn("Hidden", payload["hidden_sheets"])
        self.assertTrue(payload["sheets"]["Sheet"]["inconsistent_formulas"])
        self.assertTrue(payload["sheets"]["Sheet"]["hardcoded_values_in_formula_columns"])

    def test_json_xml_and_yaml_validation_format_flatten_extract_convert(self):
        source = self.root / "data.json"
        source.write_text('{"user":{"name":"Ada","skills":["math","code"]},"user": {"name":"Grace"}}', encoding="utf-8")
        validation = file_processor({"file_path": str(source), "action": "validate"})
        self.assertIn("Duplicate-key warnings: ['user']", validation)

        flattened = self.root / "flat.json"
        result = file_processor({"file_path": str(source), "action": "flatten", "output_path": str(flattened)})
        self.assertIn("Flattened data", result)
        self.assertEqual(json.loads(flattened.read_text(encoding="utf-8"))["user.name"], "Grace")

        extracted = self.root / "name.json"
        result = file_processor({"file_path": str(source), "action": "extract", "key": "$.user.name", "output_path": str(extracted)})
        self.assertIn("Extracted '$.user.name'", result)
        self.assertEqual(json.loads(extracted.read_text(encoding="utf-8")), "Grace")

        xml = self.root / "data.xml"
        result = file_processor({"file_path": str(source), "action": "convert", "format": "xml", "output_path": str(xml)})
        self.assertIn("Converted to XML", result)
        self.assertIn("Valid XML", file_processor({"file_path": str(xml), "action": "validate"}))

        yaml = self.root / "data.yaml"
        result = file_processor({"file_path": str(source), "action": "convert", "format": "yaml", "output_path": str(yaml)})
        self.assertIn("Converted to YAML", result)
        self.assertIn("Valid YAML", file_processor({"file_path": str(yaml), "action": "validate"}))


if __name__ == "__main__":
    unittest.main()
