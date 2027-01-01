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
function masked(runs: Run[]): string {
  let out = "";
  for (const [t, marks] of runs) {
    const note = /\bsup\b/.test(marks) && t.trim().length < 8 && (/\b(?:term|to|go|out):/.test(marks) || /^[\d\s*†‡§¶,–]+$/.test(t) && /(?:[.,;:!?”’"')\]…]|\p{L}{3})\s*$/u.test(out));
    out += note ? t.replace(/[^.,;:?!]/g, NOTE) : t;
  }
  return out.replace(/\[\d{1,3}\]/g, (m) => NOTE.repeat(m.length));
}

/** Accents, and the marks that stand for sounds English doesn't have, would be stumbled over. */
const bare = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").replace(/[ʿʾʻʼ]/g, "").normalize("NFC");

/** The words as they're said. Empty if there are none a voice could read. */
export function spoken(text: string): string {
  let t = bare(text.replaceAll(NOTE, "")).replace(/https?:\/\/\S+/g, " ").replace(/[^\p{Script=Latin}\p{Script=Greek}\p{N}\p{P}\p{S}\s]/gu, " ")
    .replace(/§§?\s*(?=\d)/g, "section ").replace(/\bpp\. ?(?=\d)/g, "pages ").replace(/\bp\. ?(?=\d)/g, "page ")
    .replace(/[■•*_|]/g, " ").replace(/\(\s*\)|\[\s*\]/g, " ").replace(/\s+/g, " ").replace(/ (?=[.,;:?!](?!\d))/g, "").trim();
  if (!/[\p{Script=Latin}\p{Script=Greek}\p{N}]/u.test(t)) return "";
  // A heading in capitals would be spelled out, letter by letter.
  if (/\p{Lu}{4}/u.test(t) && !/\p{Ll}/u.test(t) && /\p{L}\P{L}+\p{L}/u.test(t)) t = t.toLowerCase().replace(/(?<![\p{L}’'])\p{L}/gu, (c) => c.toUpperCase());
  return t;
}

/** The same for two ways of writing a name that are said alike. */
export const alike = (name: string) => bare(name).trim().toLowerCase();

/** Words as they were said, each with when it begins, in seconds. */
export type Timed = [word: string, at: number][];
/** What came as times, or none if it's anything else. The sentence can be read without them. */
export const timed = (x: unknown): Timed => (Array.isArray(x) && x.every((w) => Array.isArray(w) && w.length === 2 && typeof w[0] === "string" && Number.isFinite(w[1])) ? x : []);
/** Where to go on after a long pause: a few words back, but no more than two seconds. */
export const rejoin = (words: Timed, now: number): number => words.find(([w, t]) => t >= now - 2 && t <= now && /[\p{L}\p{N}]/u.test(w))?.[1] ?? now;
/** Where in a sentence those words are. One that's said in another way than it's written is passed over. */
export function places(text: string, words: Timed): [place: number, at: number][] {
  const flat = (s: string) => bare(s).toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  let all = "", last = -1;
  const from: number[] = [], begins: boolean[] = [];
  let i = 0;
  for (const c of text) {
    const f = flat(c);
    if (f) { for (let k = 0; k < f.length; k++) { from.push(i); begins.push(!k && last !== i - 1); } all += f; }
    if (f || /[\p{M}’'ʿʾʻʼ]/u.test(c)) last = i + c.length - 1;
    i += c.length;
  }
  const out: [number, number][] = [];
  let at = 0;
  for (const [word, time] of words) {
    const w = flat(word);
    if (!w) continue;
    let to = all.indexOf(w, at);
    // Right after the one before, it may be in the middle of a word: "n’t".
    while (to > at && !begins[to]) to = all.indexOf(w, to + 1);
    if (to < 0 || to > at + 40) continue;
    out.push([from[to]!, time]);
    at = to + w.length;
  }
  return out;
}

const quoted = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** The names replaced by how they sound, whatever their accents and capitals. The longest go first. */
export function pronounced(text: string, said: Said[]): string {
  const sounds = new Map(said.map(([name, s]) => [alike(name), s]));
  const names = [...sounds.keys()].filter(Boolean).sort((a, b) => b.length - a.length);
  if (!names.length) return text;
  return text.replace(new RegExp(`(?<![\\p{L}\\p{N}])(?:${names.map(quoted).join("|")})(?![\\p{L}\\p{N}])`, "giu"), (m) => sounds.get(m.toLowerCase()) ?? m);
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
/** The section to go on to. An index isn't one, nor are the notes or a bibliography, though each can be listened to by itself. */
export function following(book: Book, id: string): Section | undefined {
  const all = book.chapters.flatMap((c) => c.sections.map((s) => ({ s, reads: !s.extra || PROSE.test(`${c.title} ${s.title}`) && ![c.title, s.title].some((t) => ASIDE.test(t.trim())) }))), at = all.findIndex(({ s }) => s.id === id);
  return at < 0 ? undefined : all.slice(at + 1).find(({ s, reads }) => reads && script(book, s.id).length > 0)?.s;
}
