<script lang="ts">
  import { lasting, tr, word as named } from "./lang";
  import { tick, untrack } from "svelte";
  import type { Highlight, Section, Span } from "../../../server/types";
  import { ahead, before, pace, size } from "../../../server/pace";
  import AddWord from "./AddWord.svelte";
  import SayWord from "./SayWord.svelte";
  import Blocks from "./Blocks.svelte";
  import Cards from "./Cards.svelte";
  import Definition from "./Definition.svelte";
  import Focus from "./Focus.svelte";
  import Inline from "./Inline.svelte";
  import Mentions from "./Mentions.svelte";
  import { askable, draftKey, heading, withAnswer } from "./recall";
  import { apart, app, COLORS, go } from "./state.svelte";
  import { tabs } from "./tabs.svelte";
  import { script } from "../../../server/listen";
  import { listener } from "./listen.svelte";
  import { caret, credits, nodes, picture, selectedSpans, within } from "./text";

  let { section, block }: { section: Section; block?: string } = $props();
  const chapter = $derived(app.chapterOf(section.id)!);
  const first = $derived(chapter.sections[0] === section);
  const index = $derived(app.sections.indexOf(section));
  const [prev, next] = $derived([app.sections[index - 1], app.sections[index + 1]]);
  const cut = $derived(section.cardsAt ? section.blocks.findIndex((b) => b.id === section.cardsAt) + 1 : 0);
  const arriving = app.focusing;      // from the section before, rather than by turning it on here
  const isDone = $derived(app.done.has(section.id));
  /** The book ends here: only an index and the like come after. So the page stays when you're done with it. */
  const closing = $derived(!app.book!.reference && !app.book!.article && !apart(app.book!) && !section.extra && app.sections.slice(index + 1).every((s) => s.extra));
  const whole = $derived(closing && app.sections.every((s) => s.extra || s === section || app.done.has(s.id)));
  /** How long the next section is. It doesn't change while you're here. */
  const length = $derived.by(() => {
    const to = next;
    return to ? untrack(() => { const m = ahead(app.book!, to, pace(app.saved.all, app.saved.time)); return m === null ? "" : m < 5 ? tr`under 5 min` : tr`about ${lasting(m)}`; }) : "";
  });

  let article = $state<HTMLElement>(undefined!);
  let picked = $state<{ spans: Span[]; x: number; y: number } | null>(null);
  let saying = $state<{ form: string; line: string; x: number; y: number } | null>(null);
  let adding = $state<{ form: string; sentence: string; at: string; x: number; y: number } | null>(null);
  let asked = $state<{ form: string; loose: boolean; at: { section: string; b: string }; x: number; y: number } | null>(null);      // where a word came up before
  const word = $derived(picked && picture(article, picked.spans));
  let spot = $state<{ x: number; y: number } | null>(null);
  let tops = $state<Record<string, number>>({});
  const noted = $derived(app.saved.highlights.filter((h) => h.section === section.id && h.was === undefined && h.note.trim()));
  let about = $state<string>();      // the key term under the highlight being edited
  const editing = $derived(app.saved.highlights.find((h) => h.id === app.editing && h.section === section.id));

  $effect(() => { app.visit(section.id); });

  // A section read on the page is timed as a whole, from where you came in. By sentence, each paragraph is.
  let from = 0, breaks = 0, stepped = false;
  $effect(() => {
    const book = app.book!, id = section.id;
    untrack(() => { app.clock.begin(book.id); from = app.clock.read(); breaks = app.clock.breaks; });
    return () => app.clock.end();
  });
  $effect(() => { if (app.focusing && !app.clear || listener.playing && listener.at(section.id)) stepped = true; });      // a voice has its own pace
  function timed() {
    if (stepped || isDone || section.extra || app.clock.breaks !== breaks) return;
    const all = (size(app.book!).sections.get(section.id) ?? []).reduce((n, [, w]) => n + w, 0);
    app.clock.pace(all - before(app.book!, section.id, block), app.clock.read() - from);
  }

  // Where you are is kept once you've been here long enough to be reading, not just looking.
  $effect(() => {
    let settled: ReturnType<typeof setTimeout> | undefined, reading = false;
    const keep = () => {
      if (!reading || app.focusing && !app.clear || document.hidden || listener.playing && listener.at(section.id)) return;
      // The middle of the screen, which is also where the paragraph is put on the way back.
      const el = scrollY > 100 && [...article.querySelectorAll(".text[data-b]")].find((x) => !x.closest(".pop") && x.getBoundingClientRect().bottom > innerHeight / 2);
      app.place(section.id, (el && el.closest<HTMLElement>("[data-id]")?.dataset.id) || "");
    };
    const moved = () => { clearTimeout(settled); settled = setTimeout(keep, 400); };
    const begun = setTimeout(() => { reading = true; keep(); }, 15_000);
    addEventListener("scroll", moved, { passive: true });
    return () => { clearTimeout(settled); clearTimeout(begun); removeEventListener("scroll", moved); };
  });

  $effect(() => {
    const target = block;
    void tick().then(() => {
      if (!target) { if (!tabs.restore()) scrollTo(0, 0); return; }
      const el = article.querySelector<HTMLElement>(`[data-b="${CSS.escape(target)}"]`) ?? article.querySelector<HTMLElement>(`[data-id="${CSS.escape(target)}"]`);
      if (!el) return;
      el.scrollIntoView({ block: "center" });
      el.classList.add("found");
      setTimeout(() => el.classList.remove("found"), 2200);
    });
  });

  const at = (r: DOMRect) => {
    const a = article.getBoundingClientRect();
    return { x: Math.min(Math.max(r.left + r.width / 2 - a.left, 190), a.width - 190), y: r.bottom - a.top + 8 };
  };

  function pick() {
    const spans = app.preview ? null : selectedSpans(article);
    if (!spans) { picked = null; return; }
    const rects = getSelection()!.getRangeAt(0).getClientRects();
    app.editing = adding = saying = asked = null;
    picked = { spans, ...at(rects[rects.length - 1] ?? getSelection()!.getRangeAt(0).getBoundingClientRect()) };
  }

  /** A word chosen with the keys. The voice waits until you're done with it. */
  function choose(word: Range) {
    const all = getSelection()!;
    all.removeAllRanges();
    all.addRange(word);
    pick();
    if (picked) listener.hold();
  }
  $effect(() => { if (listener.held && !picked && !adding && !saying && !asked && !app.editing && !app.footnote) untrack(() => { getSelection()?.removeAllRanges(); listener.release(); }); });

  function highlight(color: string, withNote = false) {
    if (!picked) return;
    const h = app.addHighlight(section.id, $state.snapshot(picked.spans), color);
    const where = { x: picked.x, y: picked.y };
    getSelection()?.removeAllRanges();
    picked = null;
    if (withNote) { spot = where; about = undefined; app.editing = h.id; }
  }

  function addWord() {
    adding = { ...word!, at: `${app.book!.id}/${section.id}/${picked!.spans[0]!.b}`, x: picked!.x, y: picked!.y };
    getSelection()?.removeAllRanges();
    picked = null;
  }

  function sayWord() {
    const { b, s } = picked!.spans[0]!;
    saying = { form: word!.form, line: script(app.book!, section.id).find((l) => l.b === b && l.s <= s && s < l.e)?.say ?? "", x: picked!.x, y: picked!.y };
    getSelection()?.removeAllRanges();
    picked = null;
  }

  function askWord() {
    const { form, sentence } = word!;
    asked = { form, loose: sentence.replace(/^[^\p{L}]+/u, "").startsWith(form), at: { section: section.id, b: picked!.spans[0]!.b }, x: picked!.x, y: picked!.y };
    getSelection()?.removeAllRanges();
    picked = null;
  }

  async function edit(id: string) {
    const marks = article.querySelectorAll(`[data-h="${id}"]`);
    const el = marks[marks.length - 1];
    if (!el) return;
    const rects = el.getClientRects();
    spot = at(rects[rects.length - 1]!);
    picked = null;
    app.editing = id;
  }

  function click(e: MouseEvent) {
    const el = (e.target as HTMLElement).closest<HTMLElement>("[data-h]");
    if (el && getSelection()?.isCollapsed) { void edit(el.dataset.h!); about = (e.target as HTMLElement).closest<HTMLElement>("[data-term]")?.dataset.term; }
    else hear(e);
  }

  /** While the section is read aloud, clicking a sentence goes on from there. */
  function hear(e: MouseEvent) {
    const on = e.target as HTMLElement, spot = listener.at(section.id) && !app.focusing && getSelection()?.isCollapsed && !on.closest("a, button, textarea, input, select, summary, [data-term], .pop") ? caret(e) : null;
    const el = on.closest<HTMLElement>("[data-id]")?.querySelector<HTMLElement>(":scope > .text[data-b]");
    if (!spot || !el?.contains(spot.node)) return;
    let at = spot.offset;
    for (const n of nodes(el)) { if (n === spot.node) break; at += n.length; }
    const n = listener.lines.findLastIndex((l) => l.b === el.dataset.b && l.s <= at);
    if (n >= 0) listener.start(section.id, n);
  }

  function away(e: PointerEvent) {
    const on = e.target as HTMLElement;
    if (!on.closest(".pop, [data-h], .margin")) app.editing = adding = asked = null;
    if (!on.closest(".pop, .player")) saying = null;
  }

  const remember = (h: Highlight, note: string) => { h.note = note; app.saveHighlight(h); };
  const recolor = (h: Highlight, color: string) => { h.color = color; app.saveHighlight(h, 0); };
  const focus = (el: HTMLElement) => { el.focus({ preventScroll: true }); };

  // Line margin notes up with their highlights, pushing later ones down when they would overlap.
  let margin = $state<HTMLElement>();
  function place() {
    if (!margin) return;
    const base = article.getBoundingClientRect().top;
    const found = noted.map((h) => ({ id: h.id, y: (article.querySelector(`[data-h="${h.id}"]`)?.getBoundingClientRect().top ?? base) - base })).sort((a, b) => a.y - b.y);
    let floor = 0;
    const out: Record<string, number> = {};
    for (const { id, y } of found) {
      out[id] = Math.max(y, floor);
      floor = out[id] + (margin.querySelector<HTMLElement>(`[data-n="${id}"]`)?.offsetHeight ?? 0) + 10;
    }
    tops = out;
  }
  $effect(() => {
    for (const h of noted) void [h.note, h.color];
    void tick().then(place);
  });
  $effect(() => {
    const watch = new ResizeObserver(place);
    watch.observe(article);
    return () => watch.disconnect();
  });

  // What the section was about, in the reader's words. Until it's in the notes, it's kept as a draft.
  const asks = $derived(askable(app.book!, section));
  const draft = untrack(() => draftKey(app.book!, section));
  let gist = $state(localStorage.getItem(draft) ?? ""), kept = $state(false);
  $effect(() => { if (gist.trim()) { localStorage.setItem(draft, gist); kept = false; } else localStorage.removeItem(draft); });
  function keepGist() {
    if (!gist.trim()) return;
    app.setNote(chapter.id, withAnswer(app.saved.notes[chapter.id] ?? "", heading(chapter, section), gist));
    localStorage.removeItem(draft);
    gist = ""; kept = true;
  }

  function finish() {
    const stay = closing && !isDone;
    timed();
    keepGist();
    if (!app.book!.reference && !section.extra) app.setDone(section.id, true);
    if (app.book!.article) go("articles");
    if (next && !stay) go(`${app.book!.id}/${next.id}`);
  }
