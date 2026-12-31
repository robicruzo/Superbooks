/** A PDF's words as text that rewraps: headings, paragraphs and footnotes, with figures, tables and equations left as pictures of the page. */
import type { PDFDocumentProxy, PDFPageProxy } from "pdfjs-dist";

/** Words in one style. "p" is a page that starts there. */
export type Run = { s: string; b?: true; i?: true; sup?: true; p?: number };
/** Where it is on a page, from the top left, in points. */
export type Box = [x: number, y: number, w: number, h: number];
/** "drawing" is a picture with no photograph in it. */
export type Block = { t: "h" | "p" | "cap" | "note" | "pic"; p: number; y: number; runs: Run[]; level?: number; box?: Box; drawing?: boolean };
export type Entry = { title: string; level: number; p: number; y: number };
/** "body" is the size of its ordinary text, and "tops" the height each page starts at, counted as PDFs do, from the bottom. */
export type Flow = { blocks: Block[]; contents: Entry[]; body: number; tops: number[]; bad: "" | "scan" | "messy" };

type Piece = Run & { x: number; w: number };
type Line = { p: number; x: number; y: number; w: number; h: number; pieces: Piece[]; text: string; bold: boolean; math: boolean; cells: number; head?: boolean };
type Sheet = { n: number; top: number; w: number; h: number; lines: Line[]; drawn: Box[]; images: Box[]; /** Letters up its side, when most of it is printed that way. */ side: number };
type Ops = Record<string, number>;

