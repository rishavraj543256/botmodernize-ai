"""Bounded static inspection and deterministic insurance migration."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import hashlib
import json
from pathlib import PurePosixPath
import re
import stat
import zipfile

from openpyxl import Workbook, load_workbook

DEMO_VBA = """Public Sub CalculatePayable()
    commission = RoundMoney(premium * rate)
    payable = premium - commission + adjustment
End Sub"""

FIELDS = ("key", "frequency", "premium", "rate", "adjustment")
ROWS = (
    ("CN-101", "Monthly", "100.05", "0.10", "0.00"),
    ("CN-102", "Quarterly", "500.00", "0.075", "-20.00"),
    ("CN-103", "Annual", "1000.00", "0.12", "15.00"),
)
# Independently hand-calculated reference, intentionally independent of the interpreter.
GOLDEN = (
    {"key": "CN-101", "commission": "10.01", "payable": "90.04"},
    {"key": "CN-102", "commission": "37.50", "payable": "442.50"},
    {"key": "CN-103", "commission": "120.00", "payable": "895.00"},
)
RULES = (
    ("commission", "RoundMoney(premium * rate)", "money(premium * rate)"),
    ("payable", "premium - commission + adjustment", "premium - commission + adjustment"),
)
SHEET_REFERENCE = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-z_][A-Za-z_0-9.]*))!")


def analyze_vba(source: str) -> dict:
    if len(source) > 100_000:
        raise ValueError("VBA text exceeds the size limit")
    procedures, warnings, rules, dependencies = [], [], [], []
    lines = [(i, line.strip()) for i, line in enumerate(source.splitlines(), 1)
             if line.strip() and not line.lstrip().startswith("'")]
    expressions = {name.casefold(): expr.casefold() for name, expr, _ in RULES}
    structure = []
    for number, line in lines:
        reference = re.fullmatch(r"(?:Call\s+)(\w+)(?:\s*\(.*\))?", line, re.I)
        if reference:
            dependencies.append({"kind": "procedure_call", "target": reference[1], "line": number})
        declaration = re.fullmatch(r"(?:(?:Public|Private)\s+)?Sub\s+(\w+)\s*\(\s*\)", line, re.I)
        if declaration:
            procedures.append({"name": declaration[1], "line": number})
            structure.append("start")
        elif re.fullmatch(r"End\s+Sub", line, re.I):
            structure.append("end")
        else:
            parts = line.split("=", 1)
            if len(parts) == 2 and expressions.get(parts[0].strip().casefold()) == parts[1].strip().casefold():
                name = parts[0].strip().casefold()
                rules.append({"target": name, "expression": parts[1].strip(), "line": number})
                structure.append(name)
            else:
                warnings.append({"line": number, "reason": "Unsupported statement"})
    if structure != ["start", "commission", "payable", "end"]:
        warnings.append({"line": None, "reason": "Expected one ordered commission-and-payable procedure"})
    score = max(0, 100 - len(warnings) * 20)
    return {"procedures": procedures, "rules": rules, "warnings": warnings, "dependencies": dependencies,
            "readiness_score": score, "complexity": "manual review" if warnings else "low",
            "supported": not warnings}


def compile_vba(source: str) -> str:
    if not analyze_vba(source)["supported"]:
        raise ValueError("Unsupported or ambiguous VBA prevents code generation")
    statements = "\n".join(f"    {name} = {python}" for name, _, python in RULES)
    return f"""from decimal import Decimal, ROUND_HALF_UP


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate(premium: Decimal, rate: Decimal, adjustment: Decimal) -> tuple[Decimal, Decimal]:
{statements}
    return commission, payable
