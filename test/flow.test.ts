import { expect, test } from "bun:test";
import * as lib from "pdfjs-dist/legacy/build/pdf.mjs";
import { flow } from "../web/src/lib/flow";

type Said = [x: number, y: number, size: number, text: string, bold?: true];
/** A small PDF with these words on its pages, and lines drawn where "rules" says. */
function made(pages: { said: Said[]; draw?: string; turned?: true }[]) {
  const objects = ["<< /Type /Catalog /Pages 2 0 R >>", `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, n) => `${5 + 2 * n} 0 R`).join(" ")}] >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Times-Roman >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Times-Bold >>"];
  for (const { said, draw = "", turned } of pages) {
    const body = said.map(([x, y, size, text, bold]) => `BT /${bold ? "B" : "R"} ${size} Tf ${x} ${y} Td (${text.replace(/[()\\]/g, "\\$&")}) Tj ET`).join("\n") + `\n${draw}`;
    objects.push(`<< /Type /Page /Parent 2 0 R ${turned ? "/Rotate 90 " : ""}/MediaBox [0 0 600 800] /Contents ${objects.length + 2} 0 R /Resources << /Font << /R 3 0 R /B 4 0 R >> >> >>`, `<< /Length ${body.length} >>\nstream\n${body}\nendstream`);
  }
  let out = "%PDF-1.4\n";
  const at = objects.map((o, n) => { const here = out.length; out += `${n + 1} 0 obj\n${o}\nendobj\n`; return here; }), start = out.length;
  return new TextEncoder().encode(`${out}xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${at.map((n) => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF`);
}
const read = async (pages: Parameters<typeof made>[0]) => {
  const task = lib.getDocument({ data: made(pages), verbosity: 0, fontExtraProperties: true, useSystemFonts: false });
  try { return (await flow(await task.promise as any, lib.OPS as any))!; } finally { await task.destroy(); }
};
/** Lines of prose going down from a height, each as wide as the others. */
const prose = (x: number, y: number, lines: string[]): Said[] => lines.map((t, n) => [x, y - 14 * n, 11, t]);
const FULL = "The gauges were read each morning before the zebras came down to drink again";
const shown = (f: Awaited<ReturnType<typeof read>>) => f.blocks.map((b) => [b.t, b.runs.map((r) => (r.p ? `<${r.p}>` : r.s)).join("")]);

test("a paragraph that goes over the page is one again, without the header, the page number or the footnote", async () => {
  const f = await read([1, 2, 3].map((n) => ({ said: [
    [80, 770, 9, "Journal of Zebras 12"] as Said, [300, 25, 9, String(n)] as Said,
    ...(n === 1 ? [[80, 720, 13, "Rainfall at the wells", true] as Said] : []),
    ...prose(80, 690, n === 1 ? [FULL, FULL, "and each of them had been measured and found to be a little contam-"] : n === 2 ? ["inated by the time it was carried to the well.", ] : [FULL, "and that was all."]),
    ...(n === 1 ? [[80, 60, 8, "1. A note about how the wells were dug."] as Said] : []),
  ] })));
  expect(shown(f)).toEqual([
    ["h", "<1>Rainfall at the wells"],
    ["p", `${FULL} ${FULL} and each of them had been measured and found to be a little <2>contaminated by the time it was carried to the well.`.replace("little <2>contaminated", "little contam<2>inated")],
    ["note", "1. A note about how the wells were dug."],
    ["p", `<3>${FULL} and that was all.`],
  ]);
});

test("two columns are read one after the other, and headings make the contents", async () => {
  const left = "The gauges were read each morning", f = await read([{ said: [
    [60, 740, 18, "Zebras in Two Columns"], [60, 700, 12, "1 Methods", true], ...prose(60, 680, [left, left, "and then once more at night."]),
    [320, 700, 12, "2 Results", true], ...prose(320, 680, [left, left, "and nothing had changed."]), ...prose(320, 610, [left, left, left, left, left, left]),
  ] }]);
  expect(shown(f).map(([t, s]) => `${t} ${s!.slice(0, 30)}`)).toEqual(["h <1>Zebras in Two Columns", "h 1 Methods", "p The gauges were read each morn", "h 2 Results", "p The gauges were read each morn", "p The gauges were read each morn"]);
  expect(f.contents.map((c) => [c.title, c.level, c.p])).toEqual([["1 Methods", 1, 1], ["2 Results", 1, 1]]);
});

test("a table is a picture of the page, and none of its words are in the text", async () => {
  const f = await read([{ said: [
    ...prose(80, 740, [FULL, FULL, "as the table shows."]), [80, 680, 11, "Table 1. Zebras by well", true],
    ...[["Well", "Zebras", "Share"], ["North", "12", "40%"], ["South", "18", "60%"]].flatMap((row, n) => row.map((t, i): Said => [90 + 130 * i, 650 - 16 * n, 11, t])),
    ...prose(80, 570, [FULL, FULL, "which was not expected."]),
  ], draw: "80 666 m 460 666 l S 80 610 m 460 610 l S" }]);
  expect(shown(f).map(([t, s]) => `${t} ${s!.slice(0, 20)}`)).toEqual(["p <1>The gauges were r", "cap Table 1. Zebras by w", "pic ", "p The gauges were read"]);
  const [x, y, w, h] = f.blocks[2]!.box!;
  expect([x < 82, y < 136, x + w > 458, y + h > 188, y + h < 215]).toEqual([true, true, true, true, true]);
  expect(f.blocks[2]!.drawing).toBe(true);
});

test("chapter headings stay, though they're much alike, and the header over them goes", async () => {
  const f = await read([1, 2, 3].map((n) => ({ said: [[80, 775, 9, "Journal of Zebras"], [80, 735, 18, `Chapter ${n}`], ...prose(80, 690, [FULL, FULL, "and that was all."])] })));
  expect(f.blocks.filter((b) => b.t === "h").map((b) => b.runs.map((r) => r.s).join(""))).toEqual(["Chapter 1", "Chapter 2", "Chapter 3"]);
  expect(JSON.stringify(f.blocks)).not.toContain("Journal");
  // Large, but the same on every page: a header all the same.
  const same = await read([1, 2, 3].map(() => ({ said: [[80, 775, 18, "Journal of Zebras"], ...prose(80, 690, [FULL, FULL, "and that was all."])] })));
  expect(JSON.stringify(same.blocks)).not.toContain("Journal");
});

test("a page on its side is shown as it is", async () => {
  const said = prose(80, 690, [FULL, FULL, "and that was all."]), f = await read([{ said }, { said, turned: true }, { said: [[80, 720, 13, "After it", true], ...said] }]);
  expect(f.blocks.map((b) => [b.p, b.t])).toEqual([[1, "p"], [2, "pic"], [3, "h"], [3, "p"]]);
  expect(f.blocks[1]!.box).toEqual([0, 0, 800, 600]);
  expect(f.blocks[1]!.runs).toEqual([{ s: "", p: 2 }]);
});

test("a PDF with hardly any text has no text view", async () => {
  expect((await read([{ said: [[80, 700, 11, "Plate 4"]] }, { said: [] }])).bad).toBe("scan");
});
