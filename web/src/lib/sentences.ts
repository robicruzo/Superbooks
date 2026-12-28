/** Stands in for a note's number, which belongs to the sentence before it: "care.4 Since then". */
export const NOTE = "\u2060";

// Short forms, whose period doesn't end a sentence.
const NEVER = new Set("dr mr mrs ms messrs prof rev capt lt sgt gov sen pres st mt mme mlle pp ed eds trans tr vol vols figs ch chs chap ff cf viz ca vs v e.g i.e eg ie nn ll op cit ibid approx esp incl repr pt pts bk dept univ assn jan feb apr aug sept oct nov".split(" "));
// Words of their own too: short only with a capital or a number after them ("Fig. 3", but "a work of art. The").
const EITHER = new Set("p n l c m art sec sect fig rep hon dec mar app col gen par para no nos".split(" "));
// Short, but a sentence may end with them, if a word that opens sentences comes next.
const MAYBE = new Set("al etc inc co corp ltd jr sr bros ph.d".split(" "));
const OPENS = /^(?:The|A|An|In|It|Its|But|And|Or|So|Yet|This|That|These|Those|There|Then|Thus|He|She|They|We|You|I|If|For|As|At|On|By|To|When|While|What|Why|How|Who|Where|Which|After|Before|Since|Because|Although|Though|However|Not|No|Nor|Now|One|Some|Many|Most|All|His|Her|Their|Our|My|From|With|Even|Here|Such|Of|Let|Is|Are|Was|Were|Do|Does|Did)(?![\w’'.])/;
const END = new RegExp(`(?:[.?!…]+(?:\\s?\\.)*|[።፧])[”’"')\\]»${NOTE}]*(?=\\s)`, "g");

/** Where each sentence of a paragraph begins and ends. */
export function sentences(text: string): [number, number][] {
  const out: [number, number][] = [];
  let from = text.length - text.trimStart().length;
  for (const m of text.matchAll(END)) {
    const end = m.index + m[0].length;
    const next = text.slice(end).trimStart().replace(/^[“‘"'([«¿¡—–\s]+/, "");
    if (!next || !/^[\p{Lu}\p{Lo}\p{N}]/u.test(next)) continue;
    if (m[0].startsWith(".") && !/^\.[\s.]*\./.test(m[0]) && open(text.slice(from, m.index), m[0], next)) continue;
    if (/[”’"'»]$/.test(m[0]) && /^[ሀ-ፚ]/.test(text.slice(end).trimStart())) continue;      // Amharic says who spoke after the words: “…?” አለኝ
    if (!/\p{L}{2}|\p{Lo}/u.test(text.slice(from, end))) continue;         // "1." or "(a)" goes with what follows
    if (m[0][0] === "." && /\p{Lu}{2}/u.test(text.slice(from, end)) && !/\p{Ll}/u.test(text.slice(from, end)) && end - from < 30) continue;      // who speaks, in a play
    out.push([from, end]);
    from = end + (text.slice(end).length - text.slice(end).trimStart().length);
  }
  const last = text.trimEnd().length;
  if (last > from) out.push([from, last]);
  return out;
}

const count = (s: string) => s.split(/\s+/).filter(Boolean).length;

/** A long paragraph's sentences dealt into as few parts as the limit on words allows, of about the same length: [first, after the last].
 *  A sentence longer than the limit is a part of its own. */
export function portions(text: string, all: [number, number][], max: number): [number, number][] {
  const words = all.map(([s, e]) => count(text.slice(s, e)));
  const deal = (limit: number) => {
    const out: [number, number][] = [];
    let from = 0, sum = 0;
    words.forEach((n, i) => { if (i > from && sum + n > limit) { out.push([from, i]); from = i; sum = 0; } sum += n; });
    out.push([from, words.length]);
    return out;
  };
  const fewest = deal(max).length;
  let limit = Math.ceil(words.reduce((a, b) => a + b, 0) / fewest);
  while (limit < max && deal(limit).length > fewest) limit++;
  return deal(limit);
}

/** Whether the period after these words belongs to a short form, so that the sentence goes on. */
function open(before: string, stop: string, next: string): boolean {
  const word = before.match(/[\p{L}.]+$/u)?.[0] ?? "", low = word.toLowerCase();
  if (!word || stop.length > 1 && !/^\.\)/.test(stop)) return false;
  if (/^\p{Lu}$/u.test(word)) return !(OPENS.test(next) || word === "I" && /(?:War|Part|Chapter|Book|Act|Volume|\p{Ll}) I$/u.test(before));      // an initial: "J. Smith"
  if (NEVER.has(low)) return true;
  if (EITHER.has(low)) return /^\p{N}/u.test(next) || word !== low && low.length > 2;
  return (MAYBE.has(low) || /^(?:\p{L}+\.)+\p{L}$/u.test(word)) && !OPENS.test(next);
}

/** A character, or a formula, and where it stands on the screen. */
export interface Spot { s: number; l: number; t: number; h: number }
/** Where each line begins and ends: a new one starts where the text goes back to the left and down. */
export function rows(spots: Spot[], from: number, to: number): [number, number][] {
  const starts: number[] = [];
  let prev: Spot | undefined;
  for (const x of spots) {
    if (!prev || x.l <= prev.l + 0.5 && x.t + x.h / 2 > prev.t + prev.h / 2 + Math.min(x.h, prev.h) * 0.4) starts.push(x.s);
    prev = x;
  }
  return starts.map((s, i) => [i ? s : from, starts[i + 1] ?? to]);
}
