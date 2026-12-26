<script lang="ts">
  import type { Chapter, Highlight } from "../../../server/types";
  import { app } from "./state.svelte";
  import { texts } from "./text";

  let { chapter }: { chapter?: Chapter } = $props();
  const book = $derived(app.book!);

  function marks(c: Chapter): { title: string; items: Highlight[] }[] {
    return c.sections.flatMap((s) => {
      const items = app.saved.highlights.filter((h) => h.section === s.id);
      if (!items.length) return [];
      const order = new Map(texts(s).map(([id], i) => [id, i]));
      const rank = (h: Highlight) => (order.get(h.spans[0]!.b) ?? 0) * 1e6 + h.spans[0]!.s;
      return [{ title: s.title, items: items.sort((a, b) => rank(a) - rank(b)) }];
    });
  }
  const chapters = $derived(chapter ? [chapter] : book.chapters.filter((c) => app.saved.notes[c.id]?.trim() || marks(c).length));
  const unit = $derived(chapter?.label.match(/^(Lesson|Essay|Selection) /)?.[1]!.toLowerCase() ?? (book.article ? "article" : "chapter"));
  const name = (c: Chapter) => (c.label ? `${c.label}: ${c.title}` : c.title);
</script>

<article class="notes">
  <header>
    <p>{chapter ? name(chapter) : book.title}</p>
    <h1>{chapter ? "My notes" : "All notes"}</h1>
  </header>

  {#if chapter}
    <textarea class="grow page" rows="10" aria-label="Notes on {name(chapter)}" placeholder="What do you want to remember from this {unit}?"
      value={app.saved.notes[chapter.id] ?? ""} oninput={(e) => app.setNote(chapter.id, e.currentTarget.value)}></textarea>
    <p class="status">{app.unsaved ? "Not saved yet" : app.saving ? "Saving…" : "Saved on this Mac"}</p>
    {#if !marks(chapter).length}<p class="empty">Highlights you make in this {unit} will be listed here. To make one, select some text while you read.</p>{/if}
  {:else}
    <p><a class="button" href="/api/export/{book.id}" download>Export as Markdown</a></p>
    {#if !chapters.length}<p class="empty">You haven’t made any notes yet. Select some text while you read to highlight it or attach a note.</p>{/if}
  {/if}

  {#each chapters as c (c.id)}
    {#if !chapter}
      <h2><a href="#/{book.id}/{c.id}.notes">{name(c)}</a></h2>
      {#if app.saved.notes[c.id]?.trim()}<p class="written">{app.saved.notes[c.id]}</p>{/if}
    {/if}
    {#each marks(c) as g}
      <h3>{g.title}</h3>
      {#each g.items as h (h.id)}
        <div class="kept">
          <a href="#/{book.id}/{h.section}/{h.spans[0]!.b}"><mark class="hl {h.color}">{h.spans.map((s) => s.q).join(" ")}</mark></a>
          {#if h.note.trim()}<p class="written">{h.note}</p>{/if}
        </div>
      {/each}
    {/each}
  {/each}
</article>
