<script lang="ts">
  import type { ArticleSummary } from "../../../server/types";
  import AddArticle from "./AddArticle.svelte";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";
  import { credits } from "./text";

  let { page }: { page?: string } = $props();
  const archived = $derived(page === "archive");
  let room = $state(10), query = $state("");
  let hits = $state.raw<Set<string> | null>(null);
  let asking = $state<string | null>(null);      // the article about to be deleted
  const list = $derived((app.articles ?? []).filter((a) => a.done === archived && (!hits || hits.has(a.id))));

  $effect(() => {
    const q = query.trim();
    if (!q) { hits = null; return; }
    const timer = setTimeout(async () => {
      const found: ArticleSummary[] = await fetch(`/api/articles?q=${encodeURIComponent(q)}`).then((r) => r.json()).catch(() => []);
      if (query.trim() === q) hits = new Set(found.map((a) => a.id));
    }, 200);
    return () => clearTimeout(timer);
  });
</script>

<main class="vocab">
  {#if page === "add"}
    <a class="up" href="#/articles">Articles</a>
    <h1>Add an article</h1>
    {#if app.articles}<AddArticle />{/if}
  {:else}
    <a class="button top" href="#/articles/add">Add article</a>
    <a class="up" href="#/">Library</a>
    <h1>Articles</h1>
    {#if app.articles}
      <nav class="tabs" aria-label="Lists">
        <a href="#/articles" aria-current={archived ? undefined : "page"}>To read</a>
        <a href="#/articles/archive" aria-current={archived ? "page" : undefined}>Archive</a>
      </nav>
      {#if archived && (list.length || query)}<div class="tools"><input type="search" aria-label="Search the archive" placeholder="Search the archive" bind:value={query} /></div>{/if}
      <ul class="articles">
        {#each list.slice(0, room) as a (a.id)}
          <li>
            <a class="what" href="#/{a.id}">{a.title}</a>
            {#if asking === a.id}
              <span class="none">Delete this article and your notes on it?</span>
              <button class="quiet" onclick={() => { asking = null; tabs.close(a.id); app.dropArticle(a.id); }}>Delete</button>
              <button class="quiet" onclick={() => (asking = null)}>Keep</button>
            {:else}
              <span class="none">{credits(a)}</span>
              <button class="quiet" onclick={() => app.archive(a.id, !a.done)}>{a.done ? "Move back" : "Archive"}</button>
              <button class="quiet" onclick={() => (asking = a.id)}>Delete</button>
            {/if}
          </li>
        {/each}
      </ul>
      {#if !list.length}<p class="none">{query ? "Nothing in the archive matches." : archived ? "Articles you’ve finished are kept here." : "Nothing to read. Add an article with its link."}</p>{/if}
      {#if list.length > room}<button class="quiet" onclick={() => (room += 20)}>Show more ({list.length - room})</button>{/if}
    {/if}
  {/if}
</main>
