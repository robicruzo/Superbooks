/** What's read aloud of a section, sentence by sentence. The page and the server both work it out from the book, so that they agree. */
import { NOTE, sentences } from "./sentences";
import type { Block, Book, Run, Section, TextBlock } from "./types";

/** A sentence: the stretch of text it's in, where it begins and ends there, and the words to say. "rest" is the pause after it, in seconds.
 *  The section's title has no stretch of its own, so its "b" is empty. */
export interface Line { b: string; s: number; e: number; say: string; rest: number }

export const VOICES = [["bf_emma", "Emma"], ["bm_george", "George"], ["bm_fable", "Fable"], ["af_heart", "Heart"], ["am_michael", "Michael"]] as const;
export type VoiceName = (typeof VOICES)[number][0];
/** How a name or a word is said: [as it's written, as it sounds]. */
export type Said = [name: string, sounds: string];
export interface Choice { voice: VoiceName; said: Said[] }
export interface VoiceState extends Choice { on: boolean; /** It could be turned on here. */ can: boolean }

const SENTENCE = 0.28, PARAGRAPH = 0.6, HEADING = 0.8;

/** A paragraph's text with the numbers of its notes masked. It stays as long as it was. */
export function masked(runs: Run[]): string {
  let out = "";
  for (const [t, marks] of runs) {
    const note = /\bsup\b/.test(marks) && t.trim().length < 8 && (/\b(?:term|to|go|out):/.test(marks) || /^[\d\s*†‡§¶,–]+$/.test(t) && /(?:[.,;:!?”’"')\]…]|\p{L}{3})\s*$/u.test(out));
    out += note ? t.replace(/[^.,;:?!]/g, NOTE) : t;
  }
  return out.replace(/\[\d{1,3}\]/g, (m) => NOTE.repeat(m.length));
}

/** Accents, and the marks that stand for sounds English doesn't have, would be stumbled over. */
const bare = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").replace(/[ʿʾʻʼ]/g, "").normalize("NFC");

const VALUE: Record<string, number> = { I: 1, V: 5, X: 10, L: 50 };
/** A Roman numeral's number, or 0. Those with C, D or M are more often something else. */
const roman = (s: string) => (/^(?:X{0,3}|XL|LX{0,3})(?:IX|IV|V?I{0,3})$/i.test(s) ? [...s.toUpperCase()].reduce((n, c, i, all) => n + (VALUE[c]! < (VALUE[all[i + 1]!] ?? 0) ? -1 : 1) * VALUE[c]!, 0) : 0);
const NTH = " First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth Thirteenth Fourteenth Fifteenth Sixteenth Seventeenth Eighteenth Nineteenth".split(" "), TENS = ["Twent", "Thirt", "Fort", "Fift", "Sixt", "Sevent", "Eight"];
const nth = (n: number) => NTH[n] ?? `${TENS[Math.floor(n / 10) - 2]}${n % 10 ? `y-${NTH[n % 10]!.toLowerCase()}` : "ieth"}`;
/** "Part II" is part two. Anything else with a capital is taken for a name: "Henry the Eighth". */
const PARTED = /(?<![\p{L}\p{N}])(vol|volume|book|part|chapter|chap|ch|section|sec|act|scene|canto|title|article|appendix|table|figure|fig|plate|phase|stage|type|class|level|war|mark|vatican|apollo|bowl|annex|no)(s?\.? )([IVXL]+(?:(?:, | and | or | to |[–-])[IVXL]+)*)(?![\p{L}\p{N}]|[’'][\p{L}])/giu;
/** With one letter, it's only a numeral after the name of a king or a pope: "John V. Lindsay", "Malcolm X", "When I". */
const CROWNED = /^(?:Henry|Elizabeth|Charles|James|George|William|Wilhelm|Francis|Franz|Joseph|Napoleon|Nicholas|Alexander|Peter|Leopold|Frederick|Philip|Louis|Edward|Mary|Selassie|Justinian|Constantine|Ferdinand|Leo|Pius|Paul|Benedict|Clement|Gregory|Innocent|Urban|Menelik|Iyasu|Darius|Xerxes|Selim|Suleiman|Mehmed|Murad|Christian|Gustav|Alfonso|Pedro|Carlos|Umberto|Emmanuel)$/i;
/** What stands before a ruler. Anyone else with one letter at the end has an initial, and the surname is in the next sentence: "William I. | Thomas". */
const RULER = /(?<!\p{L})(?:of|by|under|after|before|from|king|queen|emperor|empress|tsar|pope|duke|sultan|kaiser|afterwards|haile) $/iu;
function numerals(t: string): string {
  const mixed = /\p{Ll}/u.test(t);
  return t
    .replace(PARTED, (m, part: string, gap: string, all: string) => (all === "I" && !/^\p{Lu}/u.test(part) || all.split(/, | and | or | to |[–-]/).some((n) => !roman(n)) ? m : part + gap + all.replace(/[IVXL]+/gi, (n) => String(roman(n) || n))))
    .replace(/(?<![\p{L}\p{N}])(\p{Lu}[\p{L}’'-]*\p{L}) ([IVXL]+)(?![\p{L}\p{N}]|\. ?\p{Lu}|[’'](?:m|d|ve|ll)(?!\p{L})| (?:am|have|think|know|love|want|see|wish|believe|hope|feel|mean|say|remember|like|need|can|do)(?!\p{L}))/gu, (m, name: string, n: string, at: number) => (!roman(n) || n.length < 2 && /^\.\P{L}*$/u.test(t.slice(at + m.length)) && !RULER.test(t.slice(0, at)) || (n.length < 2 || /^X(?:L|XX?)$/.test(n)) && !CROWNED.test(name) ? m : mixed && /^\p{Lu}{2,}$/u.test(name) ? `${name} ${roman(n)}` : `${name} the ${nth(roman(n))}`))
    .replace(/(?<![\p{L}\p{N}])[IVX]{2,}(?= (?:century|centuries|Corps|Army|Congress)(?!\p{L}))/gu, (n) => (roman(n) ? nth(roman(n)) : n))
    // The number of a part, at its beginning: "IV" or "II. The War".
    .replace(/^(?:[IVXL]+(?=[.:]?$)|[IVXL]{2,}(?=[.:] )|I(?=[.:] (?!\p{Lu}\.)))/u, (n) => String(roman(n) || n));
}
const FULL: Record<string, string> = { ch: "chapter", chap: "chapter", vol: "volume", fig: "figure", no: "number", sec: "section", n: "note", p: "page", b: "born", d: "died", r: "reigned" };
const UNIT: Record<string, string> = { km: "kilometre", cm: "centimetre", mm: "millimetre", kg: "kilogram", ha: "hectare", "km/h": "kilometre", mph: "mile", "km²": "square kilometre", "°C": "degree", "°F": "degree" };
const AFTER: Record<string, string> = { "km/h": " an hour", mph: " an hour", "°C": " Celsius", "°F": " Fahrenheit" };
/** What's written short, said in full. */
function unfolded(t: string): string {
  return t
    .replace(/§§?\s*(?=\d)/g, "section ").replace(/(?<!\p{L})(?:pp|nn)\. ?(?=\d)/gu, (m) => (m[0] === "p" ? "pages " : "notes "))
    .replace(/(?<![\p{L}\p{N}.])(chap|ch|vol|fig|no|sec|n|p)(s?)\. ?(?=\d)/giu, (_, a: string, s: string) => { const w = FULL[a.toLowerCase()]!; return `${/^\p{Lu}/u.test(a) ? w[0]!.toUpperCase() + w.slice(1) : w}${s} `; })
    .replace(/(?<=[(,;] ?)([bdr])\. ?(?=\d{3,4}(?!\d))/g, (_, a: string) => `${FULL[a]} `).replace(/(?<![\p{L}.])ca?\. ?(?=\d{2,4}(?!\d))/gu, "about ").replace(/(?<!\p{L})([Cc])f\. /gu, (_, c: string) => `${c}ompare `)
    // 1914–18, 1904–05, and any other numbers with a dash for "to".
    .replace(/(?<![\d–-])(1\d|20)(\d\d)[–-](\d\d)(?![\d–-])/g, (m, c: string, a: string, b: string) => (b > a ? `${c}${a} to ${b[0] === "0" ? c : ""}${b}` : m))
    .replace(/(?<![\d–-])(1\d{3}|20\d\d)-(?=(?:1\d{3}|20\d\d)(?![\d–-]))/g, "$1 to ").replace(/(?<=\d)–(?=\d)/g, " to ")
    .replace(/(?<![\d.,])([\d.,]*\d)( ?)(km\/h|km²|km|cm|mm|kg|ha|mph|°C|°F)(?![\p{L}\p{N}/²])/gu, (_, n: string, gap: string, u: string) => `${n} ${UNIT[u]}${n === "1" || u === "mm" && !gap ? "" : "s"}${AFTER[u] ?? ""}`)
    .replace(/ ?([<>≤≥=]) ?(?=[-−]?\.?\d)/g, (_, c: string) => ` ${{ "<": "less than", ">": "more than", "≤": "at most", "≥": "at least", "=": "equals" }[c]} `);
}

/** The words as they're said. Empty if there are none a voice could read. */
export function spoken(text: string): string {
  let t = bare(text.replaceAll(NOTE, "")).replace(/https?:\/\/\S+/g, " ").replace(/[^\p{Script=Latin}\p{Script=Greek}\p{N}\p{P}\p{S}\s]/gu, " ")
    .replace(/[■•*_|]/g, " ").replace(/\(\s*\)|\[\s*\]/g, " ").replace(/\s+/g, " ").replace(/ (?=[.,;:?!](?!\d))/g, "").trim();
  if (!/[\p{Script=Latin}\p{Script=Greek}\p{N}]/u.test(t)) return "";
  // A heading in capitals would be spelled out, letter by letter.
  if (/\p{Lu}{4}/u.test(t) && !/\p{Ll}/u.test(t) && /\p{L}\P{L}+\p{L}/u.test(t)) return unfolded(numerals(t).toLowerCase().replace(/(?<![\p{L}\p{N}’'])\p{L}/gu, (c) => c.toUpperCase()));
  return unfolded(numerals(t));
}

/** The same for two ways of writing a name that are said alike. */
export const alike = (name: string) => bare(name).trim().toLowerCase();

/** Words as they were said, each with when it begins, in seconds. */
export type Timed = [word: string, at: number][];
/** What came as times, or none if it's anything else. The sentence can be read without them. One that's out of order is left out. */
export function timed(x: unknown): Timed {
  if (!Array.isArray(x) || !x.every((w) => Array.isArray(w) && w.length === 2 && typeof w[0] === "string" && Number.isFinite(w[1]))) return [];
  let last = 0;
  return (x as Timed).filter(([, at], i) => { const next = x[i + 1]?.[1] ?? Infinity; if (at < last || at > next && next >= last) return false; last = at; return true; });
}
/** Where to go on after a long pause: a few words back, but no more than two seconds. */
export const rejoin = (words: Timed, now: number): number => words.find(([w, t]) => t >= now - 2 && t <= now && /[\p{L}\p{N}]/u.test(w))?.[1] ?? now;
/** Where in a sentence those words are, and when. The two are laid side by side so that as much as possible agrees.
 *  What's said in another way than it's written, like "VIII" or a name you've corrected, has the time of what was heard in its place. */
export function places(text: string, words: Timed): [place: number, at: number][] {
  const flat = (s: string) => bare(s).toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  let all = "", last = -2, i = 0;
  const from: number[] = [], begins: boolean[] = [];
  for (const c of text) {
    const f = flat(c);
    if (f) { for (let k = 0; k < f.length; k++) { from.push(i); begins.push(!k && last !== i - 1); } all += f; }
    if (f || /[\p{M}’'ʿʾʻʼ]/u.test(c)) last = i + c.length - 1;
    i += c.length;
  }
  const said = words.map(([w, at]) => ({ w: flat(w), at })).filter(({ w }) => w), wide = all.length + 1;
  // How much agrees from a word and a letter on. Right after the word before, one may be in the middle of another: "n’t".
  const best = [0, 1].map(() => new Uint16Array((said.length + 1) * wide));
  const fits = (j: number, o: number, on: number) => (begins[o] || on) && all.startsWith(said[j]!.w, o) ? 2 * said[j]!.w.length - (begins[o + said[j]!.w.length] === false ? 1 : 0) + best[1]![(j + 1) * wide + o + said[j]!.w.length]! : -1;
  for (let j = said.length - 1; j >= 0; j--) for (let o = all.length - 1; o >= 0; o--) for (const on of [0, 1]) best[on]![j * wide + o] = Math.max(fits(j, o, on), best[0]![(j + 1) * wide + o]!, best[0]![j * wide + o + 1]!);
  const out: [number, number][] = [];
  let j = 0, o = 0, on = 0, lost: number[] = [], missed: number[] = [];
  const fill = () => { if (lost.length) missed.forEach((at, k) => out.push([from[at]!, said[lost[Math.floor(k * lost.length / missed.length)]!]!.at])); lost = []; missed = []; };
  const pass = () => { if (begins[o] && /[\p{Script=Latin}\p{Script=Greek}\p{N}]/u.test(all[o]!)) missed.push(o); o++; };
  while (j < said.length && o < all.length) {
    const now = best[on]![j * wide + o]!;
    if (now && fits(j, o, on) === now) { fill(); out.push([from[o]!, said[j]!.at]); o += said[j]!.w.length; j++; on = 1; continue; }
    if (best[0]![j * wide + o + 1] === now) pass(); else lost.push(j++);
    on = 0;
  }
  while (o < all.length) pass();
  while (j < said.length) lost.push(j++);
  fill();
  return out;
}

const quoted = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** The names replaced by how they sound, whatever their accents and capitals, and with an "s" too. The longest go first. */
export function pronounced(text: string, said: Said[]): string {
  const sounds = new Map(said.map(([name, s]) => [alike(name), { s, loud: /^\p{Lu}{2,}$/u.test(name.trim()) }]));
  const names = [...sounds.keys()].filter(Boolean).sort((a, b) => b.length - a.length);
  if (!names.length) return text;
  return text.replace(new RegExp(`(?<![\\p{L}\\p{N}])(${names.map(quoted).join("|")})(s?)(?![\\p{L}\\p{N}])`, "giu"), (m, name: string, s: string) => {
    const is = sounds.get(name.toLowerCase());
    // "us" isn't "US", and "as" isn't more than one "a".
    return !is || is.loud && name !== name.toUpperCase() || s && name.length < 3 ? m : is.s + s;
  });
}

const whole = (s: string) => (/[.?!…:;][”’"')\]]*$/.test(s) ? s : `${s}.`);

function read(b: TextBlock): Line[] {
  const heading = b.t === "h2" || b.t === "h3", text = masked(b.r), mark = b.mk && /[\p{L}\p{N}]/u.test(b.mk) ? `${b.mk.replace(/[()]/g, "").replace(/\.$/, "")}. ` : "";
  if (b.r.every(([t, m]) => m.includes("math:") || !t.trim())) return [];
  const all: [number, number][] = heading ? [[text.length - text.trimStart().length, text.trimEnd().length]] : sentences(text);
  const out = all.flatMap(([s, e]) => { const say = spoken(text.slice(s, e)); return say ? [{ b: b.id, s, e, say, rest: SENTENCE }] : []; });
  if (!out.length) return [];
  out[0]!.say = mark + out[0]!.say;
  out.at(-1)!.say = whole(out.at(-1)!.say);
  out.at(-1)!.rest = heading ? HEADING : PARAGRAPH;
  return out;
}

/** Pictures, tables, code, equations and notes are passed over, and so is what's there to be done or uncovered: exercises, proofs and solutions. */
function blocks(all: Block[]): Line[] {
  return all.flatMap((b): Line[] => {
    if (b.t === "box") {
      if (["exercise", "proof", "solution", "skills"].includes(b.kind)) return [];
      const title = spoken(b.title);
      return [...title ? [{ b: `${b.id}:title`, s: 0, e: 0, say: whole(title), rest: HEADING }] : [], ...blocks(b.blocks)];
    }
    return (b.t === "p" || b.t === "h2" || b.t === "h3" || b.t === "attrib") && !b.fn && !b.eq ? read(b) : [];
  });
}

export function script(book: Book, id: string): Line[] {
  const chapter = book.chapters.find((c) => c.sections.some((s) => s.id === id)), section = chapter?.sections.find((s) => s.id === id);
  if (!chapter || !section) return [];
  const body = blocks(section.blocks);
  if (!body.length) return [];
  const first = chapter.sections[0] === section;
  const titles = [...new Set(first ? [chapter.label, chapter.title, section.title] : [section.title])].map(spoken).filter(Boolean);
  const epigraph = (first && chapter.epigraph || []).flatMap(({ q, by }) => [...sentences(masked(q)).map(([s, e]) => masked(q).slice(s, e)), masked(by)]).map(spoken).filter(Boolean);
  return [
    ...titles.length ? [{ b: "", s: 0, e: 0, say: titles.map(whole).join(" "), rest: HEADING }] : [],
    ...epigraph.map((say) => ({ b: "epigraph", s: 0, e: 0, say: whole(say), rest: PARAGRAPH })), ...body];
}

/** What's outside the book proper and yet meant to be read through. */
const PROSE = /\b(?:introduct|preface|foreword|afterword|prologue|epilogue|postscript|translator)/i;
/** Unless it's only notes on that, or the like: "Translator’s Notes", but not "Translator’s Note". */
const ASIDE = /^(?:end)?notes\b|\b(?:notes|index|bibliography|references)$/i;
/** The sections one after another. An index isn't one, nor are the notes or a bibliography, though each can be listened to by itself. */
function beside(book: Book, id: string, by: 1 | -1): Section | undefined {
  const all = book.chapters.flatMap((c) => c.sections.map((s) => ({ s, reads: !s.extra || PROSE.test(`${c.title} ${s.title}`) && ![c.title, s.title].some((t) => ASIDE.test(t.trim())) }))), at = all.findIndex(({ s }) => s.id === id);
  const reads = ({ s, reads }: (typeof all)[number]) => reads && script(book, s.id).length > 0;
  return at < 0 ? undefined : (by > 0 ? all.slice(at + 1).find(reads) : all.slice(0, at).findLast(reads))?.s;
}
export const following = (book: Book, id: string) => beside(book, id, 1);
export const preceding = (book: Book, id: string) => beside(book, id, -1);