const times = (a: number[], b: number[]) => [a[0]! * b[0]! + a[2]! * b[1]!, a[1]! * b[0]! + a[3]! * b[1]!, a[0]! * b[2]! + a[2]! * b[3]!, a[1]! * b[2]! + a[3]! * b[3]!, a[0]! * b[4]! + a[2]! * b[5]! + a[4]!, a[1]! * b[4]! + a[3]! * b[5]! + a[5]!];
function boxed(m: number[], [x0, y0, x1, y1]: number[]): Box {
  const at = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => [m[0]! * x! + m[2]! * y! + m[4]!, m[1]! * x! + m[3]! * y! + m[5]!]);
  const xs = at.map((a) => a[0]!), ys = at.map((a) => a[1]!), x = Math.min(...xs), y = Math.min(...ys);
  return [x, y, Math.max(...xs) - x, Math.max(...ys) - y];
}
const around = (a: Box, b: Box): Box => { const x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]); return [x, y, Math.max(a[0] + a[2], b[0] + b[2]) - x, Math.max(a[1] + a[3], b[1] + b[3]) - y]; };
const near = (a: Box, b: Box, by: number) => a[0] - by < b[0] + b[2] && b[0] - by < a[0] + a[2] && a[1] - by < b[1] + b[3] && b[1] - by < a[1] + a[3];
const boxOf = (l: Line): Box => [l.x, l.y, l.w, l.h];
const inside = (l: Line, [x, y, w, h]: Box) => { const cx = l.x + l.w / 2, cy = l.y + l.h / 2; return cx > x - 2 && cx < x + w + 2 && cy > y - 2 && cy < y + h + 2; };
const words = (runs: Run[]) => runs.map((r) => r.s).join("");
const MARKER = /^(\(?(\d{1,3}|[a-z]|[ivx]{1,4})[.)]?|(\d+\.)+\d*|[•●▪◦–—*†‡§])$/i;
const CAPTION = /^(fig(ure)?|table|map|chart|graph|plate|diagram|exhibit|box)\.?\s*(\d+|[ivx]+\b|[a-z]\b)/i;
const BIBLIOGRAPHY = /^([\divx]+\.?\s*)?((selected |select )?bibliography|references( cited)?|works cited|literature( cited)?|(documentary |primary |secondary )?sources)$/i;
/** Bullets from symbol fonts, which have no character of their own. */
const bulleted = (s: string) => s.replace(/[\uF0B7\uF0A7\uF0D8\uF076\uF0FC\uF02D]/g, "•");
const ENDS = /[.?!:;][”"’')\]]*[\d,\s]*$/;

/** The lines on a page, and what's drawn on it. */
async function look(page: PDFPageProxy, OPS: Ops): Promise<Sheet> {
  const view = page.getViewport({ scale: 1 }), base = view.transform as number[];
  const ops = await page.getOperatorList(), { items } = await page.getTextContent();
  const styles = new Map<string, { b: boolean; i: boolean; math: boolean }>();
  const style = (font: string) => {
    let s = styles.get(font);
    if (!s) {
      let name = "";
      try { name = page.commonObjs.has(font) ? String((page.commonObjs.get(font) as { name?: string })?.name ?? "") : ""; } catch { /* A font that can't be read has no style. */ }
      styles.set(font, (s = { b: /bold|black|heavy|semibold|demi|\bbd|cmbx|[-,.]b$/i.test(name), i: /ital|obli|cmti|[-,.](bi|i)$/i.test(name), math: /cmmi|cmsy|cmex|msbm|msam|math|symbol|mtmi|mtsy/i.test(name) }));
    }
    return s;
  };

  const lines: Line[] = [];
  let line: Line | null = null, base0 = 0, letters = 0, signs = 0, heavy = 0, side = 0;
  const end = () => {
    if (line) {
      line.text = words(line.pieces).replace(/\s+/g, " ").trim();
      line.bold = heavy > 0.8 * letters; line.math = signs > 0.3 * letters;
      if (line.text) lines.push(line);
    }
    line = null; letters = signs = heavy = 0;
  };
  for (const i of items as { str: string; transform: number[]; width: number; fontName: string }[]) {
    if (!i.str) continue;
    const m = times(base, i.transform), size = Math.hypot(m[2]!, m[3]!), x = m[4]!, y = m[5]!;
    // Words up the side of a page aren't part of what it says, unless the page itself is on its side.
    if (Math.abs(m[1]!) > 0.1 * Math.abs(m[0]!)) { side += i.str.trim().length; continue; }
    i.str = bulleted(i.str);
    if (!i.str.trim()) { if (line && Math.abs(y - base0) < 0.6 * line.h && !/\s$/.test(line.pieces.at(-1)!.s)) line.pieces.at(-1)!.s += " "; continue; }
    const { b, i: slanted, math } = style(i.fontName), now: Line | null = line;
    const gap = now ? x - now.x - now.w : 0;
    if (!now || Math.abs(y - base0) > 0.6 * Math.max(now.h, size) || gap < -0.6 * now.w - size) {
      end();
      line = { p: page.pageNumber, x, y: y - 0.8 * size, w: i.width, h: size, pieces: [], text: "", bold: false, math: false, cells: 1 };
      base0 = y;
    } else {
      if (gap > 2.2 * now.h && !MARKER.test(words(now.pieces).trim())) now.cells++;
      if (gap > 0.18 * size && !/\s$/.test(now.pieces.at(-1)!.s)) now.pieces.at(-1)!.s += " ";
      if (size > 1.15 * now.h && !now.pieces.some((q) => !q.sup && q.s.trim().length > 3)) { for (const q of now.pieces) q.sup = true; now.y = y - 0.8 * size; now.h = size; base0 = y; }
      now.w = Math.max(now.w, x + i.width - now.x);
    }
    const l: Line = line!, raised = size < 0.85 * l.h && base0 - y > 0.12 * l.h;
    l.pieces.push({ s: i.str.replace(/\s+/g, " "), x, w: i.width, ...(b && { b: true as const }), ...(slanted && { i: true as const }), ...(raised && { sup: true as const }) });
    const n = i.str.replace(/\s/g, "").length;
    letters += n; if (b) heavy += n; if (math) signs += n;
  }
  end();

  const drawn: Box[] = [], images: Box[] = [], kept: number[][] = [];
  let at = base;
  const image = new Set([OPS.paintImageXObject, OPS.paintInlineImageXObject, OPS.paintImageMaskXObject]);
  ops.fnArray.forEach((f: number, n: number) => {
    const a = ops.argsArray[n];
    if (f === OPS.save) kept.push(at);
    else if (f === OPS.restore) at = kept.pop() ?? base;
    else if (f === OPS.transform) at = times(at, a);
    else if (f === OPS.paintFormXObjectBegin) { kept.push(at); if (a[0]) at = times(at, a[0]); }
    else if (f === OPS.paintFormXObjectEnd) at = kept.pop() ?? base;
    else if (image.has(f)) images.push(boxed(at, [0, 0, 1, 1]));
    else if (f === OPS.constructPath && a[0] !== OPS.endPath && a[2]) drawn.push(boxed(at, Array.from(a[2] as ArrayLike<number>)));
  });
  const over = side > 40 && side > lines.reduce((n, l) => n + l.text.length, 0);
  return { n: page.pageNumber, top: page.view[3]!, w: view.width, h: view.height, lines: over ? [] : lines, drawn, images, side: over ? side : 0 };
}

/** The size most of the words are in. */
function usual(sheets: Sheet[]): number {
  const sizes = new Map<number, number>();
  for (const l of sheets.flatMap((s) => s.lines)) { const h = Math.round(l.h * 2) / 2; sizes.set(h, (sizes.get(h) ?? 0) + l.text.length); }
  return [...sizes].sort((a, b) => b[1] - a[1])[0]?.[0] ?? 10;
}

/** What's repeated at the top or bottom of the pages, and page numbers. */
function furniture(sheets: Sheet[]) {
  // Some pages have wide margins, so the first and last lines count too.
  const ends = new Map(sheets.map((s) => [s, [Math.min(...s.lines.map((l) => l.y)) + 3, Math.max(...s.lines.map((l) => l.y)) - 3]]));
  const edge = (l: Line, s: Sheet) => l.y < 0.11 * s.h || l.y + l.h > 0.89 * s.h || (l.y < 0.2 * s.h && l.y < ends.get(s)![0]!) || (l.y > 0.8 * s.h && l.y > ends.get(s)![1]!);
  const said = (l: Line) => l.text.toLowerCase().replace(/\d+/g, "#").replace(/\s+/g, " "), seen = new Map<string, Set<number>>(), body = usual(sheets);
  // "Chapter 1" and "Chapter 2" in large letters are headings, though one is much like the other. So is one with the words of a small header.
  const large = (l: Line) => l.h > 1.15 * body && /\p{L}/u.test(l.text), key = (l: Line) => (large(l) ? `${Math.round(l.h)} ${l.text.toLowerCase()}` : said(l));
  for (const s of sheets) for (const l of s.lines) if (edge(l, s)) { const k = key(l); if (!seen.has(k)) seen.set(k, new Set()); seen.get(k)!.add(s.n); }
  const enough = sheets.length < 8 ? 2 : 3;
  for (const s of sheets) {
    const [top, low] = ends.get(s)!;
    s.lines = s.lines.filter((l) => {
      if (/^vol\.:\(0123456789\)/i.test(l.text)) return false;
      if (!edge(l, s)) return true;
      const alone = l.y < top! || l.y > low!;
      return !((seen.get(key(l))!.size >= enough && !/^\d{1,3}\.?\s+\p{L}.*[.)]$/u.test(l.text)) || (alone && /^[\s\-–—|[\]]*(page\s*)?(\d{1,4}|[ivxl]{1,6})(\s*(of|\/)\s*\d+)?[\s\-–—|[\]]*$/i.test(l.text)));
    });
  }
}

