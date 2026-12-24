<script lang="ts">
  import type { BookSummary } from "../../../server/types";
  import { app } from "./state.svelte";

  let { folder }: { folder?: string } = $props();
  const plain = (b: BookSummary) => b.title.replace(/^(The|A|An) /, "");
  const inside = (f: string) => (app.shelf ?? []).filter((b) => b.folder === f).sort((a, b) => plain(a).localeCompare(plain(b)));
  const folders = $derived(folder ? [] : [...new Set((app.shelf ?? []).flatMap((b) => b.folder ?? []))].sort().map((f) => ({ name: f, held: inside(f) })));
  const books = $derived(folder ? inside(folder) : (app.shelf ?? []).filter((b) => !b.folder));
</script>

<main class="library">
  {#if folder}<a class="back" href="#/">Library</a>{/if}
  <h1>{folder ?? "Your library"}</h1>
  {#if app.shelf?.length === 0}
    <p>No books yet. Import one from your terminal:</p>
    <pre>superbooks import path/to/book.pdf</pre>
  {:else if app.shelf && folder && !books.length}
    <p>There’s no folder with this name.</p>
  {/if}
  <ul>
    {#each folders as { name, held } (name)}
      <li>
        <a href="#/folder/{encodeURIComponent(name)}">
          <span class="stack">{#each held.slice(0, 3) as b (b.id)}<img src="/api/fig/{b.id}/cover.png" alt="" width="104" />{/each}</span>
          <span class="about">
            <strong>{name}</strong>
            <span class="where">{held.length} {held.length === 1 ? "book" : "books"}</span>
            <span class="button">Open folder</span>
          </span>
        </a>
      </li>
    {/each}
    {#each books as b (b.id)}
      <li>
        <a href="#/{b.id}">
          <img src="/api/fig/{b.id}/cover.png" alt="" width="150" />
          <span class="about">
            <strong>{b.title}</strong>
            <span>{b.author}</span>
            <span>{b.edition}</span>
            <span class="where">
              {#if b.reference}Reference{:else if b.done === b.sections}Finished{:else if b.last}{b.done} of {b.sections} sections complete{:else}{b.sections} sections{/if}
            </span>
            <span class="button">{b.reference ? "Open" : b.last ? "Continue reading" : "Start reading"}</span>
          </span>
        </a>
      </li>
    {/each}
  </ul>
</main>
