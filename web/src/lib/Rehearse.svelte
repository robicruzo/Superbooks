<script lang="ts">
  import { onMount, tick, untrack } from "svelte";
  import { drills } from "../../../server/drills";
  import Blocks from "./Blocks.svelte";
  import { agenda } from "./due.svelte";
  import Inline from "./Inline.svelte";
  import { tr } from "./lang";
  import { answered, deal, idOf, LENGTHS, resumed, shuffle, tally, turned, type Length, type Sitting } from "./rehearse";
  import { app } from "./state.svelte";

  /** Practice for an exam, out of a primer's own problems. Without an exam in the calendar, the chapters are picked each time. */
  let { due }: { due?: string } = $props();
  const book = app.book!, all = drills(book), by = new Map(all.map((d) => [idOf(d), d])), KEPT = untrack(() => `rehearse:${book.id}:${due ?? ""}`);
  const chapters = book.chapters.map((c) => ({ id: c.id, title: [c.label, c.title].filter(Boolean).join(": "), problems: all.filter((d) => d.chapter === c.id).length, cards: [...new Set(c.sections.flatMap((s) => s.cards ?? []))] })).filter((c) => c.problems);
  const exam = $derived(due ? agenda.all?.items.find((d) => d.id === due) : undefined);

  let sitting = $state.raw<Sitting | null>(resumed(localStorage.getItem(KEPT), all, Object.keys(book.terms ?? {})));
  let over = $state.raw<Sitting | null>(null);      // the one just finished
  let picked = $state.raw<string[]>([]), length = $state<Length>("short"), loaded = $state(untrack(() => !due));
  const counted = $derived(chapters.filter((c) => picked.includes(c.id)).reduce((n, c) => n + c.problems, 0));
  const unknown = $derived([...new Set(chapters.filter((c) => picked.includes(c.id)).flatMap((c) => c.cards))].filter((c) => app.saved.marks[`card:${c}`] !== "right"));
  const dealt = $derived(Math.min(unknown.length, LENGTHS[length]));
  const drill = $derived(sitting && !sitting.cards.length ? by.get(sitting.left[0]!) : undefined);
  const card = $derived(sitting?.cards.length ? book.terms![sitting.cards[0]!] : undefined);
  const again = $derived(!!drill && idOf(drill) in sitting!.first);
  const scores = $derived(over ? tally(over, all) : []);

  onMount(async () => {
    if (!due) return;
    await agenda.load();
    picked = (agenda.all?.items.find((d) => d.id === due)?.covers ?? []).filter((c) => c.book === book.id && chapters.some((x) => x.id === c.chapter)).map((c) => c.chapter);
    loaded = true;
  });

  function keep(s: Sitting | null) {
    sitting = s;
    try { if (s) localStorage.setItem(KEPT, JSON.stringify(s)); else localStorage.removeItem(KEPT); } catch { /* there's no room, so it can't be picked up later */ }
  }
  /** Goes on to what's next, from the top of the page. */
  function next(s: Sitting) {
    (document.activeElement as HTMLElement | null)?.blur();      // the button stays for the next one, and Space would press it again
    if (s.cards.length || s.left.length) keep(s); else finish(s);
    void tick().then(() => scrollTo(0, 0));
  }
  function finish(s: Sitting) { keep(null); over = Object.keys(s.first).length ? s : null; void tick().then(() => scrollTo(0, 0)); }
  function start() {
    if (!counted) return;
    const covers = picked.map((chapter) => ({ book: book.id, chapter }));
    if (exam) {
      const had = exam.covers.filter((c) => c.book === book.id).map((c) => c.chapter), rest = exam.covers.filter((c) => c.book !== book.id || !chapters.some((x) => x.id === c.chapter));
      if (had.filter((c) => chapters.some((x) => x.id === c)).sort().join() !== [...picked].sort().join()) void agenda.put({ ...exam, covers: [...rest, ...covers] });
    }
    const problems = deal(all.filter((d) => picked.includes(d.chapter)), app.saved.marks, app.saved.marked, length).map(idOf), cards = shuffle(unknown).slice(0, dealt);
    over = null;
    next({ chapters: picked, length, cards, left: problems, dealt: cards.length, all: problems, first: {}, typed: "", shown: false });
  }
  const show = () => keep({ ...sitting!, shown: true });
  function judge(right: boolean) {
    const s = sitting!;
    if (card) { app.setMark(`card:${s.cards[0]}`, right ? "right" : "missed"); next(turned(s, right)); return; }
    if (!again) for (const i of drill!.items) app.setMark(i, right ? "right" : "missed");
    next(answered(s, right));
  }

  function keys(e: KeyboardEvent) {
    if (!sitting || e.defaultPrevented) return;
    const at = e.target as HTMLElement;
    if (at.closest("textarea")) {
      if (e.key === "Escape") { e.preventDefault(); at.blur(); }
      else if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); at.blur(); show(); }
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey || at.closest("input, select, dialog, a, summary, .pop, [contenteditable=true]")) return;
    const press = e.key === " " || e.key === "Enter";
    if (press && at.closest("button:enabled") && !(e.key === " " && e.repeat)) return;      // it does what the button says
    if (e.key === " " && e.repeat) { e.preventDefault(); return; }      // held down, it would show a solution and judge it at once
    // Space only shows a problem's solution. A solution can be long, and Space then scrolls down it.
    const act = !sitting.shown ? (press ? show : undefined) : e.key === "ArrowRight" || card && e.key === " " && !e.shiftKey ? () => judge(true) : e.key === "ArrowLeft" || card && e.key === " " ? () => judge(false) : undefined;
    if (!act) return;
    e.preventDefault();
    act();
  }