/** The parts of a page that can only be shown as they are. */
function pictures(s: Sheet, body: number): { box: Box; equation: boolean }[] {
  if (s.side) return [{ box: [0, 0, s.w, s.h], equation: false }];
  const page = s.w * s.h, out: Box[] = [];
  const add = (b: Box) => {
    for (let n = 0; n < out.length; n++) if (near(out[n]!, b, 4)) { b = around(b, out.splice(n, 1)[0]!); n = -1; }
    out.push(b);
  };
  const long = (b: Box) => s.lines.filter((l) => inside(l, b) && l.text.length > 40 && l.w > 0.6 * b[2] && !l.math && l.cells === 1).length;
  for (const b of s.images) if (b[2] * b[3] > 0.015 * page && b[2] > 40 && b[3] > 30 && b[2] * b[3] < 0.85 * page) add(b);
  // Drawings, and the ruled lines of a table, are many small things close together.
  let groups: { b: Box; n: number }[] = [];
  for (const d of s.drawn) {
    if (d[2] * d[3] > 0.85 * page) continue;
    let g = { b: d, n: 1 };
    groups = groups.filter((o) => { if (!near(o.b, g.b, 10)) return true; g = { b: around(g.b, o.b), n: g.n + o.n }; return false; });
    groups.push(g);
  }
  for (const { b, n } of groups) if (n > 3 && b[2] > 60 && b[3] > 40 && b[2] * b[3] > 0.02 * page && long(b) < 4) add(b);
  // Rows with columns in them, one under the other.
  let rows: Line[] = [];
  const tables: Box[] = [];
  const table = () => {
    if (rows.length > 2) {
      let b = rows.map(boxOf).reduce(around);
      for (const d of s.drawn) if (d[3] < 3 && d[2] > 60 && near(b, d, 1.2 * body)) b = around(b, d);
      tables.push(b);
    }
    rows = [];
  };
  s.lines.forEach((l, n) => {
    // A cell can have several lines, and the next one starts back up beside its first.
    const from = Math.max(0, n - 8), back = s.lines.slice(from, n).findIndex((o) => Math.abs(o.y - l.y) < 0.5 * l.h && l.x > o.x + o.w + 0.8 * l.h), between = back < 0 ? [] : s.lines.slice(from + back, n);
    // Two short columns end side by side as well, but they're full of words.
    const cell = back >= 0 && between.reduce((n, o) => n + o.text.length, 0) < 22 * between.length;
    const last = rows.length ? Math.max(...rows.map((o) => o.y)) : 0;
    if (cell || l.cells > 2 || (l.cells > 1 && l.text.length < 90)) {
      if (rows.length && l.y - last > 3.5 * body) table();
      if (cell) for (const o of between) if (!rows.includes(o)) rows.push(o);
      rows.push(l);
    } else if (rows.length && !(l.w < 0.45 * s.w && Math.abs(l.y - last) < 1.8 * body && l.text.length < 40)) table();
  });
  table();
  // A table starts under its title, and is one picture whatever is between its parts.
  for (const c of s.lines.filter((l) => /^table\s*(\d+|[ivx]+)\b/i.test(l.text))) {
    // Rules of one width, above and below it, say where it ends.
    const next = Math.min(s.h, ...s.lines.filter((l) => l !== c && l.y > c.y && CAPTION.test(l.text)).map((l) => l.y));
    const rules = s.drawn.filter((d) => d[3] < 3 && d[2] > 100 && d[1] > c.y + c.h && d[1] < next && d[0] < c.x + c.w && c.x < d[0] + d[2]), wide = rules.filter((d) => Math.abs(d[2] - Math.max(...rules.map((o) => o[2]))) < 3);
    const framed = wide.length > 1 ? wide.reduce(around) : null;
    const under = [...tables, ...out, ...(framed && framed[1] < c.y + 6 * body && long(framed) < 4 ? [framed] : [])].filter((b) => b[1] + b[3] > c.y + c.h && b[0] < c.x + c.w && c.x < b[0] + b[2]).sort((a, b) => a[1] - b[1]);
    let all: Box | null = null, low = c.y + c.h;
    for (const b of under) { if (b[1] - low > 5 * body || s.lines.some((l) => CAPTION.test(l.text) && l !== c && l.y > c.y && l.y < b[1])) break; all = all ? around(all, b) : b; low = Math.max(low, b[1] + b[3]); }
    if (!all) continue;
    // The rest of a title that takes two lines isn't part of the table.
    const two = s.lines.filter((l) => l !== c && l.y > c.y && l.y < c.y + 1.7 * c.h && l.bold === c.bold && Math.abs(l.h - c.h) < 0.5 && l.cells === 1 && c.w > 0.55 * s.w), top = Math.max(c.y + c.h, ...two.map((l) => l.y + l.h)) + 5;
    for (const l of s.lines) if (l.y >= top - 2 && l.y < all[1]) all = around(all, boxOf(l));
    add([all[0], Math.max(all[1], top), all[2], all[1] + all[3] - Math.max(all[1], top)]);
  }
  for (const b of tables) if (!out.some((o) => near(o, b, 0))) add(b);
  // Or it's above its title.
  for (const c of s.lines.filter((l) => /^table\s*(\d+|[ivx]+)\b/i.test(l.text) && !out.some((b) => near(b, boxOf(l), 1.5 * body)))) {
    const rules = s.drawn.filter((d) => d[3] < 3 && d[2] > 60 && d[1] < c.y && d[1] > c.y - 0.6 * s.h && d[0] < c.x + c.w && c.x < d[0] + d[2]).sort((a, b) => b[1] - a[1]);
    const same = rules.filter((d) => Math.abs(d[2] - rules[0]![2]) < 3 && Math.abs(d[0] - rules[0]![0]) < 3), b = same.length > 1 && c.y - same[0]![1] < 4 * body ? same.reduce(around) : null;
    if (b && long(b) < 2) add(b);
  }
  // Equations on lines of their own.
  const most = [...out];
  for (const l of s.lines) if (l.math && l.text.length < 120 && !most.some((b) => inside(l, b))) add([l.x - 2, l.y - 0.4 * l.h, l.w + 4, 1.8 * l.h]);
  return out.map((b) => { const within = s.lines.filter((l) => inside(l, b)); return { equation: within.length > 0 && within.filter((l) => l.math).length >= within.length / 2, box: b }; }).map(({ equation, box: [x, y, w, h] }) => { const l = Math.max(0, x - 4), t = Math.max(0, y - 4); return { equation, box: [l, t, Math.min(s.w, x + w + 4) - l, Math.min(s.h, y + h + 4) - t] as Box }; });
}

