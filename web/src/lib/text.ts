import { lang, tr } from "./lang";
import { alike, every, plain, texts } from "../../../server/texts";
import type { Book, Chapter, Highlight, Run, Section, Span } from "../../../server/types";
import { masked as unnumbered } from "../../../server/listen";
import { NOTE, rows, sentences, type Spot } from "../../../server/sentences";

export { plain, texts };

/** "1.2 GB", as Finder counts it. */
export const megabytes = (bytes: number) => bytes < 1e6 ? tr`under 1 MB` : bytes < 999.5e6 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e9).toFixed(1)} GB`;

/** Where a saved span sits now. If a re-import shifted the text, find the words again. */
export function locate(text: string, span: Span): [number, number] | null {
  if (text.slice(span.s, span.e) === span.q) return [span.s, span.e];
  const at = text.indexOf(span.q);
  return at < 0 ? null : [at, at + span.q.length];
}

export interface Piece { text: string; off?: boolean; marks: string; h?: Highlight; ref?: string; lead?: boolean; tail?: boolean }

export const PAGE_REF = /\bpp?\. (\d{1,3})(?:[–-]\d{1,3})?/g;
export const SECTION_REF = /\b[Ss]ection (\d{1,2}\.\d)\b/g;
/** In a reference book: "§11.4.1", "§§7.2 and 7.3", "Section 7.5", "Table 27.7", "Map 3", "Chapter 12". */
export const HEADING_REF = /(?<=§§?\s?|\bSections? |§§?[\d., –]*(?:,|and|–|&) ?)\d{1,2}(?:\.\d{1,2})+|\b(?:Table|Figure) \d{1,2}\.\d{1,2}|\b(?:Map|Chapter) \d{1,2}\b/g;
/** In a textbook: "Figure 3.6", "Figure A5.1", "Table 14.2", "Chapter 4". */
export const PLACE_REF = /\b(?:Table|Figure) (?:A\.?)?\d{1,2}(?:\.\d{1,2})?|\bChapter \d{1,2}\b/g;
/** Page numbers in an index: "7", "71t", "119–20", but not the note number in "113n.4". */
export const INDEX_REF = /(?<!n\.|\d)\d{1,4}(?:–\d{1,4})?(?=[tfm]?(?:[,;\s]|$)|n\.)/g;

/** Cut runs at every highlight edge and cross-reference, so each piece has one look. */
export function pieces(id: string, runs: Run[], highlights: Highlight[], links: RegExp | null, slide?: { s: number; e: number } | null): Piece[] {
  const text = plain(runs);
  const marks = highlights.flatMap((h) => h.spans.filter((s) => s.b === id).flatMap((s) => {
    const at = locate(text, s);
    return at ? [{ h, s: at[0], e: at[1], tail: s === h.spans.at(-1) }] : [];
  }));
  // A formula is highlighted whole.
  let from = 0;
  for (const [t, m] of runs) {
    const to = from + t.length;
    if (m.includes("math:")) for (const x of [...marks, ...slide ? [slide = { ...slide }] : []]) { if (x.s > from && x.s < to) x.s = from; if (x.e > from && x.e < to) x.e = to; }
    from = to;
  }
  const refs = links ? [...text.matchAll(links)].map((m) => ({ s: m.index, e: m.index + m[0].length, to: m[1] ?? m[0] })) : [];
  const cuts = new Set([0, text.length]);
  let n = 0;
  for (const [t] of runs) cuts.add((n += t.length));
  for (const r of [...marks, ...refs]) { cuts.add(r.s); cuts.add(r.e); }
  if (slide) { cuts.add(Math.min(slide.s, text.length)); cuts.add(Math.min(slide.e, text.length)); }
  const edges = [...cuts].sort((a, b) => a - b);

  const out: Piece[] = [];
  let run = 0, end = runs[0]?.[0].length ?? 0;
  for (let i = 0; i < edges.length - 1; i++) {
    const [s, e] = [edges[i]!, edges[i + 1]!];
    while (s >= end && run < runs.length - 1) end += runs[++run]![0].length;
    const m = marks.findLast((m) => m.s <= s && m.e >= e);
    out.push({
      text: text.slice(s, e), off: !!slide && (e <= slide.s || s >= slide.e), marks: runs[run]![1], h: m?.h, lead: m?.s === s, tail: m?.tail && m.e === e,
      ref: refs.find((r) => r.s <= s && r.e >= e)?.to,
    });
  }
  return out;
}

/** The current selection as spans of book text, or null if it holds none. */
export function selectedSpans(root: HTMLElement): Span[] | null {
  const sel = getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
  const range = sel.getRangeAt(0);
  if (!root.contains(range.startContainer) && !root.contains(range.endContainer)) return null;
  const out: Span[] = [];
  for (const el of root.querySelectorAll<HTMLElement>("[data-b]")) {
    if (!range.intersectsNode(el)) continue;
    const text = el.textContent ?? "";
    const offset = (node: Node, at: number, fallback: number) => {
      if (!el.contains(node)) return fallback;
      const r = document.createRange(), formula = (node instanceof Element ? node : node.parentElement!).closest("math");
      r.selectNodeContents(el);
      // A formula is taken whole.
      if (!formula) r.setEnd(node, at); else if (fallback) r.setEndAfter(formula); else r.setEndBefore(formula);
      return r.toString().length;
    };
    let s = offset(range.startContainer, range.startOffset, 0);
    let e = offset(range.endContainer, range.endOffset, text.length);
    while (s < e && /\s/.test(text[s]!)) s++;
    while (e > s && /\s/.test(text[e - 1]!)) e--;
    if (e > s) out.push({ b: el.dataset.b!, s, e, q: text.slice(s, e) });
  }
  return out.length ? out : null;
}

export function* nodes(el: HTMLElement): Generator<Text> {
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) yield walk.currentNode as Text;
}
/** A paragraph's text, with the numbers of its notes masked. */
export const masked = (el: HTMLElement) => (!el.querySelector(".sup") ? el.textContent ?? "" : [...nodes(el)].map((n) => (n.parentElement!.closest(".sup") && n.parentElement!.closest(".term, .ref") ? NOTE.repeat(n.length) : n.data)).join(""));

/** Part of a paragraph, from one place in its text to another. */
export function stretch(el: HTMLElement, from: number, to: number): Range {
  const r = document.createRange();
  let at = 0, begun = false;
  r.selectNodeContents(el);
  for (const n of nodes(el)) {
    if (!begun && from < at + n.length) { r.setStart(n, from - at); begun = true; }
    if (begun && to <= at + n.length) { r.setEnd(n, to - at); break; }
    at += n.length;
  }
  return r;
}
/** The place in the text under the mouse. Firefox and the others each have their own way to ask. */
export function caret(e: MouseEvent): { node: Node; offset: number } | null {
  const at = document.caretPositionFromPoint?.(e.clientX, e.clientY);
  if (at) return { node: at.offsetNode, offset: at.offset };
  const r = document.caretRangeFromPoint?.(e.clientX, e.clientY);
  return r ? { node: r.startContainer, offset: r.startOffset } : null;
}

/** The lines a paragraph is set in, from one place in its text to another. What isn't on the screen has none. */
export function lines(el: HTMLElement, from: number, to: number): [number, number][] {
  const spots: Spot[] = [], r = document.createRange();
  const add = (s: number, b: DOMRect | undefined) => { if (b?.width && b.height) spots.push({ s, l: b.left, t: b.top, h: b.height }); };
  let at = 0, whole: Element | null = null;
  for (const n of nodes(el)) {
    const pic = n.parentElement!.closest(".pic, math");
    if (pic && pic !== whole && at >= from && at < to) add(at, pic.getBoundingClientRect());
    whole = pic;
    if (!pic) for (let i = Math.max(0, from - at); i < n.length && at + i < to; i++) {
      if (/\s/.test(n.data[i]!)) continue;
      r.setStart(n, i); r.setEnd(n, i + 1);
      add(at + i, r.getClientRects()[0]);
    }
    at += n.length;
  }
  return rows(spots, from, to);
}

/** Moves a box that's wider than the space beside its word, so that none of it is off the window. */
export function within(el: HTMLElement) {
  el.style.marginLeft = "";
  const { left, right, width } = el.getBoundingClientRect(), by = Math.max(12 - left, Math.min(0, innerWidth - 12 - right));
  if (by) el.style.marginLeft = `${by * (el.offsetWidth / width)}px`;
}

const tidy = (s: string) => s.replaceAll(NOTE, "").replace(/\s+/g, " ");
/** The sentence around part of a text, as what's before it, the part, and what's after. From a very long sentence, only what's near. */
function around(text: string, from: number, to: number, near = 200): [string, string, string] {
  const [s, e] = sentences(text).find(([, e]) => e > from) ?? [0, text.length], long = e - s > near * 2 + 20;
  let before = text.slice(s, from), after = text.slice(to, Math.max(e, to));
  if (long && from - s > near) before = `…${text.slice(from - near, from).replace(/^\S*\s/, "")}`;
  if (long && e - to > near) after = `${text.slice(to, to + near).replace(/\s\S*$/, "")}…`;
  return [before, text.slice(from, to), after];
}

/** A selected word or short phrase, with the sentence it's in. Null for anything longer. */
export function picture(root: HTMLElement, spans: Span[]): { form: string; sentence: string } | null {
  const [span] = spans, form = span!.q.replace(/^[^\p{L}]+|[^\p{L}]+$/gu, "");
  if (spans.length > 1 || !form || form.length > 60 || form.split(/\s+/).length > 4) return null;
  const el = root.querySelector<HTMLElement>(`[data-b="${CSS.escape(span!.b)}"]`);
  if (!el) return null;
  return { form, sentence: tidy(around(masked(el), span!.s, span!.e).join("")).trim() };
}

/** "The Economist, December 24, 2026, 6 min" */
export const credits = (a: { site: string; date: string; words: number }) => [a.site,
  a.date && new Date(`${a.date}T12:00`).toLocaleDateString(lang === "am" ? "am" : "en-US", { month: "long", day: "numeric", year: "numeric" }),
  tr`${Math.max(1, Math.round(a.words / 230))} min`].filter(Boolean).join(", ");

const fold = (s: string) => alike(s).toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/[–—]/g, "-");

/** Two characters, or one that isn't plain A–Z: a single "ʤ" or "ጨ" is worth looking up. */
export const searchable = (query: string) => query.trim().length > 1 || /[^\x00-\x7f]/.test(query.trim());

export interface Hit { section: string; block: string; where: string; kind: "book" | "note" | "answer"; before: string; match: string; after: string }

const placed = (book: Book, c: Chapter, s: Section) => book.slides ? s.title : `${c.label || c.title}${s.title !== c.title ? `, ${s.title}` : ""}`;

export interface Mention { section: string; block: string; where: string; before: string; match: string; after: string }

/** Where a name or term came up before a paragraph: the first time, then the latest ones. Nothing from that paragraph on is looked at.
 *  With a capital, only with one ("Will", not "will"), unless it's "loose": it began its sentence, where everything has one. */
export function mentions(book: Book, form: string, at: { section: string; b: string }, loose = false, max = 30): { list: Mention[]; total: number } {
  const name = fold(form.normalize("NFC")).replace(/'s$/, ""), strict = !loose && /^\p{Lu}/u.test(form);
  const words = name.split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
  // Amharic puts "of", "in" and the like onto the word itself.
  const re = new RegExp(/\p{Script=Ethiopic}/u.test(name) ? words : `(?<![\\p{L}\\p{M}\\p{N}])${words}(?:'?s|')?(?![\\p{L}\\p{M}\\p{N}])`, "gu");
  const all: Mention[] = [];
  look: for (const c of book.chapters) for (const s of c.sections) {
    const here = s.id === at.section, told = s.extra ? [] : texts(s, unnumbered);
    for (const [block, text] of here ? told.slice(0, Math.max(0, told.findIndex(([b]) => b === at.b))) : told) {
      const hit = [...fold(text).matchAll(re)].find((m) => !strict || /\p{Lu}/u.test(text[m.index]!));
      if (!hit) continue;
      const [before, match, after] = around(text, hit.index, hit.index + hit[0].length, 130).map(tidy) as [string, string, string];
      all.push({ section: s.id, block, where: placed(book, c, s), before: before.trimStart(), match, after: after.trimEnd() });
    }
    if (here) break look;
  }
  return { list: all.length > max ? [all[0]!, ...all.slice(1 - max).reverse()] : [...all.slice(0, 1), ...all.slice(1).reverse()], total: all.length };
}

export function search(book: Book, saved: { highlights: Highlight[]; notes: Record<string, string>; answers: Record<string, string> }, query: string, max = 80): { hits: Hit[]; total: number } {
  const q = fold(query.trim().normalize("NFC"));
  if (!searchable(query)) return { hits: [], total: 0 };
  const hits: Hit[] = [];
  let total = 0;
  const add = (text: string, at: Pick<Hit, "section" | "block" | "where" | "kind">) => {
    const i = fold(text).indexOf(q);
    if (i < 0) return;
    total++;
    if (hits.length >= max) return;
    const from = Math.max(0, i - 60);
    hits.push({ ...at, before: (from ? "…" : "") + text.slice(from, i), match: text.slice(i, i + q.length), after: text.slice(i + q.length, i + q.length + 90).replace(/\s+\S*$/, (tail) => (i + q.length + 90 < text.length ? "…" : tail)) });
  };
  for (const c of book.chapters) {
    const label = c.label || c.title;
    if (saved.notes[c.id]) add(saved.notes[c.id]!, { section: `${c.id}.notes`, block: "", where: tr`${label}, your notes`, kind: "note" });
    for (const s of c.sections) for (const h of saved.highlights) {
      if (h.section === s.id && h.was === undefined && h.note) add(h.note, { section: s.id, block: h.spans[0]!.b, where: tr`${label}, note on “${h.spans[0]!.q.slice(0, 40)}”`, kind: "note" });
    }
    if (book.slides) for (const h of saved.highlights) if (h.was !== undefined && h.note) add(h.note, { section: `${c.id}.notes`, block: "", where: tr`${label}, note on “${h.spans[0]!.q.slice(0, 40)}”`, kind: "note" });
    for (const s of c.sections) for (const b of every(s.blocks)) {
      if (b.t === "box" && b.ex) for (const [k, v] of Object.entries(saved.answers)) {
        if (k.startsWith(`${b.ex}:`)) add(v, { section: s.id, block: b.id, where: tr`Your answer, ${b.title}`, kind: "answer" });
      }
    }
  }
  for (const c of book.chapters) for (const s of c.sections) {
    const where = placed(book, c, s);
    add(s.title, { section: s.id, block: "", where, kind: "book" });
    for (const [id, t] of texts(s)) add(t, { section: s.id, block: id, where, kind: "book" });
  }
  return { hits, total };
}
