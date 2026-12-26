<script lang="ts">
  import type { BookSummary } from "../../../server/types";
  import { app, folderPath } from "./state.svelte";

  let { folder }: { folder?: string } = $props();
  const plain = (b: BookSummary) => b.title.replace(/^(The|A|An) /, "");
  const inside = (f: string) => (app.shelf ?? []).filter((b) => b.folder === f || b.folder?.startsWith(`${f}/`)).sort((a, b) => plain(a).localeCompare(plain(b)));
  const books = $derived(folder ? inside(folder).filter((b) => b.folder === folder) : (app.shelf ?? []).filter((b) => !b.folder));
  // The folders directly in this one, or in the library.
  const folders = $derived.by(() => {
    const under = folder ? `${folder}/` : "";
    const names = (app.shelf ?? []).filter((b) => b.folder?.startsWith(under)).map((b) => b.folder!.slice(under.length).split("/")[0]!);
    return [...new Set(names)].sort().map((name) => ({ name, path: under + name, held: inside(under + name) }));
  });
  const trail = $derived(folder?.split("/") ?? []);
</script>

<main class="library">
  <div class="places"><a href="#/articles">Articles</a><a href="#/vocab">Vocab</a></div>
  {#if folder}<a class="back" href="#/">Library</a>{#each trail.slice(0, -1) as name, i}<a class="back" href={folderPath(trail.slice(0, i + 1).join("/"))}>{name}</a>{/each}{/if}
  <h1>{trail.at(-1) ?? "Your library"}</h1>
  {#if app.shelf?.length === 0}
    <p>No books yet. Import one from your terminal:</p>
    <pre>superbooks import path/to/book.pdf</pre>
  {:else if app.shelf && folder && !books.length && !folders.length}
    <p>There’s no folder with this name.</p>
  {/if}
  <ul>
    {#each folders as { name, path, held } (path)}
      <li>
        <a href={folderPath(path)}>
          <span class="cover stack">{#each held.slice(0, 3) as b (b.id)}<img src="/api/fig/{b.id}/cover.png" alt="" />{/each}</span>
          <strong>{name}</strong>
          <span>Folder, {held.length} {held.length === 1 ? "book" : "books"}</span>
        </a>
      </li>
    {/each}
    {#each books as b (b.id)}
      <li>
        <a href="#/{b.id}" title={[b.title, b.edition].filter(Boolean).join("\n")}>
          <span class="cover"><img src="/api/fig/{b.id}/cover.png" alt="" /></span>
          <strong>{b.title.split(":")[0]}</strong>
          {#if b.author !== trail.at(-1)}<span>{b.author}</span>{/if}
          <span>
            {#if b.reference}Reference{:else if b.done === b.sections}Finished{:else if b.last}{b.done} of {b.sections} sections complete{:else}{b.sections} section{b.sections === 1 ? "" : "s"}{/if}
          </span>
        </a>
      </li>
    {/each}
  </ul>
</main>