</script>

<svelte:window onpointerdown={away} onkeydown={(e) => { if (e.key === "Escape" && (editing || picked || adding || saying || asked)) { app.editing = picked = adding = saying = asked = null; e.stopImmediatePropagation(); } }} />
<svelte:document onselectionchange={() => { if (getSelection()?.isCollapsed) picked = null; }} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<article bind:this={article} onpointerup={() => setTimeout(pick)} onkeyup={(e) => { if (e.shiftKey || e.key === "Shift") pick(); }} onclick={click}>
  {#if first}
    <header class="opening">
      {#if chapter.label}<p>{chapter.label}</p>{/if}
      <h1 data-id={app.preview && section.title === chapter.title ? section.id : undefined}>{chapter.title}</h1>
      {#if chapter.by}<p class="by">{chapter.by}</p>{/if}
      {#if app.book!.article}<p>{credits(app.book!.article)}{#if app.book!.article.url}. <a class="ref" href={app.book!.article.url} target="_blank" rel="noreferrer">{tr`Original`}</a>{/if}</p>{/if}
      {#each chapter.epigraph ?? [] as e}
        <blockquote><Inline id="epigraph" runs={e.q} fixed /><cite><Inline id="epigraph" runs={e.by} fixed /></cite></blockquote>
      {/each}
    </header>
    {#if section.title !== chapter.title && (section.title !== "Introduction" || app.book!.reference || app.book!.folder)}<h1 class="lead" data-id={app.preview ? section.id : undefined}>{section.title}</h1>{/if}
  {:else}
    <header>
      <p>{chapter.label ? `${chapter.label}, ` : ""}{chapter.title}</p>
      <h1 data-id={app.preview ? section.id : undefined}>{section.title}</h1>
    </header>
  {/if}

  {#if cut}<Blocks blocks={section.blocks.slice(0, cut)} />{/if}
  {#if section.cards?.length}<Cards cards={section.cards} />{/if}
  <Blocks blocks={section.blocks.slice(cut)} />

  <footer class="turn">
    {#if asks && !app.preview}<div class="recall">
      {#if app.recall}
        <label for="gist">{app.book!.article ? tr`What was this article about?` : tr`What was this section about?`}</label>
        <textarea id="gist" class="grow" rows="3" placeholder={tr`From memory, in a sentence or two`} bind:value={gist}></textarea>
        <p>
          {#if gist.trim() && isDone}<button class="button" onclick={() => { keepGist(); }}>{tr`Save to notes`}</button>{/if}
          <span role="status">{kept && !gist ? tr`Saved to your notes.` : isDone ? "" : app.book!.article ? tr`Goes into your notes on this article when you continue. Leave it empty to skip.` : app.book!.slides ? tr`Goes into your notes on this deck when you continue. Leave it empty to skip.` : tr`Goes into your notes on this chapter when you continue. Leave it empty to skip.`}</span>
          <button class="quiet" onclick={() => app.setRecall(false)}>{app.book!.article ? tr`Stop asking in articles` : app.book!.slides ? tr`Stop asking in this deck` : tr`Stop asking in this book`}</button>
        </p>
      {:else}<button class="quiet" onclick={() => app.setRecall(true)}>{app.book!.article ? tr`Ask me what each article was about` : tr`Ask me what each section was about`}</button>{/if}
    </div>{/if}
    {#if !app.book!.reference && !section.extra && !app.preview}<div class="finish">
      {#if isDone}
        <span>{app.book!.article ? tr`This is in your archive.` : whole ? tr`You finished this book.` : tr`You completed this section.`}</span><button class="quiet" onclick={() => app.setDone(section.id, false)}>{app.book!.article ? tr`Move it back to your list` : tr`Mark as not done`}</button>
      {:else}
        <button class="button" onclick={finish}>{app.book!.article ? tr`Done, move to archive` : whole ? tr`Finish book` : next && !closing ? tr`Complete and continue` : tr`Complete`}</button>
      {/if}
    </div>{/if}
    <div class={["ways", { lead: !app.preview && (isDone || app.book!.reference || section.extra) }]}>
      {#if prev}<a href="#/{app.book!.id}/{prev.id}"><small>{tr`Previous`}</small>{prev.title}</a>{:else}<span></span>{/if}
      {#if next}<a class="next" href="#/{app.book!.id}/{next.id}"><small>{tr`Next`}</small>{next.title}{#if length}<small>{length}</small>{/if}</a>{/if}
    </div>
  </footer>

  <div class="margin" bind:this={margin}>
    {#each noted as h (h.id)}
      <button data-n={h.id} class={[h.color, { active: app.editing === h.id }]} style:top="{tops[h.id] ?? 0}px" onclick={() => { about = undefined; void edit(h.id); }}>{h.note}</button>
    {/each}
  </div>

  {#if picked}
    <div class="pop bar" role="toolbar" aria-label={tr`Highlight`} style:left="{picked.x}px" style:top="{picked.y}px" {@attach (el) => { void picked; within(el); }}>
      {#each COLORS as c}<button class="swatch {c}" aria-label={tr`Highlight in ${named(c)}`} title={tr`Highlight in ${named(c)}`} onpointerdown={(e) => e.preventDefault()} onclick={() => highlight(c)}></button>{/each}
      <button class="quiet" onpointerdown={(e) => e.preventDefault()} onclick={() => highlight("yellow", true)}>{tr`Add note`}</button>
      {#if word}<button class="quiet" aria-keyshortcuts={listener.held ? "v" : undefined} onpointerdown={(e) => e.preventDefault()} onclick={addWord}>{#if listener.held}<kbd>V</kbd> {/if}{tr`Add to vocab`}</button>{/if}
      {#if word}<button class="quiet" aria-keyshortcuts={listener.held ? "e" : undefined} onpointerdown={(e) => e.preventDefault()} onclick={askWord}>{#if listener.held}<kbd>E</kbd> {/if}{tr`Earlier mentions`}</button>{/if}
      {#if word && listener.can(section.id)}<button class="quiet" aria-keyshortcuts={listener.held ? "s" : undefined} onpointerdown={(e) => e.preventDefault()} onclick={sayWord}>{#if listener.held}<kbd>S</kbd> {/if}{tr`Fix how it sounds`}</button>{/if}
    </div>
  {:else if adding}
    <AddWord {...adding} onclose={() => (adding = null)} />
  {:else if asked}
    <Mentions {...asked} onclose={() => (asked = null)} />
  {:else if saying}
    <SayWord {...saying} onclose={() => (saying = null)} />
  {:else if editing && spot}
    <div class="pop" role="dialog" aria-label={tr`Edit highlight`} style:left="{spot.x}px" style:top="{spot.y}px">
      {#if about && app.book!.terms?.[about]}<p class="about-term"><Definition slug={about} /></p>{/if}
      {#key editing.id}<textarea class="grow" rows="3" placeholder={tr`Add a note`} aria-label={tr`Note`} {@attach focus} value={editing.note} oninput={(e) => remember(editing, e.currentTarget.value)}></textarea>{/key}
      <div class="bar">
        {#each COLORS as c}<button class={["swatch", c, { on: editing.color === c }]} aria-label={tr`Change to ${named(c)}`} title={tr`Change to ${named(c)}`} onclick={() => recolor(editing, c)}></button>{/each}
        <button class="quiet" onclick={() => app.removeHighlight(editing.id)}>{tr`Remove`}</button>
        <button class="quiet" onclick={() => (app.editing = null)}>{tr`Done`}</button>
      </div>
    </div>
  {/if}
</article>
{#if app.focusing}{#key app.slides ? "slides" : app.full}<Focus {article} {section} {block} {arriving} last={!next} {closing} {whole} done={isDone} {length} after={next?.title ?? ""} {asks} bind:gist picking={!!picked} onword={choose} onend={finish} />{/key}{/if}
