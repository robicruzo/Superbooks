<script lang="ts">
  import { tr } from "./lang";
  import type { ArticleSummary } from "../../../server/types";
  import AddArticle from "./AddArticle.svelte";
  import { paged } from "./paged.svelte";
  import Pages from "./Pages.svelte";
  import { onPage } from "./sort";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";
  import { credits } from "./text";

  let { page }: { page?: string } = $props();
  const archived = $derived(page === "archive");
  let query = $state("");
  let hits = $state.raw<Set<string> | null>(null);
  let asking = $state<string | null>(null);      // the article about to be deleted
  const total = (done: boolean) => (app.articles ?? []).filter((a) => a.done === done).length;
  const list = $derived((app.articles ?? []).filter((a) => a.done === archived && (!hits || hits.has(a.id))));

  const at = paged(() => [page, query.trim()].join("\n"));
  const sheet = $derived(onPage([], list, at.page));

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
    <a class="up" href="#/articles">{tr`Articles`}</a>
    <h1>{tr`Add an article`}</h1>
    {#if app.articles}<AddArticle />{/if}
  {:else}
    <a class="button top" href="#/articles/add">{tr`Add article`}</a>
    <a class="up" href="#/">{tr`Library`}</a>
    <h1>{tr`Articles`}</h1>
    {#if app.articles}
      <nav class="tabs" aria-label={tr`Lists`}>
        <a href="#/articles" aria-current={archived ? undefined : "page"}>{tr`To read`} <span>{total(false)}</span></a>
        <a href="#/articles/archive" aria-current={archived ? "page" : undefined}>{tr`Archive`} <span>{total(true)}</span></a>
      </nav>
      {#if archived && (list.length || query)}<div class="tools"><input type="search" aria-label={tr`Search the archive`} placeholder={tr`Search the archive`} bind:value={query} /></div>{/if}
      <Pages pages={sheet.pages} page={sheet.page} onturn={(to) => (at.page = to)}>
      <ul class="articles">
        {#each sheet.books as a (a.id)}
          <li>
            <a class="what" href="#/{a.id}">{a.title}</a>
            {#if asking === a.id}
              <span class="none">{tr`Delete this article and your notes on it?`}</span>
              <button class="quiet" onclick={() => { asking = null; tabs.close(a.id); app.dropArticle(a.id); }}>{tr`Delete`}</button>
              <button class="quiet" onclick={() => (asking = null)}>{tr`Keep`}</button>
            {:else}
              <span class="none">{credits(a)}</span>
              <button class="quiet" onclick={() => app.archive(a.id, !a.done)}>{a.done ? tr`Move back` : tr`Archive`}</button>
              <button class="quiet" onclick={() => (asking = a.id)}>{tr`Delete`}</button>
            {/if}
          </li>
        {/each}
      </ul>
      {#if !list.length}<p class="none">{query ? tr`Nothing in the archive matches.` : archived ? tr`Articles you’ve finished are kept here.` : tr`Nothing to read. Add an article with its link.`}</p>{/if}
      </Pages>
    {/if}
  {/if}
</main>
