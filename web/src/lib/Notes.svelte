<script lang="ts">
  import { tr, word } from "./lang";
  import type { Backlink, Chapter, Highlight } from "../../../server/types";
  import Markdown from "./Markdown.svelte";
  import Status from "./Status.svelte";
  import { address, nameOf } from "../../../server/address";
  import { app } from "./state.svelte";
  import { texts } from "./text";

  let { chapter }: { chapter?: Chapter } = $props();
  const book = $derived(app.book!);

  function marks(c: Chapter): { title: string; items: Highlight[]; gone?: true }[] {
    const left = book.slides ? app.saved.highlights.filter((h) => h.was !== undefined) : [];
    return [...c.sections.flatMap((s) => {
      const items = app.saved.highlights.filter((h) => h.section === s.id && h.was === undefined);
      if (!items.length) return [];
      const order = new Map(texts(s).map(([id], i) => [id, i]));
      const rank = (h: Highlight) => (order.get(h.spans[0]!.b) ?? 0) * 1e6 + h.spans[0]!.s;
      return [{ title: s.title, items: items.sort((a, b) => rank(a) - rank(b)) }];
    }), ...left.length ? [{ title: tr`From an earlier version of the deck`, items: left, gone: true as const }] : []];
  }
  const chapters = $derived(chapter ? [chapter] : book.chapters.filter((c) => app.saved.notes[c.id]?.trim() || marks(c).length));
  const unit = $derived(chapter?.label.match(/^(Lesson|Essay|Selection) /)?.[1]!.toLowerCase() ?? (book.article ? "article" : book.slides ? "deck" : "chapter"));
  const name = (c: Chapter) => (c.label ? `${c.label}: ${c.title}` : c.title);
  const file = $derived(`/api/export/${book.id}${chapter ? `/${chapter.id}` : ""}`);
  /** The file is made from what's saved, so the last words typed are saved first. */
  async function download(e: MouseEvent) {
    e.preventDefault();
    if (await app.settle()) location.href = file;
  }
  // Notes elsewhere that link here.
  let links = $state.raw<Backlink[]>([]);
  $effect(() => {
    let gone = false;
    void app.settle().then(() => fetch(`/api/linked/${book.id}${chapter ? `/${chapter.id}` : ""}`)).then((r) => (r.ok ? r.json() : [])).then((l) => { if (!gone) links = l; }).catch(() => { /* they're extra */ });
    return () => { gone = true; };
  });
</script>

{#snippet linked()}{#each links as l (l.to)}<a href={l.to}><small>{l.name}{l.book && `, ${l.book}`}</small><span>{l.line}</span></a>{/each}{/snippet}

<article class="notes">
  <header>
    <p>{chapter ? name(chapter) : book.title}</p>
    <div class="top">
      <h1>{chapter ? tr`My notes` : tr`All notes`}</h1>
      {#if chapter}<Status url="/api/notes/{book.id}/{chapter.id}" />{/if}
      <a class="button" href={file} download onclick={download}>{tr`Export as Markdown`}</a>
    </div>
  </header>

  {#if !chapter && links.length}
    <h2>{tr`Mentioned in`}</h2>
    <div class="linked mentions">{@render linked()}</div>
  {/if}
  {#if chapter}
    {#if app.kept?.url === `/api/notes/${book.id}/${chapter.id}`}<p class="told" role="alert">{tr`These notes were changed in two places. The other version is now “${nameOf(app.kept.path)}”.`} <a href={address(app.kept.path)}>{tr`Open it`}</a></p>{/if}
    {#key app.turns[`/api/notes/${book.id}/${chapter.id}`]}<Markdown text={app.saved.notes[chapter.id] ?? ""} label={tr`Notes on ${name(chapter)}`} hint={tr`What do you want to remember from this ${word(unit)}? Type @ to refer to a book or paper, [@ to cite a paper, [[ to link to other notes, or / to add a heading, a list, a table and more.`} from="{book.id}/{chapter.id}" outline onchange={(t) => app.setNote(chapter.id, t)} />{/key}
  {:else if !chapters.length && !links.length}
    <p class="empty">{tr`You haven’t made any notes yet. Select some text while you read to highlight it or attach a note.`}</p>
  {/if}

  {#each chapters as c (c.id)}
    {#if !chapter}
      <h2><a href="#/{book.id}/{c.id}.notes">{name(c)}</a></h2>
      {#if app.saved.notes[c.id]?.trim()}<Markdown text={app.saved.notes[c.id]!.trim()} label={tr`Notes on ${name(c)}`} />{/if}
    {/if}
    {#each marks(c) as g}
      <h3>{g.title}</h3>
      {#each g.items as h (h.id)}
        <div class="kept">
          {#if g.gone}<mark class="hl {h.color}">{h.spans.map((s) => s.q).join(" ")}</mark>{:else}<a href="#/{book.id}/{h.section}/{h.spans[0]!.b}"><mark class="hl {h.color}">{h.spans.map((s) => s.q).join(" ")}</mark></a>{/if}
          {#if h.note.trim()}<p class="written">{h.note}</p>{/if}
          {#if g.gone}<p class="none">{h.was} <button class="quiet" onclick={() => app.removeHighlight(h.id)}>{tr`Delete`}</button></p>{/if}
        </div>
      {/each}
    {/each}
  {/each}

  {#if chapter && links.length}
    <section class="linked">
      <h2>{tr`Linked from`}</h2>
      {@render linked()}
    </section>
  {/if}
</article>
