/** Turning a web page, or what was copied from one, into an article. */
import { countWords, lineText, type Draft, type Line } from "../../../server/draft";
import type { Run } from "../../../server/types";

const SITES: Record<string, string> = {
  "economist.com": "The Economist", "theatlantic.com": "The Atlantic", "ft.com": "Financial Times",
  "nytimes.com": "The New York Times", "bloomberg.com": "Bloomberg", "wsj.com": "The Wall Street Journal",
};
/** A library's address for a site, "www-example-org.ezp1.college.edu", is read as the site itself. */
function host(url: string): string {
  const at = URL.parse(url)?.hostname ?? "", through = at.match(/^(.+?)\.(?:ezp[\w-]*|[\w-]*proxy[\w-]*)\./)?.[1] ?? "";
  return (through.includes(".") ? through : through.includes("-") ? through.replace(/-+/g, ".") : at).replace(/^www\./, "");
}
/** The address on a line of its own, as Reader View has above the title: "example.org". */
export const domain = (s: string) => (/^(?:[a-z\d-]+\.)+[a-z]{2,}$/i.test(s.trim()) ? address(s) : null);
const known = (url: string) => Object.keys(SITES).find((s) => host(url) === s || host(url).endsWith(`.${s}`));
/** Where pages of other sites are kept. */
const ARCHIVE = /(^|\.)(archive\.(today|ph|is|org|li|md|vn|fo)|ghostarchive\.org|perma\.cc|webcache\.googleusercontent\.com)$/;
/** Whether two addresses can be of one site: "m.example.org" and "www.example.org". An archive can have a page of any. */
export function together(a: string, b: string): boolean {
  const whose = (url: string) => { const p = host(url).split("."); return p.slice(p.length > 2 && p.at(-1)!.length === 2 && p.at(-2)!.length <= 3 ? -3 : -2).join("."); };
  return ARCHIVE.test(host(a)) || ARCHIVE.test(host(b)) || whose(a) === whose(b);
}
/** Sites whose articles need a sign-in, so the link alone won't do. */
export const paywalled = (url: string) => !!known(url);

