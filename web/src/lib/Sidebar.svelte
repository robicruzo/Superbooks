<script lang="ts">
  import { tick } from "svelte";
  import { brief, lasting, tr, word } from "./lang";
  import type { Chapter, TextBlock } from "../../../server/types";
  import { pace, size } from "../../../server/pace";
  import { apart, app, folderPath, short } from "./state.svelte";
  import Bookmark from "./Bookmark.svelte";
  import BookTags from "./BookTags.svelte";
  import DeleteBook from "./DeleteBook.svelte";
  import MoveDeck from "./MoveDeck.svelte";
  import Star from "./Star.svelte";
  import Tick from "./Tick.svelte";
  import { tabs } from "./tabs.svelte";

  let { current, onsearch, onfocus, onpresent, onlisten }: { current: string; onsearch: () => void; onfocus?: () => void; onpresent?: (full: boolean) => void; onlisten?: () => void } = $props();
  const book = $derived(app.book!);
  const here = $derived(book.chapters.find((c) => current.startsWith(c.id + ".")));
  let nav: HTMLElement;
  /** The course a deck is in goes by its primer. */
  const primer = $derived(book.slides && app.course.find((b) => !b.slides));
  const decks = $derived(book.course && !book.slides ? app.course.filter((b) => b.slides).sort((a, b) => a.title.localeCompare(b.title, "en", { numeric: true })) : []);

  $effect(() => {
    void [current, app.contents];      // it was out of sight while the contents were hidden
    nav.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  });
  /** The number beside a chapter's title. A label such as "Prologue" is too wide for that column. */
  const number = (c: Chapter) => c.label.replace(/^Sections? ([\d.]+).*/, "$1").replace(/^(Lesson|Chapter|Essay|Appendix|Selection) /, "").match(/^.{0,4}$/)?.[0] ?? "";
  const whole = (c: Chapter) => c.sections.filter((s) => !s.extra || book.reference).length;
  const count = (c: Chapter) => c.sections.filter((s) => app.done.has(s.id)).length;
  const heads = $derived((app.section(current)?.blocks ?? []).filter((b): b is TextBlock => b.t === "h2"));
  const marked = $derived(book.chapters.filter((c) => app.saved.bookmarks.includes(c.id)));
  let shown = $state(localStorage.getItem("bookmarks") !== "closed");
  /** What a page is called on the arrows. */
  function named(page: string): string {
    if (page === "notes") return tr`All notes`;
    if (page === "missed") return book.graphs ? tr`Come back to these` : tr`Missed items`;
    if (page.split("/")[0] === "rehearse") return tr`Rehearse for an exam`;
    const c = book.chapters.find((c) => page.startsWith(c.id + "."));
    if (c && page === `${c.id}.notes`) return tr`Notes on ${c.title}`;
    return `${c?.label ? `${c.label}, ` : ""}${app.section(page)?.title ?? ""}`;
  }
  const usual = $derived(size(book).paragraph);
  const total = $derived(app.sections.filter((s) => !s.extra).length);
  const done = $derived(app.sections.filter((s) => app.done.has(s.id)).length);
  /** How far you are, in one line, and what the link to your reading time says. */
  const spent = $derived(`${tr`${lasting(app.saved.time.seconds / 60)} spent`}${usual ? tr`, about ${brief(usual / pace(app.saved.all, app.saved.time) * 60)} a paragraph` : ""}`);
  const stats = $derived([!book.reference && !book.article ? tr`${done} of ${total} sections` : "", !book.reference && app.minutesLeft ? tr`${lasting(app.minutesLeft, true)} left` : app.saved.time.seconds >= 60 ? tr`${lasting(app.saved.time.seconds / 60)} spent` : ""].filter(Boolean).join(", "));
  /** Takes sections out of a preview, and goes on to the next one that could go. */
  async function remove(e: MouseEvent, sections: string[]) {
    const all = () => [...nav.querySelectorAll<HTMLElement>(".takeout")], at = all().indexOf(e.currentTarget as HTMLElement);
    await app.recast("cut", sections);
    await tick();
    (all()[at] ?? all().at(-1))?.focus({ preventScroll: true });
  }
  /** Sections of a preview that are ticked, to be joined or removed together. */
  let picking = $state(false), picked = $state<string[]>([]), from = "";
  const ids = $derived(app.sections.map((s) => s.id));
  const chosen = $derived(ids.filter((id) => picked.includes(id)));
  const together = $derived(ids.indexOf(chosen.at(-1) ?? "") - ids.indexOf(chosen[0] ?? "") === chosen.length - 1);
  function pick(e: MouseEvent, sections: string[]) {
    const on = (e.currentTarget as HTMLInputElement).checked;
    let some = sections;
    // With Shift, all from the last one to this one.
    if (e.shiftKey && ids.includes(from)) { const all = [from, ...sections].map((s) => ids.indexOf(s)); some = ids.slice(Math.min(...all), Math.max(...all) + 1); }
    from = sections[0]!;
    picked = on ? [...picked, ...some] : picked.filter((s) => !some.includes(s));
  }
  function unpick() { picking = false; picked = []; from = ""; }
  async function use(what: "cut" | "join") { const sections = chosen; unpick(); await app.recast(what, sections); }
