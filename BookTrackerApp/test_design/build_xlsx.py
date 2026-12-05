"""Builds Test_Case_Document_v1.0.xlsx from TEST_CASES (test_cases.py) --
single source of truth, so this can never drift from the real test suite."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_cases import TEST_CASES, ALL_FR_NFR_IDS, traceability_matrix  # noqa: E402

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

OUT = pathlib.Path(__file__).resolve().parents[1] / "docs" / "Test_Case_Document_v1.0.xlsx"

HEADER_FILL = PatternFill(start_color="2B3A55", end_color="2B3A55", fill_type="solid")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
BODY_FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")

wb = Workbook()

# ---- Sheet 1: Test Cases ----
ws = wb.active
ws.title = "Test Cases"
columns = ["TC ID", "Requirement ID(s)", "Area", "Type", "Priority", "Title",
           "Preconditions", "Steps", "Test Data", "Expected Result", "Automated Test Reference"]
ws.append(columns)
for cell in ws[1]:
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT

for tc in TEST_CASES:
    ws.append([
        tc["id"], ", ".join(tc["fr"]), tc["area"].upper(), tc["kind"], tc["priority"],
        tc["title"], tc["preconditions"], tc["steps"], tc["test_data"], tc["expected"], tc["test_ref"],
    ])

widths = [9, 14, 6, 13, 9, 32, 26, 38, 26, 38, 42]
for i, w in enumerate(widths, start=1):
    ws.column_dimensions[get_column_letter(i)].width = w
for row in ws.iter_rows(min_row=2):
    for cell in row:
        cell.font = BODY_FONT
        cell.alignment = WRAP
ws.freeze_panes = "A2"

# ---- Sheet 2: Traceability Matrix ----
ws2 = wb.create_sheet("Traceability Matrix")
ws2.append(["Requirement ID", "Covering Test Case IDs", "Coverage Count"])
for cell in ws2[1]:
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT

matrix = traceability_matrix()
for rid in ALL_FR_NFR_IDS:
    tcs = matrix.get(rid, [])
    ws2.append([rid, ", ".join(tcs), len(tcs)])

for row in ws2.iter_rows(min_row=2):
    for cell in row:
        cell.font = BODY_FONT
        cell.alignment = WRAP
ws2.column_dimensions["A"].width = 16
ws2.column_dimensions["B"].width = 60
ws2.column_dimensions["C"].width = 16
ws2.freeze_panes = "A2"

# ---- Sheet 3: Summary ----
ws3 = wb.create_sheet("Summary")
ws3.append(["Metric", "Value"])
for cell in ws3[1]:
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
api_count = sum(1 for tc in TEST_CASES if tc["area"] == "api")
ui_count = sum(1 for tc in TEST_CASES if tc["area"] == "ui")
func_count = sum(1 for tc in TEST_CASES if tc["kind"] == "functional")
nonfunc_count = sum(1 for tc in TEST_CASES if tc["kind"] == "nonfunctional")
uncovered = [rid for rid in ALL_FR_NFR_IDS if not matrix.get(rid)]
summary_rows = [
    ("Total test cases", len(TEST_CASES)),
    ("API test cases", api_count),
    ("UI test cases", ui_count),
    ("Functional test cases", func_count),
    ("Non-functional test cases", nonfunc_count),
    ("Requirements (FR+NFR) in baseline", len(ALL_FR_NFR_IDS)),
    ("Requirements with zero test coverage", len(uncovered)),
    ("Last real run result (see VERIFICATION_LOG.md)", "53/53 passed (37 API + 16 UI)"),
]
for r in summary_rows:
    ws3.append(list(r))
for row in ws3.iter_rows(min_row=2):
    for cell in row:
        cell.font = BODY_FONT
ws3.column_dimensions["A"].width = 42
ws3.column_dimensions["B"].width = 30

wb.save(OUT)
print("wrote", OUT)
