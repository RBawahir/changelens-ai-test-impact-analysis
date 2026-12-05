// Minimal Markdown -> .docx converter for CR-001 and the design note.
// Supports: #/##/### headings, paragraphs, "- " bullets, "1. " numbered items,
// pipe tables, fenced code blocks, **bold**, *italic* and `code` inline.
// Usage: node md2docx.js input.md output.docx ["Header text"]
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, LevelFormat, AlignmentType, Footer, PageNumber, Header, ImageRun, ExternalHyperlink,
} = require("docx");

const [, , inPath, outPath, headerText] = process.argv;
const path = require("path");
const baseDir = path.dirname(path.resolve(inPath));

function pngSize(buf) {
  return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
}
const md = fs.readFileSync(inPath, "utf8").replace(/\r\n/g, "\n");
const lines = md.split("\n");

const FONT = "Arial";
const CONTENT_W = 9360; // US Letter, 1" margins
const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
const borders = { top: border, bottom: border, left: border, right: border };

function inline(text, base = {}) {
  const runs = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) runs.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("[")) {
      const lm = t.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      const label = lm[1].replace(/`/g, "");
      if (/^https?:/.test(lm[2])) {
        runs.push(new ExternalHyperlink({ link: lm[2], children: [new TextRun({ text: label, style: "Hyperlink", ...base })] }));
      } else {
        runs.push(new TextRun({ text: label, font: lm[1].startsWith("`") ? "Consolas" : undefined, ...base }));
      }
    } else if (t.startsWith("**")) runs.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith("`")) runs.push(new TextRun({ text: t.slice(1, -1), font: "Consolas", ...base }));
    else runs.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) runs.push(new TextRun({ text: text.slice(last), ...base }));
  return runs.length ? runs : [new TextRun({ text: "", ...base })];
}

function splitRow(l) {
  return l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
}

function makeTable(rows, headerless = false) {
  const header = rows[0];
  const body = rows.slice(2);
  const n = header.length;
  // width proportional to max content length, with a floor
  const lens = header.map((_, i) => Math.max(...rows.filter((_, k) => k !== 1).map((r) => Math.max((r[i] || "").length, Math.max(...(r[i]||'').split(/\s+/).map(w=>w.length)) * 2)), 4));
  const total = lens.reduce((a, b) => a + Math.min(b, 60), 0);
  let widths = lens.map((l) => Math.max(1400, Math.round((Math.min(l, 60) / total) * CONTENT_W)));
  const sum = widths.reduce((a, b) => a + b, 0);
  widths = widths.map((w) => Math.floor((w / sum) * CONTENT_W));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const cell = (txt, i, head) => new TableCell({
    borders, width: { size: widths[i], type: WidthType.DXA },
    shading: head ? { fill: "1F3864", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ children: inline(txt || "", head ? { bold: true, color: "FFFFFF", size: 18 } : { size: 18 }) })],
  });
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths,
    rows: [
      ...(headerless ? [new TableRow({ children: header.map((h, i) => cell(h, i, false)) })] : [new TableRow({ tableHeader: true, children: header.map((h, i) => cell(h, i, true)) })]),
      ...body.map((r) => new TableRow({ children: header.map((_, i) => cell(r[i], i, false)) })),
    ],
  });
}