"""


def analyze_workbook(data: bytes) -> dict:
    if len(data) > 2_000_000:
        raise ValueError("Workbook exceeds 2 MB")
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 200 or len({e.filename for e in members}) != len(members):
                raise ValueError("Invalid or excessive archive entries")
            total = sum(e.file_size for e in members)
            if total > 10_000_000:
                raise ValueError("Expanded workbook exceeds 10 MB")
            if any(e.flag_bits & 1 or e.file_size > 2_000_000 or
                   e.file_size > 150 * max(1, e.compress_size) or "\\" in e.filename or
                   PurePosixPath(e.filename).is_absolute() or ".." in PurePosixPath(e.filename).parts or
                   stat.S_ISLNK(e.external_attr >> 16) for e in members):
                raise ValueError("Unsafe workbook archive member")
            if any(name.casefold().endswith("/vbaproject.bin") for name in archive.namelist()):
                raise ValueError("Embedded macros are unsupported; export a separate VBA text module")
            for entry in members:
                if entry.filename.endswith((".xml", ".rels")):
                    xml = archive.read(entry)
                    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                        raise ValueError("XML declarations are unsupported")
            book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        sheets, formulas, dependencies = [], [], []
        sheet_names = set(book.sheetnames)
        try:
            if len(book.worksheets) > 30:
                raise ValueError("Too many sheets")
            for sheet in book.worksheets:
                rows, columns = sheet.max_row or 0, sheet.max_column or 0
                if rows > 10_000 or columns > 100 or rows * columns > 100_000:
                    raise ValueError("Worksheet dimensions exceed static analysis limits")
                sheets.append({"name": sheet.title, "visibility": sheet.sheet_state, "rows": rows, "columns": columns})
                for row in sheet.iter_rows(max_row=min(rows or 1, 1000), max_col=min(columns or 1, 100)):
                    for cell in row:
                        if cell.data_type == "f":
                            formula = cell.value if isinstance(cell.value, str) else getattr(cell.value, "text", "")
                            formulas.append({"sheet": sheet.title, "cell": cell.coordinate, "formula": formula[:500]})
                            for quoted, unquoted in SHEET_REFERENCE.findall(formula[:500]):
                                target = (quoted or unquoted).replace("''", "'")
                                kind = "sheet" if target in sheet_names else "external_or_unresolved"
                                dependencies.append({"sheet": sheet.title, "cell": cell.coordinate,
                                                     "target": target, "kind": kind})
                            if len(formulas) > 500:
                                raise ValueError("Too many formulas for the demo analyzer")
        finally:
            book.close()
        return {"sheets": sheets, "formulas": formulas, "defined_names": list(book.defined_names),
                "dependencies": dependencies,
                "scan_limit_rows_per_sheet": 1000}
    except (zipfile.BadZipFile, KeyError, OSError, TypeError, SyntaxError) as exc:
        raise ValueError("Malformed or unsupported workbook") from exc


def workbook(headers, rows) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.append(list(headers))
    for row in rows:
        sheet.append(list(row))
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


def demo_workbook() -> bytes:
    return workbook(FIELDS, ROWS)


def compare(expected, actual) -> list[dict]:
    def index(rows, side):
        counts = Counter(row["key"] for row in rows)
        return {row["key"]: row for row in rows}, [
            {"key": key, "field": "key", "kind": f"duplicate_{side}", "expected": 1, "actual": count}
            for key, count in counts.items() if count != 1
        ]
    left, issues = index(expected, "expected")
    right, duplicates = index(actual, "actual")
    issues.extend(duplicates)
    for key in sorted(left.keys() | right.keys()):
        if key not in left or key not in right:
            issues.append({"key": key, "field": "key", "kind": "missing" if key in left else "unexpected",
                           "expected": key if key in left else None, "actual": key if key in right else None})
            continue
        for field in sorted((left[key].keys() | right[key].keys()) - {"key"}):
            a, b = left[key].get(field), right[key].get(field)
            if field in {"commission", "payable"} and a is not None and b is not None:
                equal = Decimal(a) == Decimal(b)
            else:
                equal = field in left[key] and field in right[key] and a == b
            if not equal:
                issues.append({"key": key, "field": field, "kind": "mismatch", "expected": a, "actual": b})
    return issues


def calculate_rows(rows, broken: bool = False) -> list[dict]:
    actual = []
    for key, _, premium_raw, rate_raw, adjustment_raw in rows:
        premium, rate, adjustment = map(Decimal, (premium_raw, rate_raw, adjustment_raw))
        commission = (premium * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        payable = premium - commission + (0 if broken else adjustment)
        actual.append({"key": key, "commission": str(commission), "payable": str(payable)})
    return actual


def run_demo(broken: bool = False) -> dict:
    actual = calculate_rows(ROWS, broken)
    mismatches = compare(GOLDEN, actual)
    return {"passed": not mismatches, "expected": list(GOLDEN), "actual": actual,
            "mismatches": mismatches, "record_count": len(actual), "broken": broken}


def migration_package(broken: bool = False) -> bytes:
    validation = run_demo(broken)
    columns = ("key", "commission", "payable")
    files = {
        "migration.py": compile_vba(DEMO_VBA).encode(),
        "original.bas": DEMO_VBA.encode(),
        "input.xlsx": demo_workbook(),
        "reference.xlsx": workbook(columns, ([row[c] for c in columns] for row in GOLDEN)),
        "migrated.xlsx": workbook(columns, ([row[c] for c in columns] for row in validation["actual"])),
        "validation.json": json.dumps(validation, indent=2).encode(),
        "README.txt": b"Synthetic demonstration. Run calculate() with Decimal inputs. RoundMoney is an explicit half-up helper, not VBA Round. No VBA runtime was used. The reference was authored independently.",
    }
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        archive.writestr("SHA256SUMS", "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()))
    return output.getvalue()
