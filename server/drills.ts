/** The problems a primer works through: what each one asks, and its solution. */
import { plain } from "./texts";
import type { Block, Book, BoxBlock } from "./types";

export interface Drill {
  /** What it's marked under. A question with a solution for each of its parts has several, and they're marked together. */
  items: string[];
  chapter: string; section: string;
  /** An earlier question that this one goes on from. */
  before: Block[];
  asks: Block[]; solved: BoxBlock[];
  /** From an exam, or practice for one. */
  exam: boolean;
}

const solves = (b: Block | undefined) => b?.t === "box" && b.kind === "solution";
const headed = (b: Block | undefined) => b?.t === "h2" || b?.t === "h3";
/** What a question says. */
export const wordsIn = (blocks: Block[]): string => blocks.map((b) => (b.t === "box" ? wordsIn(b.blocks) : "r" in b ? plain(b.r) : "")).join(" ").trim();

/** What a solution answers: the text above it, up to a heading or the solution before. */
export function asked(blocks: Block[], at: number): Block[] {
  const out: Block[] = [];
  for (let i = at - 1; i >= 0 && out.length < 8; i--) {
    const b = blocks[i]!;
    if (headed(b) || solves(b)) break;
    out.unshift(b);
    // "1.2 A die is loaded..." begins a question. "(a) P(Y < 65)" and "1a." only begin a part of one.
    if (b.t === "box" || b.t === "p" && !b.mk && b.r[0]?.[1].split(" ").includes("b") && !/^\s*(\(a\)|\d+a\.)/.test(plain(b.r))) break;
  }
  return out;
}

/** The number of a question, such as "3.57", or of the one it goes on from. */
const numbered = (text: string) => text.match(/^(?:[A-Z]\w*\.? )?(\d+\.\d+)\b/)?.[1];
const named = (text: string) => text.match(/\b(?:[Ii]n|[Rr]edo|from|[Uu]sing) (?:(?:Exercise|Problem|[A-Z]{3}|Ott|the setting of) )*(\d+\.\d+)\b(?! (?:hours|minutes|days|years|feet|miles))/)?.[1];
/** Whether it only makes sense after the question before it: part (b), "in that model", or a few words that don't ask anything. */
const goesOn = (text: string) => /^(?:\(?\d*[b-h][.)]|And\b)/.test(text) || /\b(?:that model|[Cc]ontinuing|[Dd]o the same|[Tt]he same(?:,| (?:comparison|plot|data|setting|model|study|\w+ distribution)))\b/.test(text.slice(0, 70)) || text.length < 45 && !/[?=∼]/.test(text);

/** Every problem that can stand on its own, or with the one it goes on from. A list of answers to many short ones can't. */
export function drills(book: Book): Drill[] {
  const out: Drill[] = [], by = new Map<string, Drill>();
  for (const c of book.chapters) for (const s of c.sections) {
    let last: Drill | undefined;
    const look = (blocks: Block[], from: string) => blocks.forEach((b, i) => {
      if (b.t !== "box") return;
      if (!solves(b)) { look(b.blocks, b.from ?? from); return; }
      if (!b.ex) return;
      if (/^answers\b/i.test(b.title)) { last = undefined; return; }
      if (last && solves(blocks[i - 1]) && last.solved.includes(blocks[i - 1] as BoxBlock)) { last.items.push(`${b.ex}:`); last.solved.push(b); return; }
      let asks = asked(blocks, i);
      if (!asks.length && headed(blocks[i - 1])) asks = [blocks[i - 1]!];      // "Notes exercise: derive E(Y)"
      const text = wordsIn(asks), at = named(text), on = at && at !== numbered(text) ? by.get(at) : goesOn(text) ? by.get(numbered(text) ?? "") ?? last : undefined;
      const alone = asks.length > 0 && (!!on || !(at && text.indexOf(at) < 20 && at !== numbered(text)) && !goesOn(text));
      const d: Drill = { items: [`${b.ex}:`], chapter: c.id, section: s.id, before: on ? [...on.before, ...on.asks] : [], asks, solved: [b],
        exam: /\b(exam|final|midterm)\b/i.test([...asks.map((a) => (a.t === "box" && a.from) || ""), from, s.title].join(" ")) };
      last = d;
      const n = numbered(text);
      if (n && !by.has(n)) by.set(n, d);
      if (alone) out.push(d);
    });
    look(s.blocks, "");
  }
  return out;
}
