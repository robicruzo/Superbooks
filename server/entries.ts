/** Dictionary entries as text: telling their parts apart. */
export interface Sense { pos: string; def: string; eg: string }
export interface Definition { word: string; say: string; senses: Sense[] }

const KINDS = "plural noun|proper noun|noun|auxiliary verb|modal verb|verb|adjective|adverb|pronoun|preposition|conjunction|exclamation|predeterminer|determiner|contraction|abbreviation|combining form|cardinal number|ordinal number|prefix|suffix";

/** The word an entry is about. It's usually given twice, the second time in syllables: "fallacy fal·la·cy". */
function heading(text: string): string {
  for (let i = text.indexOf(" "); i > 0 && i < 60; i = text.indexOf(" ", i + 1)) {
    const head = text.slice(0, i), rest = text.slice(i + 1).replace(/^\d+ /, "");
    const again = rest.slice(0, 3 * i).replaceAll("·", "");
    if (again.startsWith(head) && (rest.slice(0, 2 * i).includes("·") || head.includes(" ") && !head.includes("|")) && !/^[\p{L}]/u.test(again.slice(head.length))) return head;
  }
  return text.match(new RegExp(`^(.+?)(?: \\d+)?(?= \\||(?: \\(.*?\\))? (?:${KINDS})\\b)`))?.[1] ?? "";
}

/** An entry comes as one run of text, so its parts are told apart by their punctuation. */
export function parse(text: string): Definition | null {
  const word = heading(text);
  const say = text.slice(word.length).replace(/\([^()]*\|[^()]*\)/g, "").match(/^[^|:]{0,60}\| ([^|:;]{1,60}?) \|/)?.[1]?.split(",")[0]!.trim() ?? "";
  const body = text.slice(word.length).split(/ (?:ORIGIN|DERIVATIVES|PHRASES|PHRASAL VERBS|USAGE) /)[0]!;
  const first = body.match(new RegExp(`(?:${KINDS})\\b`));
  if (!word || !first || first.index! > 160) return null;
  const starts = [{ at: first.index!, pos: first[0] }];
  for (const m of body.matchAll(new RegExp(`(?<=[.?!\\])] )(${KINDS})(?= [[(\\da-z])`, "g"))) if (m.index > first.index!) starts.push({ at: m.index, pos: m[0] });

  const senses: Sense[] = [];
  starts.forEach(({ at, pos }, i) => {
    let part = body.slice(at + pos.length, starts[i + 1]?.at).trim();
    // Inflections and pronunciations: "(plural fallacies)", "(past; ran | ran |)", "| mous |".
    for (let was = ""; was !== part;) {
      was = part;
      part = part.replace(/^\((?:(?:[^()]|\([^()]*\))*\|(?:[^()]|\([^()]*\))*|(?:also|plural|past|present|comparative|superlative|[,;])[^()]*|[\w'’-]+)\)\s*/, "").replace(/^\|[^|]*\|\s*|^\| /, "");
    }
    const cuts = [0];
    for (let n = 1, from = 0; ; n++) {
      const m = part.slice(from).match(new RegExp(n === 1 ? "^(?:\\[[^\\]]*\\] )?1 " : `(?<=[.?!)\\]’”] )${n} (?=\\S)`));
      if (!m) break;
      cuts.push(from + m.index!); from += m.index! + m[0].length;
    }
    cuts.map((c, k) => part.slice(c, cuts[k + 1])).flatMap((x) => x.split(/(?:^|\s)• /)).forEach((x) => {
      x = x.trim().replace(/^(\[[^\]]*\] ?)?\d+ /, "").replace(/^\[[^\]]*\]\s*/, "").replace(/^\((?:also|plural) [^()]*\)\s*/, "");
      const colon = x.search(/:(?= )/);
      const def = (colon < 0 ? x : x.slice(0, colon)).replace(/\s*\[[^\]]*\]\s*/g, " ").trim().replace(/\.$/, "");
      const eg = colon < 0 ? "" : x.slice(colon + 1).split(/ ?\| /)[0]!.replace(/^\s*(\[[^\]]*\] ?:?)?\s*/, "").replace(/\s*\[[^\]]*\]\s*$/, "").replace(/\.$/, "").trim();
      if (/\w{2}/.test(def)) senses.push({ pos, def, eg });
    });
  });
  return senses.length ? { word, say, senses: senses.slice(0, 12) } : null;
}

/** A card's meaning, which may be a whole entry pasted from a dictionary: "(noun) a cleft in the ground; a gap". */
export function tidy(word: string, back: string): Pick<Definition, "say"> & Sense {
  const text = back.replace(/\s+/g, " ").replace(/^[–—-] /, "").trim();
  if (!text || /^\[not found\b/i.test(text)) return { say: "", pos: "", def: "", eg: "" };
  // Merriam-Webster's kinds are in brackets, and a bar comes before each new one.
  const kind = text.match(new RegExp(`^\\((${KINDS})\\) ?`));
  if (kind || / \| \(/.test(text) && !/^[^(]*\|[^(]*\|/.test(text)) return { say: "", pos: kind?.[1] ?? "", def: text.slice(kind?.[0].length ?? 0).replaceAll(" | (", "; (").replace(/ ?\.$/, ""), eg: "" };
  // The Mac's: "| sound | noun …", perhaps with the word in front, or without the first bar.
  const spaced = text.replace(new RegExp(`\\b(${KINDS})(\\d|a) `, "g"), "$1 $2 ");
  const lead = new RegExp(`^(?:${KINDS})\\b`).test(spaced) ? null : spaced.match(/^(?:[\w' -]{0,30}\| ?)?([^|:;(]{1,60}?|[^|:;]*?\([^()|]{1,4}\)[^|:;]*?) \| ?/), rest = spaced.slice(lead?.[0].length ?? 0);
  if (new RegExp(`^(?:\\((?:[^()]|\\([^()]*\\))*\\) )?(?:${KINDS})\\b`).test(rest)) {
    const d = parse(`${word} ${lead ? `| ${lead[1]} | ` : ""}${rest}`);
    if (d) {
      const pos = d.senses[0]!.pos;
      return { say: d.say, pos, def: d.senses.slice(0, 3).map((x, i, all) => (x.pos !== (all[i - 1]?.pos ?? pos) ? `(${x.pos}) ` : "") + x.def).join("; "), eg: d.senses.find((x) => x.eg)?.eg ?? "" };
    }
  }
  // "an uncertain belief: they were working on it", but not Merriam-Webster's "shabby : worn".
  const eg = text.match(/^([^:]{8,}[^\s:]): (?=\S+ \S+ )(.*)$/);
  return { say: "", pos: "", def: (eg?.[1] ?? text).replace(/ ?\.$/, ""), eg: eg?.[2]!.split(" | ")[0]!.replace(/\.$/, "") ?? "" };
}