/** A link as typed or pasted, without what only tracks where it was found. */
export function address(typed: string): string | null {
  const url = URL.parse(/^https?:\/\//i.test(typed.trim()) ? typed.trim() : `https://${typed.trim()}`);
  if (!url || !/^https?:$/.test(url.protocol) || !/\.\w/.test(url.hostname) || /\s/.test(typed.trim())) return null;
  for (const k of [...url.searchParams.keys()]) if (/^(utm_\w+|at_\w+|fbclid|gclid|mc_\w+|smid|smtyp|partner|ref|referringSource|unlocked_article_code|accessToken|st|reflink|mod|srnd|taid|cmpid|campaign_id|emc|instance_id|segment_id|user_id|te|nl)$/i.test(k)) url.searchParams.delete(k);
  url.hash = "";
  return url.href;
}

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const iso = (y: string | number, m: number, d: string | number) => (m >= 1 && m <= 12 && +d >= 1 && +d <= 31 ? `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}` : "");
/** A date in an address or in a line of text: "/2026/12/24/", "Dec. 24, 2026", "December 24th 2026", "24 December 2026". */
export function dated(s: string): string {
  let m = s.match(/\b(20\d\d)[/-](\d\d)[/-](\d\d)(?!\d)/);
  if (m) return iso(m[1]!, +m[2]!, m[3]!);
  const month = "(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\\.?";
  if ((m = s.match(new RegExp(`\\b${month} (\\d{1,2})(?:st|nd|rd|th)?,? (20\\d\\d)\\b`, "i")))) return iso(m[3]!, MONTHS.indexOf(m[1]!.toLowerCase()) + 1, m[2]!);
  if ((m = s.match(new RegExp(`\\b(\\d{1,2})(?:st|nd|rd|th)? ${month},? (20\\d\\d)\\b`, "i")))) return iso(m[3]!, MONTHS.indexOf(m[2]!.toLowerCase()) + 1, m[1]!);
  return "";
}

const CHART = "Chart in the original";
/** Buttons and notices that sit among the paragraphs. */
export const junk = (s: string) => /^\[edit\]$|^(\p{Lu}[\p{L}.'’-]*\s){1,5}?\p{Lu}?[\p{L}.'’-]*\s?\/\s?(AP|AFP|Reuters|Getty|Bloomberg|EPA|Shutterstock|The New York Times|TNS|NPR|Redux|Alamy)\b.{0,40}$/u.test(s.trim()) || s.length < 170 && /^(advertisement|skip advertisement|skip to (main )?content|(share|save|gift|print|email|copy link|follow|comments?|subscribe|sign up|log in|menu|more|play|pause|listen|read more|see more|supported by|image|credit|photo|video|topics?|unlock|jump to comments section)( this)?( (full )?(article|story))?|share full article( \d+)?|listen to (this )?(article|story)\b.*|listen\W*[\d:.x]+.*|\d+ min(ute)?s?( read)?|\d+( ?[-–] ?\d+)? minutes?|save time by listening to our audio.*|your browser does not support.*|add .{2,40} on google.*|want more stories like this\?.*|enjoy more audio.*|[\d:]+ ?\/ ?[\d:]+)\.?$/i.test(s.trim());

const SKIP = "script, style, noscript, template, nav, form, button, input, select, textarea, svg, video, audio, iframe, object, dialog, img, picture, figcaption, [hidden], [aria-hidden='true'], [role='navigation'], [role='button']";
const BREAKS = /^(address|article|aside|blockquote|body|center|dd|details|div|dl|dt|figure|footer|h[1-6]|header|hr|html|li|main|ol|p|pre|section|summary|table|tbody|td|th|tr|ul)$/;

/** The text of a page in the shape a book has. Pictures are left out. */
export function lines(root: Element, base: string): Line[] {
  const out: Line[] = [];
  let runs: Run[] = [], shape: { t: "p" | "h2" | "h3"; mk?: string; in?: number } = { t: "p" };
  const tidy = (list: Run[]): Run[] => {
    const joined: Run[] = [];
    for (const [t, m] of list) {
      let text = t.replace(/[\s\u00a0]+/g, " ");
      if (!joined.length || joined.at(-1)![0].endsWith(" ")) text = text.replace(/^ /, "");
      if (!text) continue;
      if (joined.at(-1)?.[1] === m) joined.at(-1)![0] += text; else joined.push([text, m]);
    }
    const end = joined.at(-1);
    if (end && !(end[0] = end[0].trimEnd())) joined.pop();
    return joined;
  };
  function flush() {
    const r = tidy(runs);
    runs = [];
    if (!r.length) return;
    out.push({ ...shape, r: shape.t === "p" ? r : r.map(([t, m]) => [t, m.split(" ").filter((x) => x !== "b").join(" ")]) } as Line);
    delete shape.mk;      // only an item's first paragraph has the bullet
  }
  const marks = (el: Element, was: string): string => {
    const tag = el.localName, add = /^(i|em|cite)$/.test(tag) ? "i" : /^(b|strong)$/.test(tag) ? "b" : tag === "sup" ? "sup" : "";
    if (tag === "a") {
      const to = URL.parse(el.getAttribute("href") ?? "", base || undefined);
      if (to && /^https?:$/.test(to.protocol) && !(to.hash && to.href.split("#")[0] === base.split("#")[0])) return [was.replace(/\bout:\S+/, ""), `out:${to.href.replace(/["<>\s]/g, encodeURIComponent)}`].join(" ").trim();
    }
    return add && !was.split(" ").includes(add) ? `${was} ${add}`.trim() : was;
  };
  function walk(node: Node, m: string, at: { in: number; mk?: string }) {
    if (node.nodeType === 3) { runs.push([(node as Text).data, m]); return; }
    if (node.nodeType !== 1) return;
    const el = node as Element, tag = el.localName;
    if (el.matches(SKIP)) return;
    if (tag === "br") { if (/^\s*$/.test(runs.at(-1)?.[0] ?? "") && runs.length && runs.at(-1)![1] === "br") flush(); else runs.push([" ", "br"]); return; }
    if (tag === "table") {
      flush();
      const rows = [...el.querySelectorAll("tr")].filter((r) => r.closest("table") === el).map((r) => [...r.children].map((c) => { const keep = runs; runs = []; c.childNodes.forEach((n) => inline(n, "")); const cell = tidy(runs); runs = keep; return cell; })).filter((r) => r.some((c) => c.length));
      if (rows.length > 1 && rows.some((r) => r.length > 1) && rows.every((r) => r.every((c) => c.map(([t]) => t).join("").length < 300))) { out.push({ t: "table", rows }); return; }
    }
    if (!BREAKS.test(tag)) { el.childNodes.forEach((n) => walk(n, marks(el, m), at)); return; }
    flush();
    const before = shape;
    let next = at;
    if (tag === "blockquote") next = { in: at.in + 1 };
    if (tag === "li") {
      const list = el.parentElement, depth = at.in + (list?.parentElement?.closest("li") ? 1 : 0);
      next = { in: depth, mk: list?.localName === "ol" ? `${[...list.children].filter((c) => c.localName === "li").indexOf(el) + (Number(list.getAttribute("start")) || 1)}.` : "•" };
    }
    shape = { t: /^h[12]$/.test(tag) ? "h2" : /^h[3-6]$/.test(tag) ? "h3" : before.t !== "p" ? before.t : "p", ...(next.in && { in: next.in }), ...(tag === "li" ? { mk: next.mk } : before.mk && { mk: before.mk }) };
    const had = out.length;
    el.childNodes.forEach((n) => walk(n, m, { in: next.in }));
    flush();
    if (out.length > had) delete before.mk;
    shape = before;
  }
  const inline = (n: Node, m: string) => { if (n.nodeType === 3) runs.push([(n as Text).data, m]); else if (n.nodeType === 1 && !(n as Element).matches(SKIP)) { n.childNodes.forEach((c) => inline(c, marks(n as Element, m))); runs.push([" ", m]); } };
  walk(root, "", { in: 0 });
  flush();
  for (const b of out) if (b.t !== "table") for (const r of b.r) if (r[1] === "br") r[1] = "";
  return out.filter((b) => !junk(lineText(b))).map((b) => (b.t !== "table" && lineText(b) === CHART ? { t: "p", r: [[CHART, base ? `out:${base}` : "i"]] } : b));
}

/** Charts can't come along, so a line says where one was. */
function flagCharts(doc: Document) {
  for (const el of doc.querySelectorAll("figure, iframe, .datawrapper-embed, .flourish-embed")) {
    if (!el.isConnected || el.parentElement?.closest("figure")) continue;
    const says = [el.className, el.id, el.getAttribute("src"), el.getAttribute("title"), el.getAttribute("aria-label"), el.textContent?.slice(0, 400), ...[...el.querySelectorAll("img, iframe")].flatMap((i) => [i.getAttribute("alt"), i.getAttribute("src"), i.getAttribute("title")])].join(" ");
    if (!/\b(charts?|graphs?|infographics?|line graph|bar graph)\b|datawrapper|flourish|infogram|\bSources?: /i.test(says)) continue;
    const p = doc.createElement("p");
    p.textContent = CHART;
    el.replaceWith(p);
  }
}

/** Captions go with their pictures. */
function dropCaptions(doc: Document) {
  for (const el of doc.querySelectorAll('[class*="caption" i], [class*="credit" i]:not([class*="reader-"]), [data-testid*="caption" i]')) {
    let up = el.parentElement;
    for (let i = 0; i < 4 && up; i++, up = up.parentElement) if (up.querySelector("img, picture") || up.localName === "figure") break;
    if (up && (up.querySelector("img, picture") || up.localName === "figure") && (up.textContent ?? "").replace(/\s+/g, " ").length < 900) el.remove();
  }
}

const text = (el: Element | null | undefined) => el?.textContent?.replace(/\s+/g, " ").trim() ?? "";
const meta = (doc: Document, ...names: string[]) => names.map((n) => doc.querySelector(`meta[property="${n}"], meta[name="${n}"]`)?.getAttribute("content")?.trim()).find(Boolean) ?? "";
const byline = (s: string) => (/^https?:/.test(s) ? "" : s.replace(/\s+/g, " ").replace(/^\s*by\s+/i, "").replace(/[\s,|·•-]*(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,? )?(?:\p{L}{3,9}\.? \d{1,2},? 20\d\d|\d{1,2} \p{L}{3,9} 20\d\d).*$/iu, "").replace(/[\s,|·•-]+$/, "").slice(0, 200));
/** Without the title and author again at the top, or anything before them. */
function trimmed(blocks: Line[], title: string, author: string): Line[] {
  const at = blocks.slice(0, 15).findIndex((b) => title && lineText(b).toLowerCase() === title.toLowerCase());
  let out = at >= 0 ? blocks.slice(at + 1) : blocks;
  while (out[0] && out[0].t === "p" && lineText(out[0]).length < 200 && (author && byline(lineText(out[0])).toLowerCase() === author.toLowerCase() || (dated(lineText(out[0])) && lineText(out[0]).length < 60))) out = out.slice(1);
  return out;
}

function open(html: string, url: string): Document {
  const doc = new DOMParser().parseFromString(html, "text/html");
  if (url) { doc.querySelectorAll("base").forEach((b) => b.remove()); const base = doc.createElement("base"); base.href = url; doc.head.prepend(base); }
  return doc;
}
async function readable(doc: Document) {
  const { Readability } = await import("@mozilla/readability");
  const got = new Readability(doc.cloneNode(true) as Document, { charThreshold: 200 }).parse();
  return got?.content ? { ...got, root: new DOMParser().parseFromString(got.content, "text/html").body } : null;
}

export interface Clip extends Draft { words: number; /** Only the start seems to be there. */ cut: boolean; /** The link that was given or came along, when the text says it's from another site. It's left out. */ doubt?: string }

/** From a page fetched without signing in. */
export async function fromPage(html: string, url: string): Promise<Clip | null> {
  const doc = open(html, url);
  const data = [...doc.querySelectorAll('script[type="application/ld+json"]')].map((s) => s.textContent ?? "").join("\n");
  flagCharts(doc);
  dropCaptions(doc);
  const got = await readable(doc);
  if (!got) return null;
  const title = unbranded(got.title || text(doc.querySelector("h1")), got.siteName ?? "", siteName(url)), author = byline(got.byline ?? "");
  const blocks = trimmed(lines(got.root, url), title, author), words = countWords(blocks);
  const when = [got.publishedTime ?? "", meta(doc, "article:published_time", "datePublished", "date"), data.match(/"datePublished"\s*:\s*"([^"]+)"/)?.[1] ?? "", doc.querySelector("time[datetime]")?.getAttribute("datetime") ?? "", url].map(dated).find(Boolean) ?? "";
  const end = blocks.slice(-4).map(lineText).join(" ");
  const cut = words < 120 || /"isAccessibleForFree"\s*:\s*"?false/i.test(data) || /\b(subscribe|sign in|log in|register|subscription)\b.{0,60}\b(to (continue|keep|read)|for (full|unlimited))|\b(to continue|to keep) reading\b/i.test(end);
  return { url, title, author, site: siteName(url, got.siteName ?? ""), date: when, blocks, words, cut };
}

/** "The Year in Rivers | Example Magazine" without the magazine. */
function unbranded(title: string, ...sites: string[]): string {
  const m = title.trim().match(/^(.{8,}?)\s+[|–—-]\s+([^|–—]+)$/);
  return m && sites.some((s) => s && (s.toLowerCase().includes(m[2]!.toLowerCase()) || m[2]!.toLowerCase().includes(s.toLowerCase()))) ? m[1]! : title.trim();
}

export const siteName = (url: string, given = "") => SITES[known(url) ?? ""] ?? (given.trim() || host(url));

/** From what was copied: the whole page, the article alone, or Firefox's Reader View. */
export async function fromPaste(html: string, plain: string, url: string): Promise<Clip> {
  let title = "", author = "", when = "", from = "", doubt = "", blocks: Line[] = [];
  if (html.trim()) {
    // Reader View's first line names the site and links to the article.
    const line = new DOMParser().parseFromString(html, "text/html").querySelector(".reader-domain");
    from = domain(text(line)) ?? "";
    url ||= address(line?.getAttribute("href") ?? "") ?? "";
    if (from && url && !together(from, url)) { doubt = url; url = ""; }
    const doc = open(html, url);
    title = text(doc.querySelector(".reader-title")) || text(doc.querySelector("h1"));
    author = byline(text(doc.querySelector(".reader-credits")));
    when = dated(doc.querySelector("time[datetime]")?.getAttribute("datetime") ?? "");
    doc.querySelectorAll(".reader-domain, .reader-title, .reader-credits, .reader-estimated-time, .toolbar-container, .reader-toolbar").forEach((e) => e.remove());
    flagCharts(doc);
    dropCaptions(doc);
    blocks = lines(doc.body, url);
    // A whole page brings its menus along. Readability finds the article in it, unless what was copied is already just that.
    if (doc.querySelector("nav, footer, aside, form, [role='navigation']") || blocks.filter((b) => lineText(b).length < 40).length > blocks.length / 2) {
      const got = await readable(doc), found = got ? lines(got.root, url) : [];
      const prose = countWords(blocks.filter((b) => lineText(b).length > 80));
      if (countWords(found) > prose * 0.6) { blocks = found; author ||= byline(got!.byline ?? ""); }
    }
  }
  if (!blocks.length) {
    const parts = plain.replace(/\r\n?/g, "\n").split(/\n\s*\n/).length > 2 ? plain.replace(/\r\n?/g, "\n").split(/\n\s*\n/) : plain.split(/\r?\n/);
    blocks = parts.map((p) => p.replace(/\s+/g, " ").trim()).filter((p) => p && !junk(p)).map((p) => ({ t: "p", r: [[p, ""]] }));
  }
  const first = blocks[0] && domain(lineText(blocks[0]));
  if (first) { from ||= first; blocks = blocks.slice(1); if (url && !together(from, url)) { doubt = url; url = ""; } }
  if (!title && blocks[0] && lineText(blocks[0]).length < 160 && !/[.;,]$/.test(lineText(blocks[0]))) title = lineText(blocks[0]);
  const top = blocks.slice(0, 12).map(lineText).filter((s) => s.length < 200);
  author ||= byline(top.find((s) => /^by [A-Z]/i.test(s) && s.length < 120) ?? "");
  when ||= dated(url) || (top.map(dated).find(Boolean) ?? "");
  blocks = trimmed(blocks, title, author);
  return { url, title, author, site: siteName(url || from), date: when, blocks, words: countWords(blocks), cut: false, ...(doubt ? { doubt } : {}) };
}
