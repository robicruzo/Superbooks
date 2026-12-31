<script module lang="ts">
  import type { Target } from "../../../server/types";
  export interface Answer { query: string; names: Target[]; first: string }
</script>

<script lang="ts">
  import { books as volumes, tr } from "./lang";
  import type { Found, Passage } from "../../../server/types";
  import { untrack } from "svelte";

  /** Where the words are in the text of every book, and in your notes. "answer" has the papers and notes called that, and the address of the first passage.
      "others" says whether something else was found already. */
  let { query, others, answer = $bindable(null) }: { query: string; others: boolean; answer?: Answer | null } = $props();
  let found = $state.raw<Found | null>(null), failed = $state(false);
  let whole = $state<Record<string, Passage[]>>({});      // every passage, for the books opened up
  let most = $state<number>(history.state?.most ?? 12);
  let opened: string[] = history.state?.opened ?? [];      // and which books were opened up
  let back: number = history.state?.y ?? 0;      // how far down the page you were, on the way back

  const get = async (more: Record<string, string>, signal?: AbortSignal): Promise<Found> => {
    const r = await fetch(`/api/find?${new URLSearchParams({ q: query, ...more })}`, { signal });
    if (!r.ok) throw new Error();
    return r.json();
  };
  let last = untrack(() => query);
  $effect(() => {
    const q = query, stop = new AbortController();
    if (q !== last) { last = q; most = 12; back = 0; opened = []; }
    const wait = setTimeout(async () => {
      try {
        const now = await get({ most: String(most) }, stop.signal);
        const again = await Promise.all(opened.map(async (id) => [id, (await get({ in: id }, stop.signal)).books[0]?.passages ?? []] as const));
        found = now; whole = Object.fromEntries(again); failed = false;
        answer = { query: q, names: now.names, first: (now.notes[0] ?? now.books[0]?.passages[0])?.to ?? "" };
        if (back) { const y = back; back = 0; requestAnimationFrame(() => scrollTo(0, y)); }
      } catch { if (!stop.signal.aborted) { found = null; failed = true; answer = { query: q, names: [], first: "" }; } }
    }, untrack(() => found) ? 180 : 60);
    return () => { clearTimeout(wait); stop.abort(); };
  });
  async function open(id: string) {
    const q = query;
    try { const now = await get({ in: id }); if (q === query) { whole[id] = now.books[0]?.passages ?? []; opened.push(id); } } catch { failed = true; }
  }
  const leave = () => history.replaceState({ ...history.state, most, opened: [...opened], y: scrollY }, "");
</script>

{#snippet passage(p: Passage)}
  <a class="passage" href={p.to} onclick={leave}><small>{p.where}</small><span>{#each p.text as [text, on]}{#if on}<b>{text}</b>{:else}{text}{/if}{/each}</span></a>
{/snippet}

<div class="passages">
  {#if failed}<p role="alert">{tr`The text couldn’t be searched. Check that Superbooks is running, then try again.`}</p>
  {:else if found}
    {#if found.total}<h2>{tr`In the text`}</h2>{/if}
    <p class="tally" role="status">{found.total ? found.total === 1 ? tr`1 passage in ${volumes(found.all)}` : tr`${found.total.toLocaleString("en-US")} passages in ${volumes(found.all)}` : others || found.names.length || found.notes.length ? "" : tr`Nothing matches “${query.trim()}”.`}</p>
    {#if found.notes.length}
      <section><h3>{tr`Your notes`}</h3>{#each found.notes as p}{@render passage(p)}{/each}</section>
    {/if}
    {#each found.books as b (b.id)}
      <section>
        <h3>{b.title}<small>{b.article ? tr`Article` : b.author}</small></h3>
        {#each whole[b.id] ?? b.passages as p (p.to)}{@render passage(p)}{/each}
        {#if !whole[b.id] && b.count > b.passages.length}<button class="quiet" onclick={() => open(b.id)}>{b.count > 500 ? tr`Show the first 500` : tr`Show all ${b.count}`}</button>
        {:else if whole[b.id] && b.count > 500}<p class="tally">{tr`These are the first 500 of ${b.count.toLocaleString("en-US")}. Add another word to narrow it down.`}</p>{/if}
      </section>
    {/each}
    {#if found.all > found.books.length}<button class="quiet" onclick={() => (most += 30)}>{tr`Show more books`}</button>{/if}
  {/if}
</div>
