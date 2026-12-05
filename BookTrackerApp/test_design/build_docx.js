// Builds Test_Case_Document_v1.0.docx from test_cases_dump.json (produced
// by test_cases.py, the single source of truth also used for the .xlsx).
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow,
  TableCell, WidthType, BorderStyle, ShadingType, PageBreak,
} = require("docx");

const data = JSON.parse(fs.readFileSync("test_cases_dump.json", "utf8"));
const { test_cases, all_ids, matrix } = data;

const BORDERS = {
  top: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
  bottom: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
  left: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
  right: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
  insideHorizontal: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
  insideVertical: { style: BorderStyle.SINGLE, size: 2, color: "BFBFBF" },
};

function cell(text, { header = false, width, bold = false } = {}) {
  return new TableCell({
    width: width ? { size: width, type: WidthType.DXA } : undefined,
    shading: header ? { type: ShadingType.CLEAR, fill: "2B3A55" } : undefined,
    children: [
      new Paragraph({
        children: [new TextRun({ text: String(text ?? ""), bold: header || bold, color: header ? "FFFFFF" : undefined, size: 16 })],
      }),
    ],
  });
}

const colWidths = [700, 950, 500, 900, 650, 2200, 1750, 1750]; // DXA, sums ~9400
const headerCells = ["TC ID", "Req ID(s)", "Area", "Type", "Priority", "Title", "Test Data", "Test Ref"];

const tcRows = [
  new TableRow({ children: headerCells.map((h, i) => cell(h, { header: true, width: colWidths[i] })) }),
];
for (const tc of test_cases) {
  tcRows.push(
    new TableRow({
      children: [
        cell(tc.id, { width: colWidths[0], bold: true }),
        cell(tc.fr.join(", "), { width: colWidths[1] }),
        cell(tc.area.toUpperCase(), { width: colWidths[2] }),
        cell(tc.kind, { width: colWidths[3] }),
        cell(tc.priority, { width: colWidths[4] }),
        cell(tc.title, { width: colWidths[5] }),
        cell(tc.test_data, { width: colWidths[6] }),
        cell(tc.test_ref, { width: colWidths[7] }),
      ],
    })
  );
}

const traceRows = [
  new TableRow({
    children: ["Requirement ID", "Covering Test Case IDs", "Count"].map((h, i) =>
      cell(h, { header: true, width: [1400, 6600, 1200][i] })
    ),
  }),
];
for (const rid of all_ids) {
  const tcs = matrix[rid] || [];
  traceRows.push(
    new TableRow({
      children: [
        cell(rid, { width: 1400, bold: true }),
        cell(tcs.join(", "), { width: 6600 }),
        cell(String(tcs.length), { width: 1200 }),
      ],
    })
  );
}

const apiCount = test_cases.filter((t) => t.area === "api").length;
const uiCount = test_cases.filter((t) => t.area === "ui").length;
const uncovered = all_ids.filter((rid) => !(matrix[rid] || []).length);

const children = [
  new Paragraph({ text: "Books Tracker — Test Case Document v1.0", heading: HeadingLevel.TITLE, spacing: { after: 240 } }),
  new Paragraph({ children: [new TextRun({ text: "Baseline test case inventory, generated directly from the project's single source of truth (test_design/test_cases.py), not hand-maintained separately from the .xlsx version -- the two cannot drift.", italics: true })], spacing: { after: 240 } }),
  new Paragraph({ text: "Summary", heading: HeadingLevel.HEADING_1, spacing: { before: 200, after: 120 } }),
  new Paragraph({ text: `Total test cases: ${test_cases.length}  (API: ${apiCount}, UI: ${uiCount})`, spacing: { after: 80 } }),
  new Paragraph({ text: `Requirements covered: ${all_ids.length - uncovered.length} / ${all_ids.length} (${uncovered.length} uncovered)`, spacing: { after: 80 } }),
  new Paragraph({ text: "Last real run: 53/53 passed (37 API via pytest + 16 UI via pytest-playwright). See VERIFICATION_LOG.md for the full, unedited run.", spacing: { after: 240 } }),
  new Paragraph({ text: "Test Cases", heading: HeadingLevel.HEADING_1, spacing: { before: 200, after: 120 } }),
  new Paragraph({ children: [new TextRun({ text: "Preconditions, step-by-step actions, and full expected results for every test case are in Test_Case_Document_v1.0.xlsx (sheet \"Test Cases\"); this table carries the identifying and traceability columns for a compact printed/reviewed view.", italics: true })], spacing: { after: 160 } }),
  new Table({ width: { size: 9400, type: WidthType.DXA }, columnWidths: colWidths, rows: tcRows, borders: BORDERS }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ text: "Requirement -> Test Case Traceability Matrix", heading: HeadingLevel.HEADING_1, spacing: { before: 200, after: 120 } }),
  new Table({ width: { size: 9200, type: WidthType.DXA }, columnWidths: [1400, 6600, 1200], rows: traceRows, borders: BORDERS }),
];

const doc = new Document({
  sections: [
    {
      properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1000, bottom: 1000, left: 900, right: 900 } } },
      children,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync("../docs/Test_Case_Document_v1.0.docx", buf);
  console.log("wrote Test_Case_Document_v1.0.docx", buf.length, "bytes");
});
