/** Books by their ISBN, from Open Library. Used by the server, and the page to tell an ISBN from other text. */
import { blankPaper, type Author, type Found } from "./papers";

/** Something written as an ISBN is, right or not. */
const shaped = (text: string) => text.trim().match(/^(?:isbn(?:[- ]?1[03])?\s*:?\s*)?(\d(?:[\s\u2010-\u2015-]?\d){8,11}[\s\u2010-\u2015-]?[\dx])$/i)?.[1]!.replace(/[^\dx]/gi, "").toUpperCase();
const check13 = (first12: string) => String((10 - [...first12].reduce((n, d, i) => n + Number(d) * (i % 2 ? 3 : 1), 0) % 10) % 10);

/** The ISBN in what was pasted, in its 13 digits. Null if it isn't one, or its last digit shows it was mistyped. */
export function isbnIn(text: string): string | null {
  const s = shaped(text);
  if (s?.length === 13) return /^97[89]\d+$/.test(s) && check13(s.slice(0, 12)) === s[12] ? s : null;
  if (s?.length !== 10) return null;
  const sum = [...s].reduce((n, d, i) => n + (d === "X" ? 10 : Number(d)) * (10 - i), 0), first = `978${s.slice(0, 9)}`;
  return sum % 11 ? null : first + check13(first);
}
/** Whether it was meant as an ISBN, but has a mistake in it. */
export const isbnGoneWrong = (text: string) => { const s = shaped(text); return !!s && (s.length === 10 || /^97[89]/.test(s)) && !isbnIn(text); };

/** "Abebe, Semahagn" is "Semahagn Abebe". */
export const person = (n: string) => { const m = n.match(/^([^,]+), ([^,]+)$/); return m && !/^(Jr|Sr|I{1,3}|IV|M\.?D|Ph\.?D)\b/i.test(m[2]!) ? `${m[2]} ${m[1]}` : n; };
/** A name in two parts. An institution's stays whole. */
export function nameOf(raw: string): Author {
  const n = person(raw);
  if (/,|\b(University|Institute|Bank|Press|Association|Committee|Commission|Department|Ministry|Office|Organi[sz]ation|Foundation|Cent(er|re)|Council|Society|Group|Inc)\b/i.test(n)) return { family: n, given: "" };
  // With a comma, it says itself where the surname ends: "García Márquez, Gabriel".
  if (n !== raw) { const [family, given] = raw.split(", "); return { family: family!, given: given! }; }
  const m = n.match(/^(.+?) ((?:(?:de|del|van|von|der|den|la|le|du|da|di|al|el|ibn|bin) )*\S+(?: (?:Jr|Sr|II|III|IV)\.?)?)$/);
  return m ? { family: m[2]!, given: m[1]! } : { family: n, given: "" };
}

/** A book's details, and what its title page says of who made it, since editors and translators are among the authors. */
export interface ByIsbn { found: Found; by: string }

/** What Open Library sends about a book, as it's kept here. Null if there's nothing to go by. */
export function fromLibrary(r: any, isbn: string): ByIsbn | null {
  const text = (v: unknown) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, 1000) : ""), main = text(r?.title), sub = text(r?.subtitle);
  if (!main) return null;
  const named = (list: unknown) => (Array.isArray(list) ? list : []).slice(0, 100).map((x) => text(x?.name)).filter(Boolean);
  return {
    found: {
      ...blankPaper(), kind: "book", isbn,
      title: sub && !main.toLowerCase().includes(sub.toLowerCase()) ? `${main}${/[?!:]$/.test(main) ? "" : ":"} ${sub}` : main,
      authors: [...new Set(named(r.authors))].map(nameOf), publisher: named(r.publishers)[0] ?? "",
      year: text(r.publish_date).match(/(?<!\d)(1[4-9]|20)\d\d(?!\d)/)?.[0] ?? "",
    },
    by: text(r.by_statement).replace(/\s+([;,.])/g, "$1"),
  };
}

/** Only the ISBN is sent. */
export async function lookUpBook(isbn: string): Promise<ByIsbn | "unknown" | "offline"> {
  try {
    const key = `ISBN:${isbn}`, r = await fetch(`https://openlibrary.org/api/books?bibkeys=${key}&format=json&jscmd=data`, { signal: AbortSignal.timeout(20_000) });
    if (!r.ok) return "offline";
    return fromLibrary((await r.json() as any)?.[key], isbn) ?? "unknown";
  } catch { return "offline"; }
}