const plainly = (s: string) => s.normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

/** Everything the PDF says, in the order it's read. "stop" ends it early. */
export async function flow(pdf: PDFDocumentProxy, OPS: Ops, stop = () => false): Promise<Flow | null> {
  const sheets: Sheet[] = [], contents = await outline(pdf);
  const scanned = () => sheets.filter((s) => s.images.some((b) => b[2] * b[3] > 0.7 * s.w * s.h)).length > 0.6 * sheets.length;
  const bad = (why: Flow["bad"]): Flow => ({ blocks: [], contents, body: 0, tops: sheets.map((s) => s.top), bad: why });
  for (let n = 1; n <= pdf.numPages; n++) {
    if (stop()) return null;
    const page = await pdf.getPage(n);
    sheets.push(await look(page, OPS));
    page.cleanup();
    if (n === Math.min(6, pdf.numPages) && scanned()) return bad("scan");
  }
  const all = sheets.flatMap((s) => s.lines), letters = all.reduce((n, l) => n + l.text.length, 0);
  if (letters + sheets.reduce((n, s) => n + s.side, 0) < 40 * sheets.length || scanned()) return bad("scan");
  if ((all.map((l) => l.text).join("").match(/[\uFFFD\uE000-\uF8FF\u0000-\u0008]/g)?.length ?? 0) > 0.03 * letters) return bad("messy");

  furniture(sheets);
  const body = usual(sheets);
  const known = new Map<string, number>();
  for (const s of sheets) for (const l of s.lines) for (const w of l.text.toLowerCase().match(/\p{L}+(-\p{L}+)*/gu) ?? []) for (const part of w.includes("-") ? [w, ...w.split("-")] : [w]) known.set(part, (known.get(part) ?? 0) + 1);

  type Para = Block & { lines: Line[]; h: number; full: boolean; indented: boolean; first: boolean; hanging?: boolean; equation?: boolean };
  const blocks: Para[] = [];
  let hanging = false;
  let shown = 0;
  const drawing = (s: Sheet, b: Box) => !s.images.some((i) => near(i, b, 0));
  /** Puts more words after some that are there, mending a word that was broken between them. */
  const append = (runs: Run[], more: Run[]) => {
    const last = runs.findLast((r) => r.p === undefined), next = more.find((r) => r.s.trim());
    if (last && next) {
      const left = last.s.trimEnd().match(/(\p{L}+)[-\u00ad\u2010]$/u)?.[1], right = next.s.match(/^\p{Ll}+/u)?.[0];
      if (left && right) {
        const parts = `${left}-${right}`.toLowerCase(), whole = (left + right).toLowerCase();
        last.s = !known.has(whole) && (known.has(parts) || ((known.get(left.toLowerCase()) ?? 0) > 1 && (known.get(right) ?? 0) > 1)) ? last.s.trimEnd() : last.s.trimEnd().slice(0, -1);
      } else if (!left) {
        // Some PDFs leave out the hyphen of a broken word, whose halves are then words nobody else uses.
        const [a, b] = [last.s.match(/\p{L}+$/u)?.[0].toLowerCase(), right], rare = (w: string) => known.get(w) === 1;
        if (!(a && b && known.has(a + b) && (rare(a) || rare(b))) && !/[\s—]$/.test(last.s)) last.s += " ";
      }
    }
    for (const r of more) {
      const was = runs.at(-1);
      if (was && r.p === undefined && was.p === undefined && was.b === r.b && was.i === r.i && was.sup === r.sup) was.s += r.s; else runs.push({ ...r });
    }
  };
  const said = (l: Line): Run[] => l.pieces.map(({ s, b, i, sup, p }) => ({ s: s.replace(/(\s?\.){6,}\s*/g, " … "), ...(b && { b }), ...(i && { i }), ...(sup && { sup }), ...(p && { p }) }));

  for (const s of sheets) {
    const pics = pictures(s, body).sort((a, b) => (Math.abs(a.box[1] - b.box[1]) < 12 ? a.box[0] - b.box[0] : a.box[1] - b.box[1])), lines = s.lines.filter((l) => !pics.some((b) => inside(l, b.box)));
    shown += lines.reduce((n, l) => n + l.text.length, 0);
    // Footnotes are the small lines that end a page, or a column of it.
    const notes = new Set<Line>();
    for (let n = lines.length - 1; n >= 0; n--) {
      const l = lines[n]!, below = lines.some((o) => !notes.has(o) && o !== l && o.y > l.y + 1 && o.x < l.x + l.w && l.x < o.x + o.w);
      if (l.h < 0.93 * body && l.y > 0.3 * s.h && !below) notes.add(l);
    }
    const starts = [...notes].filter((l) => l.pieces[0]!.sup || /^(\d{1,3}|[*†‡§a-z])[\s.)]/.test(l.text)).length;
    if (!starts && s.n > 1) notes.clear();
    const right = (l: Line) => Math.max(...lines.filter((o) => Math.abs(o.x - l.x) < 3 * body && o.x < l.x + l.w && Math.abs(o.h - l.h) < 1.6).map((o) => o.x + o.w));
    const left = (l: Line) => Math.min(...lines.filter((o) => Math.abs(o.x - l.x) < 3 * body && Math.abs(o.h - l.h) < 1).map((o) => o.x));
    const here: Para[] = [];
    let was: Line | null = null;
    // Capitals in the middle of a line are a heading, as bold is.
    for (const l of lines) {
      const column = lines.filter((o) => o.x < l.x + l.w && l.x < o.x + o.w && Math.abs(o.h - l.h) < 1.5), before = l.x - Math.min(...column.map((o) => o.x)), after = Math.max(...column.map((o) => o.x + o.w)) - l.x - l.w;
      if (l.text.length > 90 || before < 1.5 * l.h || Math.abs(before - after) > 2 * l.h || /\.{4}/.test(l.text)) continue;
      if ((!/\p{Ll}/u.test(l.text) && /\p{Lu}{4}/u.test(l.text)) || (/^([IVX]{1,5}|[A-Z]|\d{1,2})\.\s+\p{Lu}/u.test(l.text) && l.w < 1.6 * (before + after))) l.bold = l.head = true;
    }
    for (const l of lines) {
      if (BIBLIOGRAPHY.test(l.text)) hanging = true; else if (hanging && l.bold && !was?.bold && l.h > 0.95 * body && l.text.length < 60 && was) hanging = false;
      const now = here.at(-1), note = notes.has(l), leads = /(\.\s?){6}/, gap = was ? l.y - was.y : 0, full = l.x + l.w > right(l) - 0.12 * (right(l) - left(l));
      const indented = l.x - left(l) > 0.7 * l.h;
      const starts = !was || !now || note !== (now.t === "note") || gap <= 0 || l.head !== was.head || gap > 1.75 * Math.max(l.h, was.h) || Math.abs(l.h - was.h) > 0.1 * was.h + 0.3 || l.bold !== was.bold && (l.bold ? !was.text.match(/[,\p{Ll}]$/u) : was.x + was.w < right(was) - 2 * body || ENDS.test(was.text))
        // In a list of references every line but the first is set in.
        || (hanging && !note ? !indented : false)
        || (!hanging && l.x - was.x > 0.7 * l.h && l.x - was.x < 4 * l.h && (now.lines.length > 1 || ENDS.test(was.text)))
        || (note && (l.pieces[0]!.sup || /^\d{1,3}[\s.)]/.test(l.text)) && ENDS.test(was.text))
        || /^[•●▪◦]/.test(l.text) || leads.test(was.text)
        || (!hanging && ENDS.test(was.text) && was.x + was.w < left(was) + 0.75 * (right(was) - left(was)));
      if (starts) here.push({ t: note ? "note" : "p", p: s.n, y: l.y, runs: said(l), lines: [l], h: l.h, full, indented, first: gap <= 0, hanging: hanging && !note });
      else { append(now.runs, said(l)); now.lines.push(l); now.full = full; }
      was = l;
    }
    for (const { box: b, equation } of pics) {
      const pic = { t: "pic", p: s.n, y: b[1], runs: [], box: b, lines: [], h: 0, full: false, indented: false, first: false, equation, drawing: drawing(s, b) } as Para;
      const next = here.findIndex((o) => o.t === "note" || (o.lines[0] && o.y > b[1] + b[3] / 2 && o.lines[0].x < b[0] + b[2] && b[0] < o.lines[0].x + o.lines[0].w));
      if (next < 0) here.push(pic); else here.splice(next, 0, pic);
    }
    blocks.push(...here);
  }
  if (shown < 0.5 * letters) return bad("messy");

  // Captions and headings.
  const title = blocks.filter((b) => b.p === 1 && b.t === "p" && b.h > 1.15 * body).sort((a, b) => b.h - a.h)[0];
  const listed = new Set(contents.map((c) => plainly(c.title))), looks = new Map<Para, number>();
  for (const b of blocks) {
    if (b.t !== "p") continue;
    const text = words(b.runs).trim();
    if (CAPTION.test(text) && text.length < 400 && (/^\S+\s*\S+[.:]/.test(text) || b.lines[0]!.bold || b.h < 0.95 * body)) { b.t = "cap"; continue; }
    if (b === title) { b.t = "h"; b.level = 0; continue; }
    const bold = b.lines.every((l) => l.bold), letters = /\p{L}{2}/u.test(text);
    if (!letters || text.length > 160 || b.lines.length > 3) continue;
    if (listed.has(plainly(text)) || (b.h > 0.9 * body && (b.h > 1.12 * body || bold) && !/[,;]$/.test(text) && !(/\.$/.test(text) && text.length > 60)))
      looks.set(b, Math.round(b.h * 2) * 2 + (bold ? 1 : 0));
  }
  // Between the title and the text is who wrote it, and where.
  if (title) {
    const from = blocks.indexOf(title), rest = blocks.slice(from + 1), text = rest.findIndex((b) => b.t === "p" && !looks.has(b) && words(b.runs).length > 200);
    const front = [...blocks.slice(0, from), ...rest.slice(0, Math.max(0, text))].filter((b) => looks.has(b)), last = front.at(-1);
    for (const b of front) {
      const said = words(b.runs).trim(), sure = listed.has(plainly(said)) || /^(abstract|summary|introduction|overview|preface|\d)/i.test(said);
      if (!sure && (b !== last || b === rest.find((o) => o.t !== "pic"))) looks.delete(b);
    }
  }
  const ranks = [...new Set(looks.values())].sort((a, b) => b - a);
  for (const [b, look] of looks) {
    const text = words(b.runs).trim(), numbered = text.match(/^(\d+(?:\.\d+)*)\.?\s/)?.[1], entry = contents.find((c) => plainly(c.title) === plainly(text));
    b.t = "h"; b.level = entry?.level ?? (numbered ? Math.min(numbered.split(".").length, 4) : Math.min(ranks.indexOf(look) + 1, 3));
  }

  // A paragraph that a page, a column or a picture cut in two is one again.
  const out: Para[] = [];
  let open: Para | null = null, crossed = false, page = 0;
  for (const b of blocks) {
    if (b.p !== page && b.t !== "note") { page = b.p; b.runs.unshift({ s: "", p: page }); }
    if (b.t === "p") {
      const text = words(b.runs).trimStart(), last = open && words(open.runs);
      if (open && (crossed || b.first || b.p !== open.lines.at(-1)?.p) && Math.abs(open.lines.at(-1)!.h - b.h) < 0.6 && (/^\p{Ll}/u.test(text) || (b.hanging ? b.indented : !ENDS.test(last!) && open.full && !b.indented))) {
        append(open.runs, b.runs); open.lines.push(...b.lines); open.full = b.full;
      } else { out.push(b); open = b; }
      crossed = false;
    } else {
      out.push(b);
      if (b.t === "h" || b.equation) open = null; else crossed = true;
    }
  }
  const done = out.map(({ t, p, y, runs, level, box, drawing }): Block => ({ t, p, y, runs, ...(level !== undefined && { level }), ...(box && { box, drawing }) })).filter((b) => b.box || words(b.runs).trim() || b.runs.some((r) => r.p));
  return { blocks: done, contents: contents.length ? contents : done.filter((b) => b.t === "h" && b.level).map((b) => ({ title: words(b.runs).trim(), level: b.level!, p: b.p, y: b.y })), body, tops: sheets.map((s) => s.top), bad: "" };
}

