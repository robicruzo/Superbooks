<script lang="ts">
  import { tr, word } from "./lang";
  import { untrack } from "svelte";
  import type { BookSummary } from "../../../server/types";
  import { apart, app } from "./state.svelte";

  // Fills a folder, or puts a tag on several books.
  let { folder, above = "", tag, onclose }: { folder?: string; above?: string; tag?: string; onclose: () => void } = $props();
  const inIt = (b: BookSummary) => (tag !== undefined ? !!b.tags?.includes(tag) : b.folder === folder);
  const plain = (s: string) => s.replace(/^(The|A|An) /, "");
  const last = (f: string) => f.split("/").at(-1);
  // The books already here come first, and stay put while boxes are ticked.
  const all = untrack(() => app.shelf!.filter((b) => !apart(b)).toSorted((a, b) => Number(inIt(b)) - Number(inIt(a)) || plain(a.title).localeCompare(plain(b.title))));
  const here = new Set(untrack(() => all.filter(inIt).map((b) => b.id)));
  let picked = $state([...here]);
  // Not bind:group, which forgets the boxes a search hides.
  const toggle = (id: string, on: boolean) => { picked = on ? [...picked, id] : picked.filter((x) => x !== id); };
  let query = $state(""), problem = $state(""), busy = $state(false);
  const fold = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
  const shown = $derived(all.filter((b) => fold(query).split(/\s+/).every((w) => fold(`${b.title} ${b.author} ${b.folder ?? ""}`).includes(w))));
  const moves = $derived(Object.fromEntries([...picked.filter((id) => !here.has(id)).map((id) => [id, folder ?? ""]), ...[...here].filter((id) => !picked.includes(id)).map((id) => [id, above])]));
  const count = $derived(Object.keys(moves).length);

  async function save() {
    busy = true;
    problem = !count ? "" : tag !== undefined ? await app.retag({ do: "set", tag, books: picked }) : await app.arrange({ do: "move", books: moves });
    busy = false;
    if (!problem) onclose();
  }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="choose">
  <p>{#if tag !== undefined}{tr`Tick the books to tag “${tag}”.`}{:else}{tr`Tick the books to keep in this folder. A book is in one folder at a time, so ticking it moves it here. Unticking moves it to ${above ? last(above) : word("your library")}.`}{/if}</p>
  <input type="search" aria-label={tr`Find a book`} placeholder={tr`Find a book`} bind:value={query} {@attach focus} />
  <div class="list">
    {#each shown as b (b.id)}
      <label>
        <input type="checkbox" checked={picked.includes(b.id)} onchange={(e) => toggle(b.id, e.currentTarget.checked)} />
        <strong>{b.title.split(":")[0]}</strong>
        <span>{b.author}{#if tag !== undefined}{#if b.tags?.length}. {b.tags.join(", ")}{/if}{:else if b.folder && b.folder !== folder}{tr`. Now in ${last(b.folder)}`}{/if}</span>
      </label>
    {:else}<p>{tr`No books match.`}</p>{/each}
  </div>
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="arrange">
    <button class="button" disabled={busy || !count} onclick={save}>{!count ? tr`Save` : count === 1 ? tr`Save 1 change` : tr`Save ${count} changes`}</button>
    <button class="quiet" onclick={onclose}>{count ? tr`Cancel` : tr`Close`}</button>
  </div>
</div>
