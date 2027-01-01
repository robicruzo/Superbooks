/** PDF.js, and what's read out of a file with it. Loaded only when there's a PDF to read. */
import * as lib from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import type { Pages } from "../../../server/papers";
import { flow, type Flow } from "./flow";
import { joined } from "./quote";

lib.GlobalWorkerOptions.workerSrc = worker;
export { lib };

/** Fonts and character maps for PDFs that leave them out, copied beside the app when it's built. */
const EXTRAS = { cMapUrl: "/pdf/cmaps/", cMapPacked: true, standardFontDataUrl: "/pdf/standard_fonts/", wasmUrl: "/pdf/wasm/", iccUrl: "/pdf/iccs/" };
export const openPdf = (from: { url: string } | { data: ArrayBuffer }, more: { fontExtraProperties?: boolean } = {}) => lib.getDocument({ ...from, ...EXTRAS, ...more });

/** Its text, read from a copy of its own so that the pages being shown are left alone. */
export async function flowing(url: string, stop: () => boolean): Promise<Flow | null> {
  const task = openPdf({ url }, { fontExtraProperties: true });
  try { return await flow(await task.promise, lib.OPS, stop); }
  catch { return stop() ? null : { blocks: [], contents: [], body: 0, tops: [], bad: "messy" }; }
  finally { void task.destroy(); }
}

type Item = { str: string; transform: number[]; width: number; height: number; hasEOL: boolean };
/** The paragraphs of a page. A PDF only has lines, so they're told apart by gaps, indents and changes of size. */
async function paragraphs(page: lib.PDFPageProxy) {
  const { items } = await page.getTextContent(), lines: { x: number; y: number; h: number; text: string }[] = [];
  let line: typeof lines[number] | null = null;
  for (const i of items as Item[]) {
    if (i.str === undefined) continue;
    const [x, y] = [i.transform[4]!, i.transform[5]!];
    if (i.str.trim()) { if (line) { line.text += i.str; line.h = Math.max(line.h, i.height); } else lines.push((line = { x, y, h: i.height, text: i.str })); }
    else if (line) line.text += i.str;
    if (i.hasEOL) line = null;
  }
  const out: { y: number; h: number; lines: string[] }[] = [];
  lines.forEach((l, n) => {
    const was = lines[n - 1], gap = was ? was.y - l.y : 0, now = out.at(-1);
    if (now && was && gap > 0 && gap < 1.8 * Math.max(l.h, was.h) && Math.abs(l.h - was.h) < 0.15 * was.h + 0.5 && !(l.x - was.x > 0.7 * l.h && l.x - was.x < 4 * l.h)) now.lines.push(l.text);
    else out.push({ y: l.y + l.h, h: l.h, lines: [l.text] });
  });
  return out.map((p) => ({ y: Math.round(p.y), h: p.h, text: joined(p.lines) })).filter((p) => p.text);
}

/** What a file says: its text, the start of it to look for a DOI in, and a guess at its title. */
export async function readPdf(file: File): Promise<{ pages: Pages; start: string; title: string }> {
  const task = openPdf({ data: await file.arrayBuffer() });
  try {
    const pdf = await task.promise, pages: Pages = [], info = (await pdf.getMetadata().catch(() => null))?.info as Record<string, unknown> | undefined;
    let largest = { h: 0, text: "" };
    for (let n = 1; n <= pdf.numPages; n++) {
      const page = await pdf.getPage(n), all = await paragraphs(page);
      if (n === 1) for (const p of all) if (p.h > largest.h + 0.5 && p.text.length > 8 && p.text.length < 300 && /\p{L}{3}/u.test(p.text) && !/^arxiv:/i.test(p.text)) largest = p;
      pages.push(all.map((p) => [p.y, p.text]));
      page.cleanup();
    }
    const named = typeof info?.Title === "string" ? info.Title.trim() : "";
    const good = named.length > 8 && /\s/.test(named) && !/^(untitled|microsoft word|pii)|\.(docx?|tex|dvi|indd|pdf|qxd)$/i.test(named);
    return { pages, start: [info?.doi, info?.DOI, info?.Subject].filter((x) => typeof x === "string").concat(pages.slice(0, 2).flatMap((p) => p.map(([, t]) => t))).join("\n"), title: good ? named : largest.text || file.name.replace(/\.pdf$/i, "") };
  } finally { void task.destroy(); }
}

/** The words on each page. */
export async function pageWords(file: File, signal: AbortSignal): Promise<string[]> {
  const task = openPdf({ data: await file.arrayBuffer() });
  try {
    const pdf = await task.promise, out: string[] = [];
    for (let n = 1; n <= pdf.numPages; n++) {
      signal.throwIfAborted();
      const page = await pdf.getPage(n);
      out.push((await paragraphs(page)).map((p) => p.text).join("\n"));
      page.cleanup();
    }
    return out;
  } finally { void task.destroy(); }
}

/** Draws each page, wide enough to read, one after the other. */
export async function drawPages(file: File, signal: AbortSignal, each: (page: number, of: number, png: Blob) => void): Promise<void> {
  const task = openPdf({ data: await file.arrayBuffer() });
  try {
    const pdf = await task.promise, canvas = document.createElement("canvas");
    for (let n = 1; n <= pdf.numPages; n++) {
      signal.throwIfAborted();
      const page = await pdf.getPage(n), size = page.getViewport({ scale: 1 }), viewport = page.getViewport({ scale: Math.min(1600 / size.width, 2400 / size.height) });
      canvas.width = Math.round(viewport.width); canvas.height = Math.round(viewport.height);
      // As for print: that goes on in a tab that isn't being looked at.
      await page.render({ canvas, viewport, intent: "print" }).promise;
      each(n, pdf.numPages, await new Promise<Blob>((done, fail) => canvas.toBlob((b) => (b ? done(b) : fail(new Error("Not drawn"))), "image/png")));
      page.cleanup();
    }
  } finally { void task.destroy(); }
}