const children = [];
let i = 0;
let firstH1 = true;
let numInstance = 0;
let prevNumbered = false;
const isBlockStart = (l) => /^(-{3,}\s*$|#{1,3} |\s*- |\d+\. |\s*```|>|!\[|\s*\|)/.test(l) || l.trim() === "";
while (i < lines.length) {
  const l = lines[i];
  if (l.trim().startsWith("```")) {
    const pad = l.length - l.trimStart().length;
    i++;
    while (i < lines.length && !lines[i].trim().startsWith("```")) {
      children.push(new Paragraph({ spacing: { after: 0 }, shading: { fill: "F2F2F2", type: ShadingType.CLEAR, color: "auto" },
        children: [new TextRun({ text: lines[i].slice(Math.min(pad, lines[i].length - lines[i].trimStart().length)) || " ", font: "Consolas", size: 17 })] }));
      i++;
    }
    i++;
    children.push(new Paragraph({ children: [] }));
    prevNumbered = false;
    continue;
  }
  if (l.trim().startsWith("|")) {
    const rows = [];
    while (i < lines.length && lines[i].trim().startsWith("|")) { rows.push(splitRow(lines[i])); i++; }
    if (rows[0].every((c) => c === "")) {
      // headerless table: use the first body row as a plain header-less grid
      const body = rows.slice(2);
      children.push(makeTable([body[0], rows[1], ...body.slice(1)], true));
    } else {
      children.push(makeTable(rows));
    }
    children.push(new Paragraph({ children: [] }));
    prevNumbered = false;
    continue;
  }
  if (/^-{3,}\s*$/.test(l)) {
    children.push(new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "BFBFBF", space: 1 } }, children: [] }));
    i++;
    prevNumbered = false;
    continue;
  }
  const img = l.match(/^!\[([^\]]*)\]\(([^)]+)\)\s*$/);
  if (img) {
    const file = path.resolve(baseDir, img[2]);
    if (fs.existsSync(file) && file.toLowerCase().endsWith(".png")) {
      const buf = fs.readFileSync(file);
      const { w, h } = pngSize(buf);
      const maxW = 600;
      const scale = Math.min(1, maxW / w, 480 / h);
      children.push(new Paragraph({ alignment: AlignmentType.CENTER, children: [new ImageRun({ type: "png", data: buf,
        transformation: { width: Math.round(w * scale), height: Math.round(h * scale) } })] }));
      if (img[1]) children.push(new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: img[1], italics: true, size: 18, color: "595959" })] }));
    }
    i++;
    prevNumbered = false;
    continue;
  }
  if (l.startsWith(">")) {
    const paras = [[]];
    while (i < lines.length && lines[i].startsWith(">")) {
      const t = lines[i].replace(/^>\s?/, "");
      if (t.trim() === "") paras.push([]); else paras[paras.length - 1].push(t.trim());
      i++;
    }
    for (const pr of paras.filter((x) => x.length)) {
      children.push(new Paragraph({ indent: { left: 567 }, border: { left: { style: BorderStyle.SINGLE, size: 12, color: "1F3864", space: 8 } },
        children: inline(pr.join(" "), { italics: true }) }));
    }
    prevNumbered = false;
    continue;
  }
  let m;
  if ((m = l.match(/^(#{1,3}) (.*)$/))) {
    const lvl = m[1].length;
    if (lvl === 1 && firstH1) {
      children.push(new Paragraph({ heading: HeadingLevel.TITLE, children: inline(m[2]) }));
      firstH1 = false;
    } else {
      const h = [HeadingLevel.HEADING_1, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3][lvl];
      children.push(new Paragraph({ heading: h, children: inline(m[2]) }));
    }
    prevNumbered = false;
    i++;
    continue;
  }
  const bullet = l.match(/^(\s*)- (.*)$/);
  const num = l.match(/^(\s*)\d+\. (.*)$/);
  if (bullet || num) {
    const indent = (bullet || num)[1].length;
    let text = (bullet || num)[2];
    i++;
    // continuation lines: indented, not a new list item or block
    while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*(- |\d+\. |```|\|)/.test(lines[i])) {
      text += " " + lines[i].trim();
      i++;
    }
    if (bullet) {
      children.push(new Paragraph({ numbering: { reference: "bullets", level: indent >= 2 ? 1 : 0 }, children: inline(text) }));
      if (indent < 2) prevNumbered = prevNumbered; // nested bullets do not break a numbered list
    } else {
      if (!prevNumbered) numInstance++;
      children.push(new Paragraph({ numbering: { reference: "numbers", level: 0, instance: numInstance }, children: inline(text) }));
      prevNumbered = true;
    }
    continue;
  }
  if (l.trim() === "") {
    // a blank line inside a numbered list does not end it if the next item continues the list
    i++;
    continue;
  }
  // plain paragraph: join wrapped lines
  let text = l.trim();
  i++;
  while (i < lines.length && !isBlockStart(lines[i]) && !/^\s{2,}\S/.test(lines[i])) {
    text += " " + lines[i].trim();
    i++;
  }
  children.push(new Paragraph({ children: inline(text) }));
  prevNumbered = false;
}

const heading = (size) => ({ run: { font: FONT, size, bold: true, color: "1F3864" } });
const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: 21 }, paragraph: { spacing: { after: 100 } } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONT, size: 36, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(28), paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(24), paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(21), paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [
      { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "◦", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1440, hanging: 360 } } } },
    ] },
    { reference: "numbers", levels: [
      { level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } },
    ] },
  ] },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    headers: headerText ? { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: headerText, size: 16, color: "808080" })] })] }) } : undefined,
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: ["Page ", PageNumber.CURRENT], size: 16, color: "808080" })] })] }) },
    children,
  }],
});
Packer.toBuffer(doc).then((buf) => fs.writeFileSync(outPath, buf));