/** The PDF's own table of contents. */
export async function outline(pdf: PDFDocumentProxy): Promise<Entry[]> {
  const out: Entry[] = [], top = await pdf.getOutline().catch(() => null);
  type Node = { title: string; dest: string | unknown[] | null; items: Node[] };
  const walk = async (nodes: Node[], level: number) => {
    for (const n of nodes) {
      try {
        const dest = typeof n.dest === "string" ? await pdf.getDestination(n.dest) : n.dest;
        if (dest?.[0] !== undefined && n.title.trim()) {
          const p = typeof dest[0] === "number" ? dest[0] + 1 : (await pdf.getPageIndex(dest[0] as any)) + 1, view = (await pdf.getPage(p)).getViewport({ scale: 1 });
          const kind = (dest[1] as { name?: string })?.name, up = kind === "XYZ" ? dest[3] : /^FitB?H$/.test(kind ?? "") ? dest[2] : null;
          out.push({ title: n.title.replace(/\s+/g, " ").trim(), level, p, y: typeof up === "number" ? Math.max(0, view.convertToViewportPoint(0, up)[1]!) : 0 });
        }
      } catch { /* An entry that leads nowhere is left out. */ }
      if (n.items?.length && level < 6) await walk(n.items, level + 1);
    }
  };
  if (top) await walk(top as Node[], 1);
  // One entry for the paper itself says nothing.
  return out.length > 1 ? out : [];
}
