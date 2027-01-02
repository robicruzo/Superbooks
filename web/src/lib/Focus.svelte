<script lang="ts">
  import { lasting, tr } from "./lang";
  import { onMount, tick, untrack } from "svelte";
  import type { Section } from "../../../server/types";
  import { wordsIn } from "../../../server/pace";
  import { script } from "../../../server/listen";
  import { portions, sentences } from "../../../server/sentences";
  import { listener } from "./listen.svelte";
  import { app } from "./state.svelte";
  import { caret, lines, masked, nodes, stretch } from "./text";

  let { article, section, block, arriving, last, closing, whole, done, length, after, asks, gist = $bindable(), picking, onword, onend }: { article: HTMLElement; section: Section; block?: string; arriving: boolean; last: boolean; closing: boolean; whole: boolean; done: boolean; length: string; after: string; asks: boolean; gist: string; picking: boolean; onword: (word: Range) => void; onend: () => void } = $props();

  /** One press of the key: a sentence, something seen whole, a paragraph looked back on, or the section's end. */
  interface Step { kind: "sentence" | "whole" | "back" | "end"; id: string; s: number; e: number; els: HTMLElement[]; left: number; p: HTMLElement; slide?: Slide }
  /** What's on the screen together: a paragraph or a part of it, with its heading, or a picture with its caption. */
  interface Slide { els: HTMLElement[]; part: { id: string; s: number; e: number } | null; n: number; of: number }

  /** Words on a slide. At the size of the slides, that's about ten lines. */
  const MOST = 100;
  const slides = untrack(() => app.slides), full = untrack(() => app.full), screen = slides || full;
  /** How far you are towards a goal, and the keys and the time left on the slides, show only while the mouse moves, and for two seconds after. */
  let stirred = $state(false);
  let rest: ReturnType<typeof setTimeout> | undefined;
  let spot = "";
  function stir(e: MouseEvent) {
    const here = `${e.screenX},${e.screenY}`, moved = !!spot && here !== spot;      // a slide changing under a still mouse isn't a movement
    spot = here;
    if (!moved) return;
    stirred = true;
    clearTimeout(rest);
    rest = setTimeout(() => (stirred = false), 2000);
  }
  const sized = full ? "page-size" : "slide-size";
  let size = $state(Number(localStorage.getItem(sized)) || (full ? 1.25 : 1));

  const chapter = untrack(() => app.chapterOf(section.id)!);
  const key = untrack(() => `place:${app.book!.id}:${section.id}`);
  let now = $state.raw<Step>();
  let moves = $state(0), spoken = $state(0);      // your own steps, and the voice's
  const early = $derived(moves + spoken < 4);
  let writing = $state(false);
  let line = $state("");
  let asked = false;      // once is enough, if it was waved away
  let choosing = $state(false);      // a goal
  let shown = $state(false);      // the keys, until ? is pressed again
  const quiet = $derived(!stirred && !shown && !writing && !choosing && !app.recalling && !listener.held && !(closing && now?.kind === "end"));
  const GOALS = [{ of: 5, unit: "paragraphs" }, { of: 10, unit: "paragraphs" }, { of: 5, unit: "minutes" }, { of: 15, unit: "minutes" }] as const;
  const left = $derived(app.goal?.unit === "minutes" ? Math.ceil((app.goal.of * 60 - app.goal.done) / 60) : 0);
  function choose(goal: (typeof GOALS)[number] | null) {
    app.setGoal(goal);
    choosing = false;
    (document.activeElement as HTMLElement | null)?.blur();
  }
  /** Leaving a paragraph for the next one. True if that meets the goal, which is only ever at a paragraph's end. */
  function met(to: Step | undefined): boolean {
    const goal = app.goal;
    if (!goal || !now || now.kind === "whole" || now.kind === "end" || to?.p === now.p) return false;
    const id = `${app.book!.id}/${section.id}/${now.id}`;
    if (goal.unit === "paragraphs" && !app.passed.has(id)) { app.passed.add(id); goal.done++; }
    goal.met = goal.done >= goal.of * (goal.unit === "minutes" ? 60 : 1);
    if (goal.met && voiced()) listener.pause();
    return goal.met;
  }
  /** On slides and the whole page, the text can come a line at a time. The steps are still its sentences: "at" is how far into the paragraph you are, and "row" the line that's lit. */
  const lined = () => screen && app.reveal === "line" && !voiced();
  let at = 0;
  let row = $state.raw<[number, number] | null>(null);
  const linesOf = (step: Step) => lines(step.els[0]!, step.slide?.part?.s ?? 0, Math.min(step.slide?.part?.e ?? Infinity, masked(step.els[0]!).length));
  const closes = (step: Step) => (row ? row[1] >= masked(step.els[0]!).length : !step.left);

  /** A paragraph's sentences. They're kept, since finding them in a whole section is most of the work of a step. */
  const splits = new Map<string, [number, number][]>();
  function split(text: string): [number, number][] {
    let all = splits.get(text);
    if (!all) splits.set(text, (all = sentences(text)));
    return all;
  }

  /** Read from the page each time, since answers and proofs can open meanwhile. Code is "div.code", since words of code in a sentence are ".code" too. */
  function steps(): Step[] {
    const out: Step[] = [];
    const seen = new Set<HTMLElement>();
    for (const el of article.querySelectorAll<HTMLElement>("figure, .table, .plate, div.code, .text[data-b]" + (screen ? ", .cards" : ""))) {
      if (el.closest(".foot, .pop, .suggested" + (screen ? "" : ", .cards")) || el.parentElement!.closest(".table, .plate, div.code, .cards")) continue;
      const p = el.matches(".text") ? el.parentElement! : el;
      if (seen.has(p)) continue;
      seen.add(p);
      const id = p.dataset.id ?? "", text = el.matches(".text") ? masked(el) : "";
      if (el.matches(".text") && !text.trim()) continue;
      const cap = el.matches("figure") && el.nextElementSibling?.matches(".cap") ? [el.nextElementSibling as HTMLElement] : [];
      cap.forEach((c) => seen.add(c));
      if (!el.matches(".text") || p.matches("h2, h3, .cap, .verse, .eq, .attrib")) { out.push({ kind: "whole", id, s: 0, e: text.length, els: [p, ...cap], left: 0, p }); continue; }
      const all = split(text);
      all.forEach(([s, e], i) => out.push({ kind: "sentence", id, s, e, els: [el], left: all.length - i - 1, p }));
      if (app.stops && !voiced() && (all.length > 2 || all.length === 2 && text.length > 320)) out.push({ kind: "back", id, s: text.length, e: text.length, els: [p], left: 0, p });
    }
    const turn = article.querySelector<HTMLElement>(".turn");
    if (turn) out.push({ kind: "end", id: "", s: 0, e: 0, els: [closing ? out.at(-1)?.p ?? turn : turn], left: 0, p: turn });      // a book's last lines stay lit
    return slides ? deal(out) : out;
  }

  /** The steps laid out on slides. Headings go with what follows them, and captions with their picture. */
  function deal(all: Step[]): Step[] {
    interface Unit { p: HTMLElement; steps: Step[]; before: HTMLElement[]; after: HTMLElement[] }
    const units: Unit[] = [], kept: Unit[] = [];
    for (const step of all) if (units.at(-1)?.p === step.p) units.at(-1)!.steps.push(step); else units.push({ p: step.p, steps: [step], before: [], after: [] });
    const seen = (u: Unit | undefined) => !!u?.p.matches("figure, .table, .plate, div.code");
    const end = (u: Unit) => u.after.at(-1) ?? u.steps[0]!.els.at(-1)!;
    let held: HTMLElement[] = [];
    units.forEach((u, i) => {
      const prev = kept.at(-1), next = units[i + 1], cap = u.p.matches(".cap");
      if (prev && !held.length && (u.p.matches(".attrib") || cap && seen(prev) && end(prev).nextElementSibling === u.p)) prev.after.push(u.p);
      else if (next && next.steps[0]!.kind !== "end" && (u.p.matches("h2, h3") || cap && u.p.nextElementSibling === next.p && (seen(next) || next.p.matches(".cap")))) held.push(u.p);
      else { u.before = held; held = []; kept.push(u); }
    });
    // What isn't read by itself goes with its neighbor: a box's title, an answer to write, a proof still covered.
    const taken = new Set<Element>();      // with all that they're in
    const take = (el: Element | null) => { for (; el && !taken.has(el); el = el.parentElement) taken.add(el); };
    for (const u of kept) for (const el of [...u.before, ...u.after, ...u.steps[0]!.els, u.p]) take(el);
    const free = (el: Element | null): el is HTMLElement => !!el && !taken.has(el) && !el.matches("header, .lead, .foot, .margin, .turn, .pop");
    for (const way of ["nextElementSibling", "previousElementSibling"] as const) for (const u of kept) {
      if (u.steps[0]!.kind === "end") continue;
      for (let el = way === "nextElementSibling" ? end(u)[way] : (u.before[0] ?? u.p)[way]; free(el); el = el[way]) { take(el); if (way === "nextElementSibling") u.after.push(el); else u.before.unshift(el); }
    }
    const titles = [...article.querySelectorAll<HTMLElement>(":scope > header, :scope > .lead")];
    const out: Step[] = titles.length ? [{ kind: "whole", id: "title", s: 0, e: 0, els: titles, left: 0, p: titles[0]!, slide: { els: titles, part: null, n: 1, of: 1 } }] : [];
    for (const { p, steps, before, after } of kept) {
      const said = steps.filter((x) => x.kind === "sentence"), el = said[0]?.els[0], text = el ? masked(el) : "";
      const parts = el ? portions(text, said.map((x) => [x.s, x.e]), MOST) : [[0, 1] as const];
      steps.forEach((step, i) => {
        const at = parts.findIndex(([, e]) => i < e), n = at < 0 ? parts.length - 1 : at;
        const first = n === 0, last = n === parts.length - 1;
        const part = parts.length > 1 ? { id: el!.dataset.b!, s: first ? 0 : said[parts[n]![0]]!.s, e: last ? Infinity : said[parts[n + 1]![0]]!.s } : null;
        out.push({ ...step, slide: { els: [...first ? before : [], ...step.kind === "whole" ? step.els : [p], ...last ? after : []], part, n: n + 1, of: parts.length } });
      });
    }
    // A book's last slide stays too.
    const close = out.at(-1), before = out.at(-2);
    if (closing && close?.kind === "end" && before) close.slide = before.slide;
    return out;
  }

  function range(step: Pick<Step, "kind" | "s" | "e" | "els">): Range {
    if (step.kind === "sentence") return stretch(step.els[0]!, step.s, step.e);
    const r = document.createRange();
    r.setStartBefore(step.els[0]!); r.setEndAfter(step.els.at(-1)!);
    return r;
  }

  function dark() {
    CSS.highlights?.delete("now");
    CSS.highlights?.delete("read");
    CSS.highlights?.delete("voice");
    for (const el of article.querySelectorAll(".read")) el.classList.remove("read");
    for (const el of article.querySelectorAll(".now")) el.classList.remove("now");
    for (const el of article.querySelectorAll(".said")) el.classList.remove("said", "ended", "closing", "split");
    for (const el of article.querySelectorAll(".past")) el.classList.remove("past");
  }
  /** The numbers of the notes in what's lit, if it has any. */
  let noted = $state(0);
  function numbers(step = now): HTMLElement[] {
    if (!step || app.clear && !voiced() || full && step === now && away()) return [];
    const r = range(row && step === now ? { ...step, s: row[0], e: row[1] } : step);
    return step.els.flatMap((el) => [...el.querySelectorAll<HTMLElement>(".sup .term[data-term]")]).filter((el) => r.intersectsNode(el) && el.getClientRects().length);
  }
  /** ";" opens them. The voice may have gone on by the time you press it, so for a moment the sentence before counts too. */
  let passed: { step: Step; until: number } | undefined;
  function dot(e: KeyboardEvent) {
    if (e.key !== ";" || e.repeat || e.metaKey || e.ctrlKey || e.altKey || app.footnote || app.recalling || choosing || listener.held || (e.target as HTMLElement).closest("textarea, input, select, dialog")) return;
    const here = numbers(), all = here.length || !voiced() || !passed || performance.now() > passed.until ? here : numbers(passed.step);
    if (!all.length) return;
    e.preventDefault(); e.stopImmediatePropagation();      // or it would be closed again
    app.openNotes(all);
    if (voiced()) listener.hold();
  }

  function light(step: Step) {
    const r = lit(step);
    noted = now === step ? numbers().length : 0;
    return r;
  }
  function lit(step: Step) {
    dark();
    if (app.clear) { row = null; return range(step); }
    // On the whole page, what's been read is every paragraph before this one too.
    if (full && app.redacted && app.trail) for (const x of steps()) {
      if (x.p === step.p) break;
      for (const el of x.els) el.classList.add("past");
      x.p.querySelector(":scope > .mk")?.classList.add("past");
    }
    row = lined() && step.kind === "sentence" ? linesOf(step).findLast(([s], i) => !i || s <= at) ?? null : null;
    if (row) {
      at = Math.min(at, row[1] - 1);
      for (const [s] of split(masked(step.els[0]!))) if (s >= row[0] && s < row[1] && timing?.p === step.p) timing.read.add(s);
    }
    const on = row ? { ...step, s: row[0], e: row[1] } : step, r = range(on);
    if (step.kind === "sentence" && CSS.highlights) {
      // With the space on either side, so that a bar next to it doesn't touch the words.
      CSS.highlights.set("now", new Highlight(screen && !row ? range({ ...step, s: Math.max(0, step.s - 1), e: Math.min(masked(step.els[0]!).length, step.e + 1) }) : r));
      const before = screen && on.s > 0 ? range({ ...step, s: 0, e: on.s }) : undefined;
      if (before) CSS.highlights.set("read", new Highlight(before));
      for (const pic of step.els[0]!.querySelectorAll(screen ? ".pic, .sup" : ".pic")) if (r.intersectsNode(pic)) pic.classList.add("now"); else if (before?.intersectsNode(pic)) pic.classList.add("read");
    } else for (const el of step.els) el.classList.add("now");
    if (screen && (step.kind === "sentence" || step.kind === "back")) { step.p.classList.add("said"); step.p.classList.toggle("ended", step.kind === "back" || closes(step)); step.p.classList.toggle("closing", step.slide?.n === step.slide?.of); step.p.classList.toggle("split", (step.slide?.of ?? 1) > 1); }
    for (const el of step.slide?.els ?? []) if (el !== step.p) el.classList.add("now");
    heard();
    return r;
  }

  /** A color on the line that's being read, or the part of it that's in the sentence. It moves down with the voice. */
  let rowsOf: { step: Step; el: HTMLElement; rows: [number, number][]; on: number } | undefined;
  function heard() {
    if (!app.tint || !now || !voiced() || app.clear) return;
    const step = now, line = listener.line, kept = rowsOf?.step === step && rowsOf.el.isConnected && CSS.highlights?.has("voice") ? rowsOf : undefined;
    const el = kept?.el ?? step.els.map((x) => (x.matches(".text") ? x : x.querySelector<HTMLElement>(":scope > .text[data-b]"))).find((x) => x);
    if (!line?.e || !el || el.dataset.b !== line.b) { if (!kept) CSS.highlights?.set("voice", new Highlight(range(step))); return; }
    const text = masked(el), rows = kept?.rows ?? lines(el, line.s, line.e), at = line.s + listener.heard(text.slice(line.s, line.e));
    const on = Math.max(0, rows.findLastIndex(([s]) => s <= at)), [s, e] = rows[on] ?? [line.s, line.e];
    if (kept?.on === on) return;
    rowsOf = { step, el, rows, on };
    CSS.highlights?.set("voice", new Highlight(stretch(el, s, s + text.slice(s, e).trimEnd().length)));
  }
  $effect(() => {
    if (!app.tint || !listener.playing) return;
    const often = setInterval(heard, 80);
    return () => clearInterval(often);
  });

  /** Text at the size of the slides, or smaller if what's on this one is too tall for the screen. A long table stays large enough to read, and the key moves down it. */
  function fit() {
    rowsOf = undefined;
    if (full) { article.style.setProperty("--zoom", String(size)); if (now && lined()) light(now); }
    if (!slides) return;
    const zoom = Math.min(innerWidth * 0.85 / 660, innerHeight / 500) * size, room = innerHeight - 168;
    article.style.setProperty("--zoom", String(zoom));
    const tall = article.getBoundingClientRect().height;
    if (tall > room) article.style.setProperty("--zoom", String(Math.max(zoom * room / tall, zoom * 0.62)));
    if (now && lined()) light(now);      // the lines may break elsewhere
  }
  async function turn(step: Step) {
    const { els, part } = step.slide!, old = article.querySelectorAll(".slide");
    const same = old.length && els[0] === old[0] && app.slide?.s === part?.s;
    for (const el of old) el.classList.remove("slide");
    for (const el of els) el.classList.add("slide");
    app.slide = part;
    await tick();
    if (now !== step || !app.slides) return;
    light(step);
    if (!same) fit();
    if (row) localStorage.setItem(key, JSON.stringify([step.id, at = row[0]]));
    if (same) return;
    scrollTo(0, 0);
    article.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180, easing: "ease-out" });
  }

  /** Times each paragraph that's read from its first sentence to its last. */
  let timing: { p: HTMLElement; from: number; breaks: number; read: Set<number>; of: number; words: number } | undefined;
  function clocked(step: Step) {
    const time = app.clock.read(), t = timing;
    if (t?.p !== step.p) {
      if (t && t.of && t.read.size >= t.of && t.breaks === app.clock.breaks) app.clock.pace(t.words, time - t.from);
      const text = step.kind === "sentence" ? masked(step.els[0]!) : "";
      timing = { p: step.p, from: time, breaks: app.clock.breaks, read: new Set(), of: text ? split(text).length : 0, words: step.p.closest(".foot") ? 0 : wordsIn(text) };
    }
    if (step.kind === "sentence" && !lined()) timing!.read.add(step.s);
  }

  function show(step: Step | undefined, glide = true, to = step?.s ?? 0) {
    if (!step) return;
    byHand = false;
    at = lined() ? to : step.s;
    if (voiced()) timing = undefined; else clocked(step);      // a voice has its own pace
    now = step;
    if (moves && step.p.dataset.id) app.place(section.id, step.p.dataset.id);
    if (slides) {
      if (step.kind !== "end") localStorage.setItem(key, JSON.stringify([step.id, step.s]));
      void turn(step);
      return;
    }
    const box = light(step).getBoundingClientRect(), room = innerHeight;
    if (row) at = row[0];
    if (step.kind !== "end" && !app.clear) localStorage.setItem(key, JSON.stringify([step.id, at]));
    // A paragraph looked back on stays where it is, if all of it is in view.
    if (step.kind === "back" && box.top > 40 && box.bottom < room - 110) return;
    if (step.kind === "end" && closing && box.bottom > 60 && box.bottom < room - 60) return;
    // The whole page keeps still while what's lit is well in view.
    if (full && box.top > 70 && box.bottom < room * 0.75) return;
    const top = full ? box.top - room * (app.clear || box.height > room * 0.5 ? 0.12 : 0.25) : box.height > room * 0.7 || step.kind === "back" ? box.top - 60 : box.top + box.height / 2 - room * 0.45;
    const still = !glide || matchMedia("(prefers-reduced-motion: reduce)").matches;
    scrollTo({ top: scrollY + top, behavior: still ? "instant" : "smooth" });
  }

  /** On the whole page, which you can scroll away from what's lit. */
  let byHand = false;
  const away = () => { if (!now) return true; const box = range(row ? { ...now, s: row[0], e: row[1] } : now).getBoundingClientRect(); return box.bottom < 0 || box.top > innerHeight; };
  const inView = (all: Step[]) => all.find((x) => x.kind !== "back" && range(x).getBoundingClientRect().top > 8) ?? all.at(-1);
  function scrolled() {
    if (!full || !byHand || app.clear || app.redacted || writing || choosing || app.recalling || app.goal?.met || !away()) return;
    app.clear = true;
    timing = undefined;
    dark();
    row = null;
  }
  /** Lights what's in view, or what was lit before you scrolled away. */
  function pickUp(back: boolean) {
    const to = now && (back || !away()) ? now : inView(steps());
    app.clear = false;
    moves++;
    show(to, true, to === now ? at : undefined);
    lead();
  }

  /** Read aloud, the light goes where the voice is, and the voice where you put the light. */
  const said = $derived(script(app.book!, section.id));
  const hears = $derived(listener.can(section.id));
  const voiced = () => (listener.playing || listener.held && listener.going) && listener.at(section.id);
  /** The voice's line for a step, or -1 if it says nothing there, as at a picture. */
  const lineOf = (x: Step) => (x.kind === "sentence" ? said.findLastIndex((l) => l.b === x.id && l.s <= x.s) : x.kind !== "whole" ? -1 : x.id === "title" ? 0 : said.findIndex((l) => l.b === x.id));
  /** The step for a line. A title that isn't one goes with what comes after it. */
  function stepOf(n: number, all: Step[]): Step | undefined {
    if (all[0]?.id === "title" && (said[n]?.b === "" || said[n]?.b === "epigraph")) return all[0];
    for (const l of said.slice(n)) {
      const to = all.findLast((x) => x.id === l.b && (x.kind === "whole" || x.kind === "sentence" && x.s <= l.s));
      if (to) return to;
    }
  }
  function follow() {
    if (!now || !voiced()) return;
    const to = stepOf(listener.n, steps());
    if (!to) return;
    if (app.clear) { now = to; return; }      // you've scrolled away; the way back is to here
    if (lineOf(now) === listener.n || same(to, now) || met(to)) return;
    spoken++;
    passed = { step: now, until: performance.now() + 2000 };
    show(to);
  }
  /** After a step of your own. At a picture the voice waits, so that you can look at it. */
  function lead() {
    if (!now || !voiced()) return;
    const n = lineOf(now);
    if (n < 0) listener.pause(); else listener.to(n);
  }
  function aloud() {
    if (voiced()) { listener.pause(); return; }
    if (app.goal?.met) {
      app.setGoal(app.goal);
      if (listener.at(section.id)) { listener.toggle(); return; }
    }
    if (full && (app.clear || away())) pickUp(false);
    const all = steps(), n = all.slice(Math.max(0, all.findIndex((x) => same(x, now!)))).map(lineOf).find((n) => n >= 0);
    if (n === undefined) return;
    if (listener.at(section.id) && listener.n === n) listener.toggle(); else listener.start(section.id, n);
    (document.activeElement as HTMLElement | null)?.blur();
  }
  $effect(() => { void [listener.n, listener.playing, listener.section]; untrack(follow); });
  $effect(() => { if (writing || choosing) untrack(() => { if (voiced()) listener.pause(); }); });
  // With no key pressed for a while, the screen would go dark.
  $effect(() => {
    if (!voiced()) return;
    const lock = navigator.wakeLock?.request("screen").catch(() => null);
    return () => { void lock?.then((l) => l?.release()); };
  });

  const same = (a: Step, b: Step) => a.id === b.id && a.s === b.s && a.kind === b.kind;
  function move(by: 1 | -1) {
    if (full && !app.goal?.met && (app.clear || away())) { pickUp(by < 0); return; }
    const all = steps();
    let i = now ? all.findIndex((x) => same(x, now!)) : -1;
    if (i < 0 && now?.kind === "back") i = all.findLastIndex((x) => x.p === now!.p) + (by < 0 ? 1 : 0);      // the stops were turned off in another window
    moves++;
    if (slides && by > 0 && scrollY + innerHeight < document.documentElement.scrollHeight - 4) { scrollBy({ top: innerHeight * 0.75, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" }); return; }
    const more = app.goal?.met;
    if (more) {
      app.setGoal(app.goal);
      if (by < 0) return;
    }
    if (row && now && i >= 0) {
      const on = linesOf(now), next = on[on.findIndex(([s]) => s === row![0]) + by];
      if (next) { show(all.findLast((x) => x.kind === "sentence" && x.p === now!.p && x.s <= next[0]) ?? now, false, next[0]); lead(); return; }
      const here = (x: Step | undefined) => x?.kind === "sentence" && x.p === now!.p && x.slide?.n === now!.slide?.n;
      while (here(all[i + by])) i += by;
    }
    if (!more && by > 0 && met(all[i + 1])) return;
    if (by > 0 && now?.kind === "end" && closing && !done) { onend(); return; }
    if (by > 0 && now?.kind === "end") { localStorage.removeItem(key); if (last) app.present(false); onend(); return; }
    const to = i < 0 ? all[0] : all[i + by];
    show(to, true, by < 0 ? Infinity : undefined);
    lead();
    if (by > 0 && to?.kind === "end" && asks && app.recall && !asked) app.recalling = true;
  }
  /** A word at a time through the paragraph you're on, from the first that's lit or the one you've just heard, while the voice waits. "far" goes by sentence. */
  let on: { el: HTMLElement; s: number } | undefined;
  function word(by: -1 | 0 | 1, far = false) {
    const step = full && (app.clear || away()) ? inView(steps()) : now;
    const el = by ? on?.el : step?.els.map((x) => (x.matches(".text") ? x : x.querySelector<HTMLElement>(":scope > .text[data-b]"))).find((x) => x);
    if (!el?.isConnected) return;
    const text = masked(el), slide = app.slide, part = slide && slide.id === el.dataset.b ? slide : { s: 0, e: Infinity };
    const all = [...text.matchAll(/(?=[\p{M}\p{N}]*\p{L})[\p{L}\p{M}\p{N}]+(?:[’'‐-][\p{L}\p{M}\p{N}]+)*/gu)].map((m) => ({ s: m.index, r: stretch(el, m.index, m.index + m[0].length) }))
      .filter(({ s, r }) => s >= part.s && s < part.e && !r.startContainer.parentElement!.closest("math, .pic"));
    const from = step === now && row ? row[0] : step?.kind === "sentence" ? step.s : 0;
    let i = by ? all.findIndex((w) => w.s === on!.s) + by : Math.max(0, all.findIndex((w) => w.s >= from));
    // While it's read aloud, from the word you've just heard.
    const line = listener.line;
    if (!by && voiced() && step === now && line?.e && line.b === el.dataset.b) {
      const said = line.s + (listener.word(text.slice(line.s, line.e)) ?? 0);
      i = Math.max(0, all.findLastIndex((w) => w.s <= said), all.findIndex((w) => w.s >= line.s));
    }
    if (far) {
      const firsts = split(text).map(([s, e]) => all.findIndex((w) => w.s >= s && w.s < e)).filter((n) => n >= 0), was = i - by;
      i = (by > 0 ? firsts.find((n) => n > was) : firsts.findLast((n) => n < was)) ?? -1;
    }
    const to = all[i];
    if (!to) return;
    on = { el, s: to.s };
    const box = to.r.getBoundingClientRect();
    if (box.top < 60 || box.bottom > innerHeight - 130) scrollBy({ top: box.top - innerHeight * 0.35, behavior: "instant" });
    onword(to.r);
  }
  function wording(e: KeyboardEvent) {
    const at = e.target as HTMLElement;
    if (!picking || at.closest("button, a") && ["Enter", " "].includes(e.key)) return;      // the word's box is open, or it does what the button says
    if (e.key === "Tab") { if (!at.closest(".pop")) { e.preventDefault(); article.querySelector<HTMLElement>(".pop button")?.focus(); } return; }
    const act = e.key === "ArrowRight" || e.key === " " && !e.shiftKey ? () => word(1) : e.key === "ArrowLeft" || e.key === " " ? () => word(-1) : e.key === "ArrowDown" ? () => word(1, true) : e.key === "ArrowUp" ? () => word(-1, true)
      : e.key === "v" || e.key === "s" ? () => article.querySelector<HTMLElement>(`.pop [aria-keyshortcuts="${e.key}"]`)?.click() : e.key === "w" ? () => getSelection()?.removeAllRanges() : undefined;
    if (act) { e.preventDefault(); act(); }
  }
  // Back to the sentence, if the word was far from it.
  $effect(() => { if (listener.held) return () => untrack(() => { if (app.focusing && article.isConnected && now && !slides && !app.clear && away()) show(now, true, at); }); });

  /** To the start of this paragraph, or from there to the start of the one before. */
  function again() {
    const all = steps(), i = now ? all.findIndex((x) => same(x, now!)) : -1;
    moves++;
    if (app.goal?.met) app.setGoal(app.goal);
    let to = all.findIndex((x) => x.id === now?.id);
    if (i > 0 && (row ? row[0] <= all[to]!.s : to === i)) to = all.findIndex((x) => x.id === all[to - 1]?.id);
    show(all[Math.max(to, 0)]);
    lead();
  }

  /** On to the next section, which also keeps the answer, if there is one. */
  function answer() { app.recalling = false; move(1); }
  function wave() { asked = true; app.recalling = false; }
  function turnRecall() {
    app.setRecall(!app.recall);
    app.recalling = app.recall;
    (document.activeElement as HTMLElement | null)?.blur();
  }

  function turnStops() {
    if (app.stops && now?.kind === "back") move(1);
    app.set("stops", !app.stops);
    moves = spoken = 0;    // so that the bar shows what the key does now
    (document.activeElement as HTMLElement | null)?.blur();
  }

  function redact() {
    app.set("redacted", !app.redacted);
    if (app.redacted && app.clear) pickUp(false);
    (document.activeElement as HTMLElement | null)?.blur();
  }

  /** R held down shows the text only until you let go. */
  let peek = 0;
  function press(e: KeyboardEvent) {
    if (e.repeat) return;
    peek = app.redacted ? performance.now() : 0;
    redact();
  }
  function cover() {
    peek = 0;
    app.set("redacted", true);
    if (app.clear) pickUp(true);
  }
  function lift(e: KeyboardEvent) {
    if (e.key.toLowerCase() !== "r" || !peek) return;
    if (performance.now() - peek > 400) cover(); else peek = 0;
  }

  function turnTrail() {
    app.set("trail", !app.trail);
    (document.activeElement as HTMLElement | null)?.blur();
  }

  function turnTint() {
    app.set("tint", !app.tint);
    (document.activeElement as HTMLElement | null)?.blur();
  }

  function turnKeys() {
    shown = !shown && (screen || !early);
    if (!shown) moves = Math.max(moves, 4);      // by sentence, they're up for the first few steps too
    (document.activeElement as HTMLElement | null)?.blur();
  }

  function turnBig() {
    app.set("big", !app.big);
    moves = spoken = 0;
    (document.activeElement as HTMLElement | null)?.blur();
  }
  // These can be changed in another window too.
  let was = app.big;
  $effect(() => { if (app.big !== was) { was = app.big; void tick().then(() => { if (!screen && now) show(now, false); }); } });
  $effect(() => { if (app.redacted && app.clear) untrack(() => pickUp(false)); });

  function resize(by: number) {
    const held = full ? now && !app.clear && !away() ? now : inView(steps()) : undefined, was = held && range(held).getBoundingClientRect().top;
    size = Math.min(full ? 2.2 : 1.6, Math.max(0.5, Math.round((size + by) * 100) / 100));
    localStorage.setItem(sized, String(size));
    fit();
    if (held) scrollBy({ top: range(held).getBoundingClientRect().top - was!, behavior: "instant" });
  }

  function keep() {
    if (line.trim()) app.setNote(chapter.id, [(app.saved.notes[chapter.id] ?? "").trimEnd(), line.trim()].filter(Boolean).join("\n"));
    line = ""; writing = false;
    move(1);
  }

  function keys(e: KeyboardEvent) {
    const on = e.target as HTMLElement;
    if (e.metaKey || e.ctrlKey || e.altKey || on.closest("textarea, input, select, dialog")) return;
    if (app.recalling) { if (e.key === "Escape") wave(); return; }
    if (listener.held) { wording(e); return; }
    if (choosing) {
      const goals = document.querySelector(".goals");
      if (goals?.contains(on) && ["Tab", "Enter", " "].includes(e.key)) return;
      if (e.key === "Tab") goals?.querySelector("button")?.focus();
      e.preventDefault();
      if (e.key === "Escape" || e.key === "g") choosing = false;
      else if (e.key === "0") choose(null);
      else if (GOALS[Number(e.key) - 1]) choose(GOALS[Number(e.key) - 1]!);
      return;
    }
    if (e.key === "Escape") {
      if (!app.editing && !document.querySelector(".pop, dialog[open]")) app.present(false);
      return;
    }
    if (e.key === " " && on.closest("button, a, [data-term]")) return;
    if (/^(ArrowDown|ArrowUp|PageDown|PageUp|Home|End)$/.test(e.key)) byHand = true;
    if (app.clear && /^(ArrowUp|n|a)$/.test(e.key)) return;
    const act = e.key === "ArrowRight" || e.key === " " && !e.shiftKey ? () => move(1) : e.key === "ArrowLeft" || e.key === " " ? () => move(-1) : e.key === "ArrowUp" ? again
      : e.key === "n" && (now?.kind === "back" || !app.stops && now?.kind === "sentence" && closes(now)) ? () => { writing = true; }
      : e.key === "a" && asks && now?.kind === "end" ? turnRecall : e.key === "g" ? () => { choosing = true; } : e.key === "p" ? turnStops : e.key === "l" && hears ? aloud : e.key === "h" && hears ? turnTint : e.key === "w" ? () => word(0) : e.key === "?" ? turnKeys : e.key === "s" ? () => app.present(!slides) : e.key === "d" ? () => app.present(!full, true)
      : screen ? (e.key === "r" ? () => press(e) : e.key === "t" && app.redacted ? turnTrail : e.key === "+" || e.key === "=" ? () => resize(0.05) : e.key === "-" ? () => resize(-0.05) : undefined) : e.key === "b" ? turnBig : undefined;
    if (act) { e.preventDefault(); if (now || e.key === "s" || e.key === "d") act(); }      // not before the place has been found
  }

  /** Clicking a sentence goes to it, unless the click was to be done with a word. */
  let held = false;
  function click(e: MouseEvent) {
    if (held) return;
    const on = e.target as HTMLElement;
    if (app.recalling || app.clear || !article.contains(on) || on.closest("a, button, textarea, input, [data-term], [data-h], .pop") || !getSelection()?.isCollapsed) return;
    const all = steps(), spot = caret(e);
    const to = all.find((x) => x.kind === "sentence" ? spot && range(x).isPointInRange(spot.node, spot.offset) : x.kind === "whole" && x.els.some((el) => el.contains(on)));
    if (!to) return;
    if (app.goal?.met) app.setGoal(app.goal);
    moves++;
    let n = spot?.offset ?? 0;
    if (to.kind === "sentence") for (const x of nodes(to.els[0]!)) { if (x === spot!.node) break; n += x.length; }
    show(to, true, to.kind === "sentence" ? n : undefined);
    lead();
  }

  onMount(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    // After the page has settled, so that its own scrolling doesn't win.
    fit();
    const frame = requestAnimationFrame(() => {
      const all = steps(), voice = voiced() ? stepOf(listener.n, all) : undefined;
      if (voice) { listener.away = app.clear = false; show(voice, false); return; }
      let kept: [string, number] | null = null;
      try { kept = JSON.parse(localStorage.getItem(key) ?? "null"); } catch { /* start afresh */ }
      const place = kept && all.findLast((x) => x.kind !== "end" && x.id === kept[0] && x.s <= kept[1]);
      const view = all.find((x) => range(x).getBoundingClientRect().bottom > 90);
      const from = full && !arriving && app.from ? all.find((x) => x.id === app.from) : undefined;
      if (from && !(place && range(place).getBoundingClientRect().top > 0 && range(place).getBoundingClientRect().bottom < innerHeight)) { show(from, false); return; }
      if (full && app.clear && !place && !block) { now = all[0]; scrollTo(0, 0); return; }
      show(place ?? (slides && !arriving && app.from ? all.find((x) => x.id === app.from) : undefined) ?? (block ? all.find((x) => x.id === block || x.els.some((el) => el.dataset.id === block)) : undefined) ?? (!slides && !arriving && scrollY > 200 ? view : undefined) ?? all[0], false, place && place.kind === "sentence" ? Math.max(kept![1], place.s) : undefined);
    });
    const clock = setInterval(() => { if (app.goal?.unit === "minutes" && !app.goal.met && !choosing && !document.hidden) app.goal.done++; }, 1000);
    // An answer or a proof that opens makes its slide taller.
    const watch = new ResizeObserver(fit);
    if (slides) watch.observe(article);
    return () => {
      if (peek) app.set("redacted", true);
      listener.release(); cancelAnimationFrame(frame); clearInterval(clock); app.recalling = false; clearTimeout(rest); watch.disconnect(); dark();
      if (!screen) return;
      const here = app.from, was = here ? steps().find((x) => x.id === here) : now;
      for (const el of article.querySelectorAll(".slide")) el.classList.remove("slide");
      app.slide = app.from = null;
      void tick().then(() => { if (!app.focusing && was?.p.isConnected) scrollBy({ top: range(was).getBoundingClientRect().top - (here ? 90 : innerHeight / 3), behavior: "instant" }); });      // back on the page, where you were
    };
  });

  // A new highlight redraws the paragraph, so the light has to be put back.
  $effect(() => {
    for (const h of app.saved.highlights) void h.color;
    void app.editing;
    void [app.redacted, app.reveal, app.trail, app.tint, listener.playing];
    void tick().then(() => {
      if (!now) return;
      const step = steps().find((x) => same(x, now!));
      if (step) light(step);
    });
  });
  const attend = (el: HTMLElement) => el.focus({ preventScroll: true });
</script>

<svelte:window onkeydowncapture={dot} onkeydown={keys} onkeyup={lift} onblur={() => { if (peek) cover(); }} onpointerdowncapture={() => (held = listener.held)} onclick={click} onresize={fit} onmousemove={stir} onscroll={scrolled} onwheel={() => (byHand = true)} ontouchmove={() => (byHand = true)} />

{#snippet choice()}<button onclick={turnStops}><kbd>P</kbd> {app.stops ? tr`don’t stop after paragraphs` : tr`stop after paragraphs`}</button>{/snippet}

{#snippet help()}<button onclick={turnKeys}><kbd>?</kbd> {shown || !screen ? tr`hide the keys` : tr`keep the keys here`}</button>{/snippet}

{#snippet ear()}{#if hears}<button onclick={aloud}><kbd>L</kbd> {listener.playing && listener.at(section.id) ? tr`pause the voice` : tr`listen`}</button> <button onclick={turnTint}><kbd>H</kbd> {app.tint ? tr`no color on what’s read` : tr`color what’s read`}</button>{/if}{#if listener.playing && listener.at(section.id)} <button onclick={() => listener.back()}><kbd>,</kbd> {tr`say it again`}</button> <span><kbd>&lt;</kbd><kbd>&gt;</kbd> {tr`speed`}</span>{/if} <button onclick={() => word(0)}><kbd>W</kbd> {tr`pick a word`}</button>{/snippet}

{#snippet read()}{#if noted}<span><kbd>;</kbd> {noted > 1 ? tr`read the notes` : tr`read the note`}</span>{/if}{/snippet}

{#snippet aim()}<button onclick={() => (choosing = true)}><kbd>G</kbd> {app.goal ? tr`change the goal` : tr`set a goal`}</button>{/snippet}

{#if app.goal && !app.goal.met && !app.recalling}
  <p class={["goal", { still: !stirred }]}>{app.goal.unit === "paragraphs" ? tr`${app.goal.done} of ${app.goal.of} paragraphs` : left > 1 ? tr`${left} minutes left` : left === 1 ? tr`Last minute` : tr`Time’s up after this paragraph`}</p>
{/if}

{#if screen && !app.book!.reference && app.minutesLeft}
  <p class={["time-left", { away: !stirred }]}>{tr`${lasting(app.minutesLeft, true)} left`}</p>
{/if}

<div class={["pace", { still: screen && quiet }]}>
  {#if listener.at(section.id) && (listener.problem || listener.waiting)}<p role="status"><strong>{listener.problem || tr`Getting the voice ready…`}</strong></p>{/if}
  {#if app.footnote}
    <p class="keys-list"><kbd>;</kbd> {listener.held && listener.going ? tr`go on listening` : tr`back to the text`}</p>
  {:else if listener.held}
    {#if picking}<p class="keys-list"><kbd>←</kbd><kbd>→</kbd> {tr`another word`} <kbd>↑</kbd><kbd>↓</kbd> {tr`another sentence`} <kbd>Esc</kbd> {listener.going ? tr`go on listening` : tr`back to the text`}</p>{/if}
  {:else if app.recalling}
    <form onsubmit={(e) => { e.preventDefault(); answer(); }}>
      <label for="recall">{app.book!.article ? tr`What was this article about?` : tr`What was this section about?`}</label>
      <textarea id="recall" rows="4" bind:value={gist} {@attach attend} placeholder={tr`From memory, in a sentence or two`}
        onkeydown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); answer(); } else if (e.key === "Escape") { e.stopPropagation(); wave(); } }}></textarea>
      <span><kbd>Return</kbd> {gist.trim() ? tr`save it to your notes and go on` : tr`skip`} <kbd>Esc</kbd> {tr`back to the text`} <button type="button" onclick={turnRecall}>{app.book!.article ? tr`stop asking in articles` : app.book!.slides ? tr`stop asking in this deck` : tr`stop asking in this book`}</button></span>
    </form>
  {:else if choosing}
    <p><strong>{tr`How much do you want to read?`}</strong></p>
    <p class="goals">{#each GOALS as g, i}<button onclick={() => choose(g)}><kbd>{i + 1}</kbd> {g.unit === "paragraphs" ? tr`${g.of} paragraphs` : tr`${g.of} minutes`}</button> {/each}<button onclick={() => choose(null)}><kbd>0</kbd> {tr`no goal`}</button></p>
  {:else if app.goal?.met}
    <p><strong>{app.goal.unit === "paragraphs" ? tr`You’ve read ${app.goal.of} paragraphs.` : tr`You’ve read for ${app.goal.of} minutes.`}</strong></p>
    <p class="keys-list"><kbd>Esc</kbd> {tr`stop here`} <kbd>Space</kbd> {tr`read ${app.goal.of} more`} {@render aim()}</p>
  {:else if writing}
    <form onsubmit={(e) => { e.preventDefault(); keep(); }}>
      <input bind:value={line} {@attach attend} aria-label={tr`Its point, in your words`} placeholder={tr`Its point, in your words`} onkeydown={(e) => { if (e.key === "Escape") { e.stopPropagation(); writing = false; } }} />
      <span><kbd>Return</kbd> {app.book!.article ? tr`saves it to this article’s notes` : app.book!.slides ? tr`saves it to this deck’s notes` : tr`saves it to this chapter’s notes`}</span>
    </form>
  {:else if app.clear}
    <p class="keys-list"><kbd>Space</kbd> {app.reveal === "line" ? tr`light a line` : tr`light a sentence`} <button onclick={redact}><kbd>R</kbd> {app.reveal === "line" ? tr`hide the other lines` : tr`hide the other sentences`}</button> {@render ear()} {@render aim()} <kbd>+</kbd><kbd>-</kbd> {tr`size`} {@render help()} <kbd>Esc</kbd> {tr`leave`}</p>
  {:else if now?.kind === "back"}
    <p><strong>{tr`What was the point?`}</strong></p>
    <p class="keys-list"><kbd>Space</kbd> {tr`go on`} <kbd>↑</kbd> {tr`read it again`} <kbd>N</kbd> {tr`write it down`} {@render read()} {@render ear()} {@render choice()}</p>
  {:else if now?.kind === "end"}
    <p><strong>{app.book!.article ? tr`That’s the end of this article.` : closing ? done ? whole ? tr`You finished this book.` : tr`You completed this section.` : tr`That’s the end of this book.` : tr`That’s the end of this section.`}</strong></p>
    <p class="keys-list"><kbd>Space</kbd> {app.book!.article ? tr`move it to the archive` : closing && !done ? whole ? tr`finish the book` : tr`finish` : closing ? last ? tr`leave` : tr`go on to “${after}”` : last ? tr`finish` : length ? tr`go on to the next one, ${length}` : tr`go on to the next one`} <kbd>Esc</kbd> {tr`stop here`}{#if asks} <button onclick={turnRecall}><kbd>A</kbd> {app.recall ? app.book!.article ? tr`stop asking about articles` : tr`stop asking about sections` : app.book!.article ? tr`ask me what each article was about` : tr`ask me what each section was about`}</button>{/if}</p>
  {:else if now}
    {#if !screen}<p>{now.kind === "whole" ? "\u00a0" : now.left ? now.left === 1 ? tr`1 more sentence in this paragraph` : tr`${now.left} more sentences in this paragraph` : tr`Last sentence of this paragraph`}</p>{/if}
    {#if screen || shown || early}<p class="keys-list"><kbd>Space</kbd> {tr`next`} <kbd>←</kbd> {tr`back`} <kbd>↑</kbd> {tr`start of the paragraph`} {@render read()} {@render ear()} {@render choice()} {@render aim()} {#if screen}<button onclick={redact}><kbd>R</kbd> {app.reveal === "line" ? app.redacted ? tr`show the other lines, or hold to peek` : tr`hide the other lines` : app.redacted ? tr`show the other sentences, or hold to peek` : tr`hide the other sentences`}</button>{#if app.redacted} <button onclick={turnTrail}><kbd>T</kbd> {app.trail ? tr`hide what you’ve read too` : tr`show what you’ve read`}</button>{/if} <kbd>+</kbd><kbd>-</kbd> {tr`size`}{:else}<button onclick={turnBig}><kbd>B</kbd> {app.big ? tr`smaller text` : tr`bigger text`}</button>{/if} {@render help()} <kbd>Esc</kbd> {tr`leave`}</p>{/if}
  {/if}
</div>
{#if now?.slide && now.slide.of > 1 && app.endMark !== "count"}<p class={["part-of", { away: app.countRests && !stirred }]} aria-label={tr`Part ${now.slide.n} of ${now.slide.of} of this paragraph`}>{now.slide.n}/{now.slide.of}</p>{/if}
