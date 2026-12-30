/** The catalogue of papers: what's kept about each, and how it's cited. Used by the server and the page alike. */
export interface Author { family: string; given: string }
export const KINDS = ["article", "chapter", "book", "other"] as const;
export interface Paper {
  /** Its address, and its key in BibTeX: "schotter-2014". */
  id: string; doi: string; kind: typeof KINDS[number];
  title: string; authors: Author[]; year: string;
  /** The journal, or for a chapter the book it's in. */
  within: string;
  volume: string; issue: string; pages: string; publisher: string; url: string; abstract: string;
  added: number; note: string;
  /** When its PDF was put here. 0 or absent without one. */
  pdf?: number;
  /** Kept apart from the rest, as a book's tags are. */
  groups?: string[];
}
export type Found = Omit<Paper, "id" | "added" | "note" | "pdf" | "groups">;
/** The fields with one line of text each. */
export const FIELDS = ["doi", "title", "year", "within", "volume", "issue", "pages", "publisher", "url", "abstract"] as const;
export const blankPaper = (): Found => ({ kind: "article", authors: [], doi: "", title: "", year: "", within: "", volume: "", issue: "", pages: "", publisher: "", url: "", abstract: "" });

/** The DOI in what was pasted: the DOI itself, a link with one in it, or an arXiv or JSTOR address. */
export function doiIn(text: string): string | null {
  let s = text.trim();
  const link = /^https?:\/\//i.test(s);
  if (link) { s = s.replace(/[?#].*$/, ""); try { s = decodeURIComponent(s); } catch { /* as it is */ } }
  const arxiv = s.match(/arxiv(?:\.org\/(?:abs|pdf|html)\/|:\s*)([\w.-]+\/\d{7}|\d{4}\.\d{4,5})/i);
  if (arxiv) return `10.48550/arxiv.${arxiv[1]!.toLowerCase()}`;
  const jstor = s.match(/jstor\.org\/stable\/(?:pdf\/)?(\d+)/i);
  if (jstor) return `10.2307/${jstor[1]}`;
  let doi = s.match(/10\.\d{4,9}(?:\.\d+)*\/[^\s"“”]+/)?.[0];
  if (!doi) return null;
  if (link && !/^https?:\/\/(dx\.)?doi\.org\//i.test(s)) doi = doi.replace(/(\/(full|pdf|epdf|epub|html?|meta|abstract|summary|fulltext)|\.pdf|\.full)+\/?$/i, "");
  // What the sentence around it added.
  for (let was = ""; was !== doi;) {
    was = doi;
    doi = doi.replace(/[.,;:'’!?]+$/, "");
    for (const [open, shut] of ["()", "[]", "<>", "{}"]) if (doi.endsWith(shut!) && doi.split(shut!).length > doi.split(open!).length) doi = doi.slice(0, -1);
  }
  return /\/.+/.test(doi) ? doi.toLowerCase() : null;
}
/** The text of a PDF: the paragraphs of each page, with how far up the page each one starts, in points. */
export type Pages = [y: number, text: string][][];
/** Highlights on a PDF, from its first page to its last. On a page in two columns, the left one comes first. */
export function inOrder<H extends { spans: { p?: number; at?: number[][] }[] }>(all: H[]): H[] {
  const key = ({ spans: [s] }: H) => { const [x, y, w] = s?.at?.[0] ?? [0, 0, 0]; return (s?.p ?? 0) * 10 + (x! > 0.49 && w! < 0.5 ? 5 : 0) + y!; };
  return [...all].sort((a, b) => key(a) - key(b));
}

/** Every DOI on the first pages of a paper, in order. The first is usually its own, but it can be one it cites. */
export function doisIn(text: string): string[] {
  const all = text.replace(/\/[ \t]*\n[ \t]*(?=\S)/g, "/").matchAll(/10\.\d{4,9}(?:\.\d+)*\/[^\s"“”]+|arxiv:\s*(?:\d{4}\.\d{4,5}|[\w.-]+\/\d{7})|jstor\.org\/stable\/\d+/gi);
  return [...new Set([...all].flatMap((m) => doiIn(m[0]) ?? []))];
}
/** Whether a title is the one on these pages, going by its longer words. With fewer than two of those, all of it has to be there. */
export function titled(title: string, page: string): boolean {
  const all = (s: string): string[] => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [], words = (s: string) => all(s).filter((w) => w.length > 3);
  const want = words(title), there = new Set(words(page));
  if (want.length < 2) { const whole = all(title).join(" "); return !!whole && ` ${all(page).join(" ")} `.includes(` ${whole} `); }
  return want.filter((w) => there.has(w)).length >= want.length * 0.6;
}
export const doiLink = (doi: string) => `https://doi.org/${doi.split("/").map(encodeURIComponent).join("/")}`;

const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
/** Records come with bits of XML in them, sometimes escaped twice. */
function clean(v: unknown): string {
  const s = Array.isArray(v) ? v[0] : v;
  if (typeof s !== "string" && typeof s !== "number") return "";
  const decode = (t: string) => t.replace(/&(?:#(\d+)|#x([\da-f]+)|(\w+));/gi, (m, d, h, n) => {
    const code = d ? Number(d) : h ? parseInt(h, 16) : 0;
    return code ? (code <= 0x10ffff ? String.fromCodePoint(code) : "") : ENTITIES[n?.toLowerCase()] ?? m;
  });
  const strip = (t: string) => t.replace(/<\/?[a-z][\w:-]*(\s[^<>]*)?\/?>/gi, "");
  return strip(decode(decode(strip(String(s))))).replace(/\s+/g, " ").trim();
}
/** A summary's paragraphs. Its own heading says nothing, but the ones inside it do. */
function paragraphs(v: unknown): string {
  if (typeof v !== "string") return "";
  return v.replace(/<(?:\w+:)?title[^>]*>\s*(?:abstract|summary)\s*<\/(?:\w+:)?title>/gi, "")
    .replace(/<(?:\w+:)?title[^>]*>(.*?)<\/(?:\w+:)?title>/gis, (_, t: string) => `\n${t.trim().replace(/[.:]$/, "")}: `)
    .replace(/<\/(?:\w+:)?p>/gi, "\n").split(/\n+/).map(clean).filter(Boolean)
    .reduce<string[]>((out, p) => { if (out.at(-1)?.endsWith(":") && out.at(-1)!.length < 60) out.push(`${out.pop()} ${p}`); else out.push(p); return out; }, []).join("\n\n");
}

/** What doi.org sends about a paper, as it's kept here. Null if there's nothing to go by. */
export function fromRecord(r: any, doi: string): Found | null {
  if (!r || typeof r !== "object") return null;
  const main = clean(r.title), sub = clean(r.subtitle);
  if (!main) return null;
  const people = [r.author, r.editor].find((l) => Array.isArray(l) && l.length) ?? [];
  const within = clean(r["container-title"]), type = String(r.type ?? "");
  // The year it was printed is the one that goes with the volume.
  const year = [r["published-print"], r.issued, r.published].map((d) => d?.["date-parts"]?.[0]?.[0]).find(Boolean);
  const url = clean(r.URL);
  return {
    ...blankPaper(), doi,
    kind: /chapter|entry|proceedings-article|paper-conference|part|section/.test(type) || type === "edited-book" && within ? "chapter" : /book|monograph/.test(type) ? "book" : within ? "article" : "other",
    title: sub && !main.toLowerCase().includes(sub.toLowerCase()) ? `${main}${/[?!:]$/.test(main) ? "" : ":"} ${sub}` : main,
    authors: people.slice(0, 500).map((a: any) => ({ family: clean(a?.family ?? a?.name ?? a?.literal), given: clean(a?.given) })).filter((a: Author) => a.family || a.given),
    year: year ? String(year) : "", within,
    volume: clean(r.volume), issue: clean(r.issue), pages: clean(r.page || r["article-number"]), publisher: clean(r.publisher),
    url: /^https?:/.test(url) && !/doi\.org\//.test(url) ? url : "", abstract: paragraphs(r.abstract),
  };
}

/** Asks doi.org, which knows who keeps the record. Only the DOI is sent. */
export async function lookUp(doi: string): Promise<Found | "unknown" | "offline"> {
  try {
    const r = await fetch(doiLink(doi), { headers: { accept: "application/vnd.citationstyles.csl+json" }, signal: AbortSignal.timeout(20_000) });
    if (r.status >= 500 || r.status === 429) return "offline";
    if (!r.ok || !/json/.test(r.headers.get("content-type") ?? "")) return "unknown";
    return fromRecord(await r.json(), doi) ?? "unknown";
  } catch { return "offline"; }
}

/** "schotter-2014", then "schotter-2014-2". */
export function keyFor(p: Pick<Paper, "authors" | "year" | "title">, taken: (id: string) => boolean): string {
  const plain = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/ø/g, "o").replace(/ß/g, "ss").replace(/ł/g, "l").replace(/[^a-z0-9]+/g, "");
  const base = [plain(p.authors[0]?.family || p.authors[0]?.given || "") || plain(p.title.split(/\s+/).slice(0, 3).join("")).slice(0, 24) || "paper", plain(p.year)].filter(Boolean).join("-");
  let id = base;
  for (let n = 2; taken(id); n++) id = `${base}-${n}`;
  return id;
}

/** Authors as they're typed, one to a line: "Schotter, Elizabeth R." */
export const authorLines = (list: Author[]) => list.map((a) => [a.family, a.given].filter(Boolean).join(", ")).join("\n");
export const readAuthors = (text: string): Author[] => text.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
  const i = l.indexOf(",");
  return i < 0 ? { family: l, given: "" } : { family: l.slice(0, i).trim(), given: l.slice(i + 1).trim() };
});
const full = (a: Author) => [a.given, a.family].filter(Boolean).join(" ");
/** "Schotter, Tran & Rayner", or "Vaswani et al." */
export function byline(list: Author[]): string {
  const names = list.map((a) => a.family || a.given);
  return names.length > 3 ? `${names[0]} et al.` : names.length > 1 ? `${names.slice(0, -1).join(", ")} & ${names.at(-1)}` : names[0] ?? "";
}
export const everyone = (list: Author[]) => list.map(full).join(", ");

export const STYLES = { apa: "APA", chicago: "Chicago", mla: "MLA" } as const;
export type Style = keyof typeof STYLES;
/** Text, and whether it's in italics. */
export type Piece = [text: string, italic?: boolean];

const last = (a: Author, given = a.given) => [a.family, given].filter(Boolean).join(", ");
const initials = (given: string) => given.split(/\s+/).filter(Boolean).map((n) => n.split("-").map((p) => (/^\p{L}/u.test(p) ? `${[...p][0]!.toUpperCase()}.` : p)).join("-")).join(" ");
const stop = (s: string) => (/[.?!…]["”’)]?$/.test(s) ? s : `${s}.`);
const dashed = (s: string) => s.replace(/\s*[-–—]+\s*/g, "–");
/** A number the journal gives instead of pages. */
const single = (pages: string) => /^e\w+$|^\d{6,}$/i.test(pages);

function names(list: Author[], style: Style): string {
  if (!list.length) return "";
  if (style === "apa") {
    const all = list.map((a) => last(a, initials(a.given)));
    if (all.length > 20) return `${all.slice(0, 19).join(", ")}, … ${all.at(-1)}`;
    return all.length > 1 ? `${all.slice(0, -1).join(", ")}, & ${all.at(-1)}` : all[0]!;
  }
  const first = last(list[0]!), rest = list.slice(1).map(full);
  if (style === "mla") return rest.length > 1 ? `${first}, et al.` : rest.length ? `${first}, and ${rest[0]}` : first;
  if (list.length > 10) return `${[first, ...rest.slice(0, 6)].join(", ")}, et al.`;
  return rest.length ? `${[first, ...rest.slice(0, -1)].join(", ")}, and ${rest.at(-1)}` : first;
}

/** A paper as a reference list has it. */
export function cite(p: Found, style: Style): Piece[] {
  const by = names(p.authors, style), out: Piece[] = [], pages = dashed(p.pages), one = single(pages);
  const say = (text: string, italic = false) => { if (text) out.push([text, italic]); };
  const link = p.doi ? `https://doi.org/${p.doi}` : p.url, whole = p.kind === "book" || p.kind === "other";
  const pp = /[–,]/.test(pages) ? "pp." : "p.";
  if (style === "apa") {
    const year = `(${p.year || "n.d."}).`;
    say(by ? `${stop(by)} ${year} ` : "");
    if (whole) { say(p.title, true); say(stop(p.title).slice(p.title.length)); } else say(stop(p.title));
    if (!by) say(` ${year}`);
    if (p.kind === "chapter") {
      if (p.within) { say(" In "); say(p.within, true); }
      say(`${pages ? ` (${pp} ${pages})` : ""}.${p.publisher ? ` ${stop(p.publisher)}` : ""}`);
    } else if (whole) say(p.publisher && ` ${stop(p.publisher)}`);
    else if (p.within) {
      say(" "); say(p.within + (p.volume && ", "), true); say(p.volume, true);
      say(`${p.issue && (p.volume ? `(${p.issue})` : `, (${p.issue})`)}${pages && `, ${one ? "Article " : ""}${pages}`}.`);
    }
  } else {
    say(by && `${stop(by)} `);
    if (p.kind === "book") { say(p.title, true); say(stop(p.title).slice(p.title.length)); } else say(`“${stop(p.title)}”`);
    const year = p.year || "n.d.";
    if (p.kind === "article" && p.within) {
      say(" "); say(p.within, true);
      if (style === "chicago") say(`${p.volume && ` ${p.volume}`}${p.issue && `, no. ${p.issue}`} (${year})${pages && `: ${pages}`}.`);
      else say(`${[p.volume && `, vol. ${p.volume}`, p.issue && `, no. ${p.issue}`, `, ${year}`, pages && `, ${one ? "article" : pp} ${pages}`].filter(Boolean).join("")}${link ? "," : "."}`);
    } else if (p.kind === "chapter" && p.within) {
      if (style === "chicago") { say(" In "); say(p.within, true); say(`${pages && `, ${pages}`}. ${[p.publisher, year].filter(Boolean).join(", ")}.`); }
      else { say(" "); say(p.within, true); say(`, ${[p.publisher, year, pages && `${pp} ${pages}`].filter(Boolean).join(", ")}${link ? "," : "."}`); }
    } else say(` ${stop([p.publisher, year].filter(Boolean).join(", "))}`.replace(/\.$/, style === "mla" && link ? "," : "."));
  }
  if (link) say(` ${link}${style === "apa" ? "" : "."}`);
  return out;
}
export const plainCite = (p: Found, style: Style) => cite(p, style).map(([t]) => t).join("");
const safe = (s: string) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]!);
/** With its italics, for Word and the like. */
export const richCite = (p: Found, style: Style) => cite(p, style).map(([t, i]) => (i ? `<i>${safe(t)}</i>` : safe(t))).join("");

const TEX: Record<string, string> = { "\\": "\\textbackslash{}", "{": "\\{", "}": "\\}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}" };
const tex = (s: string) => s.replace(/[\\{}~^&%$#_]/g, (c) => TEX[c] ?? `\\${c}`);
/** Doubled braces keep a title's capitals. */
export function bibtex(p: Paper): string {
  const type = { article: "article", chapter: "incollection", book: "book", other: "misc" }[p.kind];
  // An organization's name isn't to be split into first and last.
  const authors = p.authors.map((a) => (a.given && a.family ? `${tex(a.family)}, ${tex(a.given)}` : `{${tex(a.family || a.given)}}`)).join(" and ");
  const fields: [string, string][] = [
    ["title", p.title && `{${tex(p.title)}}`], ["author", authors], [p.kind === "chapter" ? "booktitle" : "journal", tex(p.within)], ["year", tex(p.year)],
    ["volume", tex(p.volume)], ["number", tex(p.issue)], ["pages", tex(p.pages).replace(/\s*[-–—]+\s*/g, "--")], ["publisher", tex(p.publisher)],
    ["doi", p.doi.replace(/[{}]/g, "")], ["url", p.doi ? "" : p.url.replace(/[{}]/g, "")]];
  return `@${type}{${p.id},\n${fields.filter(([, v]) => v).map(([k, v]) => `  ${k} = {${v}}`).join(",\n")}\n}\n`;
}

/** One paper in a citation: "see @schotter-2014, p. 12" has "see" before it and ", p. 12" after. "bare" leaves out the names, as "-@" does. */
export interface Cited { key: string; before: string; after: string; bare: boolean }
/** What may be a citation, at the start of the text. */
export const CITATION = /^\[[^[\]\n]*@[^[\]\n]*\](?![([])/;
/** Reads "[@one; @two, p. 3]". Null if it isn't a citation: each part has to name a paper. */
export function readCitation(text: string): Cited[] | null {
  const all = text.slice(1, -1).split(";").map((part) => {
    const m = part.trim().match(/^(?:(.*?)\s+)?(-?)@([\p{L}\p{N}_](?:[\p{L}\p{N}_:.#$%&+?<>~/-]*[\p{L}\p{N}_])?)(?![\p{L}\p{N}@])(.*)$/u);
    return m && { key: m[3]!, before: m[1] ?? "", bare: !!m[2], after: m[4]!.replace(/^\s+(?=\S)/, " ").trimEnd() };
  });
  return all.every((c) => c) ? all as Cited[] : null;
}
/** A note without its code and equations. It keeps its lines, so that they can still be counted. */
export function uncoded(note: string): string {
  let open: { mark: string; deep: number } | null = null;
  return note.split("\n").map((line) => {
    // In a quote or a list, code begins after the marks of those.
    const [before] = line.match(/^(?:\s*(?:>|[-*+](?=\s)|\d+[.)](?=\s)))*\s*/)!, rest = line.slice(before.length), deep = before.split(">").length - 1;
    if (open && deep < open.deep) open = null;      // the quote is over, and its code with it
    if (open) {
      const end = line.replace(/^[\s>]*/, "").trimEnd(), { mark } = open;
      if (end.startsWith(mark) && !end.replaceAll(mark[0]!, "")) open = null;
      return "";
    }
    const mark = rest.match(/^(?:`{3,}(?=[^`]*$)|~{3,}|\$\$(?=\s*$))/)?.[0];
    if (!mark) return line;
    open = { mark, deep };
    return "";
  }).join("\n").replace(/(`+)[^`\n]+\1/g, "");
}
/** The keys of the papers a note cites, each once. */
export function citedIn(note: string): string[] {
  if (!note.includes("@")) return [];
  return [...new Set([...uncoded(note).matchAll(/(?<!\\)\[[^[\]\n]*@[^[\]\n]*\](?![([])/g)].flatMap((m) => readCitation(m[0]) ?? []).map((c) => c.key))];
}
/** A paper as it's named in a sentence: "Schotter et al., 2014". */
export function inText(p: Pick<Paper, "authors" | "year" | "title">, how: Partial<Cited> = {}): string {
  const names = p.authors.map((a) => a.family || a.given), short = p.title.split(/[:.?!]\s/)[0]!;
  const who = names.length > 2 ? `${names[0]} et al.` : names.length ? names.join(" & ") : `“${short.length > 40 ? `${short.slice(0, 40).replace(/\s+\S*$/, "")}…` : short}”`;
  return [how.bare ? "" : who, p.year || "n.d."].filter(Boolean).join(", ");
}