</script>

<svelte:window onkeydown={(e) => { if (picking && e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); unpick(); } }} />

{#snippet takeout(title: string, sections: string[])}
  {#if picking}<input class="pick" type="checkbox" aria-label={tr`Select ${title}`} checked={sections.every((s) => picked.includes(s))} indeterminate={sections.some((s) => picked.includes(s)) && !sections.every((s) => picked.includes(s))} onclick={(e) => pick(e, sections)} />
  {:else if app.preview && sections.length < app.sections.length}<button class="takeout" aria-label={tr`Remove ${title}`} title={tr`Remove`} onclick={(e) => remove(e, sections)}><svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg></button>{/if}
{/snippet}

<aside>
  <header>
    {#if !app.preview}<div class="topline"><a class="back" href={primer ? `#/${primer.id}` : book.article ? "#/articles" : book.course ? "#/courses" : book.programming ? "#/programming" : book.folder ? folderPath(book.folder) : "#/"}>{primer ? book.course!.code : book.article ? tr`Articles` : book.course ? tr`Courses` : book.programming ? tr`Programming` : book.folder?.split("/").at(-1) ?? tr`Library`}</a>
      <span class="arrows">
        {#snippet arrow(way: "back" | "on", to: string | undefined, says: string, d: string)}
          <button disabled={!to} aria-label={says} title={says} onclick={() => tabs.step(way)}><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path {d} fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" /></svg></button>
        {/snippet}
        {@render arrow("back", tabs.before, tabs.before ? tr`Back to ${named(tabs.before)}` : tr`Back`, "M13 8H3m4-4L3 8l4 4")}
        {@render arrow("on", tabs.after, tabs.after ? tr`Forward to ${named(tabs.after)}` : tr`Forward`, "M3 8h10M9 4l4 4-4 4")}
      </span></div>{/if}
    {#if apart(book) || book.article || app.preview}<p class="book">{short(book)}</p>{#if book.slides && !primer}<p class="count">{book.edition}</p>{/if}
    {:else}<div class="named"><p class="book">{short(book)}</p><Star id={book.id} title={short(book)} on={app.saved.star} /></div>
    {#key book.id}<BookTags />{/key}{/if}
    {#if !book.reference && !book.article && !app.preview}<progress max={total} value={done} aria-label={tr`Sections complete`}></progress>
    {/if}
    {#if stats && !app.preview}<p class="count">{#if app.saved.time.seconds >= 60}<a href="#/time" title={spent}>{stats}</a>{:else}{stats}{/if}</p>
    {:else if app.preview && !book.reference}<p class="count">{tr`${done} of ${total} sections complete`}</p>{/if}
    <button class="find" onclick={onsearch}><span>{book.article ? tr`Search article and notes` : app.preview ? tr`Search this book` : book.slides ? tr`Search deck and notes` : tr`Search book and notes`}</span><kbd>/</kbd></button>
    {#if onfocus || onpresent || onlisten}<div class="modes">
      {#if onfocus}<button title={tr`Read one sentence at a time`} onclick={onfocus}>{tr`Focus`}<kbd>F</kbd></button>{/if}
      {#if onpresent}<button title={tr`Read the page full screen`} onclick={() => onpresent(true)}>{tr`Full screen`}<kbd>D</kbd></button>
      <button title={tr`Read as slides`} onclick={() => onpresent(false)}>{tr`Slides`}<kbd>S</kbd></button>{/if}
      {#if onlisten}<button onclick={onlisten}>{tr`Listen`}<kbd>L</kbd></button>{/if}
    </div>{/if}
    {#if app.preview && ids.length > 1}
      {#if picking}<div class="gathered"><p role="status">{!chosen.length ? tr`Tick the sections to join. Shift-click ticks all in between.` : together ? chosen.length === 1 ? tr`1 section selected` : tr`${chosen.length} sections selected` : tr`To be joined, sections have to follow each other.`}</p>
        <button class="button" disabled={chosen.length < 2 || !together} onclick={() => use("join")}>{tr`Join`}</button>
        <button class="quiet" disabled={!chosen.length || chosen.length === ids.length} onclick={() => use("cut")}>{tr`Remove`}</button><button class="quiet" onclick={unpick}>{tr`Cancel`}</button></div>
      {:else}<button class="find" onclick={() => (picking = true)}><span>{tr`Select sections`}</span></button>{/if}
    {/if}
  </header>

  {#if marked.length && !book.slides}
    <details class="bookmarks" open={shown} ontoggle={(e) => { shown = e.currentTarget.open; if (shown) localStorage.removeItem("bookmarks"); else localStorage.setItem("bookmarks", "closed"); }}>
      <summary>{tr`Bookmarks`} <span>{marked.length}</span></summary>
      <ul>{#each marked as c (c.id)}<li><a href="#/{book.id}/{c.sections[0]!.id}" title={c.title}>{number(c)} {c.title}</a></li>{/each}</ul>
    </details>
  {/if}

  <nav bind:this={nav} aria-label={tr`Contents`}>
    {#each book.chapters as c, i (c.id)}
      {#if i > 0 && c.part !== book.chapters[i - 1]!.part}
        <p class="part">{c.part ?? tr`Reference`}</p>
      {/if}
      {#if !book.slides}<div class="chapline"><a class={["chapter", { open: c === here }]} aria-current={c.sections.length === 1 && c.sections[0]!.id === current && !book.reference && c.sections[0]!.title === c.title ? "page" : undefined} href="#/{book.id}/{c.sections[0]!.id}">
        <span class="num">{number(c)}</span>
        <span>{c.title}</span>
        {#if whole(c) && count(c) >= whole(c)}<Tick />{:else if count(c)}<span class="n">{count(c)}/{whole(c)}</span>{/if}
      </a>{#if !book.article && !app.preview}<Bookmark {c} open={c === here} />{/if}{@render takeout(c.title, c.sections.map((s) => s.id))}</div>{/if}
      {#if c === here || book.slides}
        <ul class={{ alone: book.slides }}>
          {#each !book.reference && c.sections.length === 1 && c.sections[0]!.title === c.title ? [] : c.sections as s, j (s.id)}
            <li class={{ nested: s.sub }}>
              <a href="#/{book.id}/{s.id}" aria-current={s.id === current ? "page" : undefined}>
                <span>{s.with ? s.with : j === 0 && s.title === c.title && c.sections.length > 1 ? tr`Opening` : s.title}</span>
                {#if app.done.has(s.id)}<Tick />{/if}
              </a>{@render takeout(s.title, [s.id])}
              {#if book.reference && s.id === current && heads.length}
                <ul class="heads">{#each heads as h (h.id)}<li><a href="#/{book.id}/{s.id}/{h.id}">{h.r.map(([t]) => t).join("")}</a></li>{/each}</ul>
              {/if}
            </li>
          {/each}
          {#if !app.preview}<li class="mine">
            <a href="#/{book.id}/{c.id}.notes" aria-current={current === `${c.id}.notes` ? "page" : undefined}>{tr`My notes on this ${word(c.label.match(/^(Lesson|Essay|Selection) /)?.[1]!.toLowerCase() ?? (book.article ? "article" : book.slides ? "deck" : "chapter"))}`}</a>
          </li>{/if}
        </ul>
      {/if}
    {/each}
    {#if decks.length}<p class="part" id="decks">{tr`Slides`}</p>
      <ul class="alone" aria-labelledby="decks">{#each decks as d (d.id)}<li><a href="#/{d.id}">{d.title}</a></li>{/each}</ul>{/if}
    {#if !app.preview && !book.article}<div class="last">{#key book.id}{#if book.slides}<MoveDeck />{/if}<DeleteBook />{/key}</div>{/if}
  </nav>

  {#if !app.preview || app.missed.length}<footer>
    {#if !app.preview}<a href="#/{book.id}/notes" aria-current={current === "notes" ? "page" : undefined}>{tr`All notes`}</a>{/if}
    {#if app.missed.length}<a href="#/{book.id}/missed" aria-current={current === "missed" ? "page" : undefined}>{book.graphs ? tr`Come back to` : tr`Missed items`} ({app.missed.length})</a>{/if}
  </footer>{/if}
</aside>
