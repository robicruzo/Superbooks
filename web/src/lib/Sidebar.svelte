<script lang="ts">
  import type { Chapter, TextBlock } from "../../../server/types";
  import { brief, lasting, pace, size } from "../../../server/pace";
  import { apart, app, folderPath, short } from "./state.svelte";
  import BookTags from "./BookTags.svelte";
  import Star from "./Star.svelte";
  import Tick from "./Tick.svelte";

  let { current, onsearch, onfocus, onpresent }: { current: string; onsearch: () => void; onfocus?: () => void; onpresent?: () => void } = $props();
  const book = $derived(app.book!);
  const here = $derived(book.chapters.find((c) => current.startsWith(c.id + ".")));
  let nav: HTMLElement;

  $effect(() => {
    void current;
    nav.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  });
  /** The number beside a chapter's title. A label such as "Prologue" is too wide for that column. */
  const number = (c: Chapter) => c.label.replace(/^Sections? ([\d.]+).*/, "$1").replace(/^(Lesson|Chapter|Essay|Appendix|Selection) /, "").match(/^.{0,4}$/)?.[0] ?? "";
  const whole = (c: Chapter) => c.sections.filter((s) => !s.extra || book.reference).length;
  const count = (c: Chapter) => c.sections.filter((s) => app.done.has(s.id)).length;
  const heads = $derived((app.section(current)?.blocks ?? []).filter((b): b is TextBlock => b.t === "h2"));
  const usual = $derived(size(book).paragraph);
  const total = $derived(app.sections.filter((s) => !s.extra).length);
  const done = $derived(app.sections.filter((s) => app.done.has(s.id)).length);
</script>

<aside>
  <header>
    <a class="back" href={book.article ? "#/articles" : book.course ? "#/courses" : book.programming ? "#/programming" : book.folder ? folderPath(book.folder) : "#/"}>{book.article ? "Articles" : book.course ? "Courses" : book.programming ? "Programming" : book.folder?.split("/").at(-1) ?? "Library"}</a>
    {#if apart(book) || book.article}<p class="book">{short(book)}</p>
    {:else}<div class="named"><p class="book">{short(book)}</p><Star id={book.id} title={short(book)} on={app.saved.star} /></div>
    {#key book.id}<BookTags />{/key}{/if}
    {#if !book.reference && !book.article}<progress max={total} value={done} aria-label="Sections complete"></progress>
    <p class="count">{done} of {total} sections complete</p>{/if}
    {#if !book.reference || app.saved.time.seconds >= 60}<p class="count left">
      {#if !book.reference && app.minutesLeft}<span>About {lasting(app.minutesLeft, true)} left</span>{/if}
      {#if app.saved.time.seconds >= 60}<a href="#/time" title="Your reading time">{lasting(app.saved.time.seconds / 60)} spent{usual ? `, about ${brief(usual / pace(app.saved.all, app.saved.time) * 60)} a paragraph` : ""}</a>{/if}
    </p>{/if}
    <button class="find" onclick={onsearch}><span>Search {book.article ? "article" : "book"} and notes</span><kbd>/</kbd></button>
    {#if onfocus}<button class="find" onclick={onfocus}><span>Read one sentence at a time</span><kbd>F</kbd></button>{/if}
    {#if onpresent}<button class="find" onclick={onpresent}><span>Read as slides</span><kbd>S</kbd></button>{/if}
  </header>

  <nav bind:this={nav} aria-label="Contents">
    {#each book.chapters as c, i (c.id)}
      {#if i > 0 && c.part !== book.chapters[i - 1]!.part}
        <p class="part">{c.part ?? "Reference"}</p>
      {/if}
      <a class={["chapter", { open: c === here }]} aria-current={c.sections.length === 1 && c.sections[0]!.id === current && !book.reference && c.sections[0]!.title === c.title ? "page" : undefined} href="#/{book.id}/{c.sections[0]!.id}">
        <span class="num">{number(c)}</span>
        <span>{c.title}</span>
        {#if whole(c) && count(c) >= whole(c)}<Tick />{:else if count(c)}<span class="n">{count(c)}/{whole(c)}</span>{/if}
      </a>
      {#if c === here}
        <ul>
          {#each !book.reference && c.sections.length === 1 && c.sections[0]!.title === c.title ? [] : c.sections as s, j (s.id)}
            <li class={{ nested: s.sub }}>
              <a href="#/{book.id}/{s.id}" aria-current={s.id === current ? "page" : undefined}>
                <span>{s.with ? s.with : j === 0 && s.title === c.title && c.sections.length > 1 ? "Opening" : s.title}</span>
                {#if app.done.has(s.id)}<Tick />{/if}
              </a>
              {#if book.reference && s.id === current && heads.length}
                <ul class="heads">{#each heads as h (h.id)}<li><a href="#/{book.id}/{s.id}/{h.id}">{h.r.map(([t]) => t).join("")}</a></li>{/each}</ul>
              {/if}
            </li>
          {/each}
          <li class="mine">
            <a href="#/{book.id}/{c.id}.notes" aria-current={current === `${c.id}.notes` ? "page" : undefined}>My notes on this {c.label.match(/^(Lesson|Essay|Selection) /)?.[1]!.toLowerCase() ?? (book.article ? "article" : "chapter")}</a>
          </li>
        </ul>
      {/if}
    {/each}
  </nav>

  <footer>
    <a href="#/{book.id}/notes" aria-current={current === "notes" ? "page" : undefined}>All notes</a>
    {#if app.missed.length}<a href="#/{book.id}/missed" aria-current={current === "missed" ? "page" : undefined}>{book.graphs ? "Come back to" : "Missed items"} ({app.missed.length})</a>{/if}
    <label>Theme
      <select value={app.theme} onchange={(e) => app.setTheme(e.currentTarget.value)}>
        <option value="auto">Match Mac</option><option value="light">Light</option><option value="dark">Dark</option>
      </select>
    </label>
  </footer>
</aside>