</script>

<svelte:window onkeydown={keys} />

<article class="rehearse">
  {#if sitting && card}
    <p class="aside">{tr`Warm-up`}, {sitting.cards.length === 1 ? tr`1 card left` : tr`${sitting.cards.length} cards left`}</p>
    <h1>{card.term}</h1>
    {#if sitting.shown}
      <p><Inline id="card" runs={card.def} fixed /></p>
      <div class="judge" role="group" aria-label={tr`Did you know it?`}>
        <button class="missed" onclick={() => judge(false)}><kbd>←</kbd> {tr`Not yet`}</button>
        <button class="right" onclick={() => judge(true)}>{tr`I knew it`} <kbd>→</kbd></button>
      </div>
    {:else}<div class="bar"><button class="button" onclick={show}>{tr`Show definition`}</button><kbd>Space</kbd></div>{/if}
    <p class="leave"><button class="quiet" onclick={() => next({ ...sitting!, cards: [], shown: false })}>{tr`Skip to the problems`}</button></p>
  {:else if sitting && drill}
    {const n = $derived(Object.keys(sitting.first).length)}
    <h1>{tr`Problem ${again ? sitting.all.indexOf(idOf(drill)) + 1 : n + 1} of ${sitting.all.length}`}{again ? tr`, once more` : ""}</h1>
    {#key idOf(drill)}
      {#if drill.before.length}<div class="before"><p class="aside">{tr`It goes on from this one:`}</p><Blocks blocks={drill.before} fixed /></div>{/if}
      <Blocks blocks={drill.asks} fixed />
      <textarea class="grow" rows="3" aria-label={tr`Your own answer`} placeholder={tr`Work it out on paper, or type here`} value={sitting.typed} oninput={(e) => keep({ ...sitting!, typed: e.currentTarget.value })}></textarea>
      {#if sitting.shown}
        <section class="proof solution" aria-label={tr`Solution`}><div class="shown">{#each drill.solved as b (b.id)}{#if drill.solved.length > 1}<h3>{b.title}</h3>{/if}<Blocks blocks={b.blocks} />{/each}</div></section>
        <div class="judge" role="group" aria-label={tr`How did you do?`}>
          <button class="missed" onclick={() => judge(false)}><kbd>←</kbd> {tr`I missed it`}</button>
          <button class="right" onclick={() => judge(true)}>{tr`I got it right`} <kbd>→</kbd></button>
          <a class="quiet" href="#/{book.id}/{drill.section}/{drill.solved[0]!.id}">{tr`See it in the primer`}</a>
        </div>
      {:else}<div class="bar"><button class="button" onclick={show}>{tr`Show the solution`}</button><kbd>Space</kbd></div>{/if}
    {/key}
    <p class="leave"><span class="aside">{tr`You can leave, and go on from here later.`}</span> <button class="quiet" onclick={() => finish(sitting!)}>{tr`Finish now`}</button></p>
  {:else if over}
    {const right = $derived(Object.values(over.first).filter((m) => m === "right").length)}{const of = $derived(Object.keys(over.first).length)}
    <h1>{tr`Done`}</h1>
    <p>{tr`You got ${right} of ${of} right the first time.`}{#if right < of}{" "}{tr`What you missed comes first next time.`}{/if}</p>
    <ul class="scores">{#each scores as s (s.chapter)}{const c = $derived(chapters.find((c) => c.id === s.chapter)!)}<li><span>{#if s.right < s.of}<a href="#/{book.id}/{book.chapters.find((x) => x.id === s.chapter)!.sections[0]!.id}">{c.title}</a>{:else}{c.title}{/if}</span><span>{tr`${s.right} of ${s.of}`}</span></li>{/each}</ul>
    <div class="bar"><button class="button" onclick={() => { picked = over!.chapters.filter((c) => chapters.some((x) => x.id === c)); length = over!.length; over = null; }}>{tr`Rehearse again`}</button><a class="quiet" href="#/courses">{tr`Back to Courses`}</a></div>
  {:else if loaded}
    <h1>{exam ? tr`Rehearse for ${exam.title}` : tr`Rehearse for an exam`}</h1>
    {#if agenda.problem}<p role="alert">{agenda.problem}</p>{/if}
    {#if chapters.length}
      <form onsubmit={(e) => { e.preventDefault(); start(); }}>
        <fieldset>
          <legend>{tr`What’s on the exam`}</legend>
          {#each chapters as c (c.id)}<label><input type="checkbox" checked={picked.includes(c.id)} onchange={(e) => { picked = e.currentTarget.checked ? [...picked, c.id] : picked.filter((x) => x !== c.id); }} /> <span>{c.title}</span> <small>{c.problems === 1 ? tr`1 problem` : tr`${c.problems} problems`}</small></label>{/each}
          <button type="button" class="quiet" onclick={() => { picked = picked.length === chapters.length ? [] : chapters.map((c) => c.id); }}>{picked.length === chapters.length ? tr`Clear all` : tr`Choose all`}</button>
        </fieldset>
        <fieldset>
          <legend>{tr`How long`}</legend>
          {#each [["short", tr`Short`], ["medium", tr`Medium`], ["all", tr`Everything`]] as const as [is, name] (is)}{const n = $derived(Math.min(counted, LENGTHS[is]))}<label><input type="radio" name="length" value={is} checked={length === is} onchange={() => { length = is; }} /> <span>{name}</span> <small>{!counted ? "" : n === 1 ? tr`1 problem` : tr`${n} problems`}</small></label>{/each}
        </fieldset>
        <p class="aside">{tr`Problems you missed come first, then ones you haven’t tried, then the rest.`}{#if dealt}{" "}{dealt === 1 ? tr`Before them, 1 flashcard you don’t know yet.` : tr`Before them, ${dealt} flashcards you don’t know yet.`}{/if}</p>
        <div class="bar"><button class="button" disabled={!counted}>{tr`Start`}</button>{#if !counted}<span class="aside">{tr`Choose at least one chapter.`}</span>{/if}</div>
      </form>
    {:else}<p class="empty">{tr`This book has no problems with solutions to rehearse.`}</p>{/if}
  {/if}
</article>
