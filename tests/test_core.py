import hashlib
from io import BytesIO
import unittest
import zipfile
from openpyxl import Workbook

from botmodernize.core import (
    DEMO_VBA, GOLDEN, analyze_vba, analyze_workbook, compare, compile_vba, demo_workbook,
    migration_package, run_demo,
)


class CoreTests(unittest.TestCase):
    def test_reports_hidden_sheet_dependency_without_formula_execution(self):
        book = Workbook()
        book.create_sheet("Input Data").sheet_state = "hidden"
        book.active["A1"] = "=SUM('Input Data'!A1:A3)"
        output = BytesIO()
        book.save(output)
        info = analyze_workbook(output.getvalue())
        self.assertEqual(info["sheets"][1]["visibility"], "hidden")
        self.assertEqual(info["dependencies"], [{"sheet": "Sheet", "cell": "A1",
                                                "target": "Input Data", "kind": "sheet"}])
    def test_original_fixture_and_workbook_inventory(self):
        analysis = analyze_workbook(demo_workbook())
        self.assertEqual(analysis["sheets"][0]["rows"], 4)
        self.assertTrue(analyze_vba(DEMO_VBA)["supported"])
        self.assertEqual(analyze_vba(DEMO_VBA)["rules"][0]["line"], 2)

    def test_unsupported_vba_fails_closed(self):
        for source in (DEMO_VBA.replace("End Sub", "End Function"), DEMO_VBA + "\nShell variable"):
            self.assertFalse(analyze_vba(source)["supported"])
            with self.assertRaises(ValueError):
                compile_vba(source)

    def test_generated_python_matches_independent_reference(self):
        from decimal import Decimal
        from botmodernize.core import ROWS

        namespace = {}
        # Execute the author's fixed, reviewed code only in this engineering test.
        exec(compile_vba(DEMO_VBA), namespace)
        generated = []
        for key, _, premium, rate, adjustment in ROWS:
            commission, payable = namespace["calculate"](*map(Decimal, (premium, rate, adjustment)))
            generated.append({"key": key, "commission": str(commission), "payable": str(payable)})
        self.assertEqual(generated, list(GOLDEN))
        self.assertEqual(run_demo()["actual"], generated)

    def test_golden_parity_and_deliberate_discrepancy(self):
        self.assertTrue(run_demo()["passed"])
        broken = run_demo(broken=True)
        self.assertFalse(broken["passed"])
        self.assertEqual({item["key"] for item in broken["mismatches"]}, {"CN-102", "CN-103"})

    def test_comparison_detects_duplicates_missing_and_unexpected(self):
        actual = [GOLDEN[0], GOLDEN[0], {**GOLDEN[1], "key": "NEW"}]
        kinds = {item["kind"] for item in compare(GOLDEN, actual)}
        self.assertEqual(kinds, {"duplicate_actual", "missing", "unexpected"})
        self.assertEqual(compare(GOLDEN, list(reversed(GOLDEN))), [])

    def test_bad_archive_fails_closed(self):
        for name, data in [("../x.xml", b"x"), ("data.xml", b"x" * 1_000_000),
                           ("data.xml", b"<!DOCTYPE e>"), ("xl/vbaProject.bin", b"x")]:
            buffer = BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(name, data)
            with self.assertRaises(ValueError):
                analyze_workbook(buffer.getvalue())
        with self.assertRaises(ValueError):
            analyze_workbook(b"invalid")

    def test_package_hashes(self):
        with zipfile.ZipFile(BytesIO(migration_package())) as archive:
            rows = archive.read("SHA256SUMS").decode().splitlines()
            self.assertGreaterEqual(len(rows), 7)
            for row in rows:
                expected, name = row.split("  ")
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), expected)
