<script lang="ts">
  import { tr, word } from "./lang";
  import { untrack } from "svelte";
  import { byline } from "../../../server/papers";
  import { apart, app } from "./state.svelte";

  // Fills a folder, puts a tag on several books, or papers and documents in a group.
  interface Item { id: string; title: string; author: string; folder?: string; tags?: string[]; within?: string }
  let { papers = false, folder, above = "", tag, onclose }: { papers?: boolean; folder?: string; above?: string; tag?: string; onclose: () => void } = $props();
  const inIt = (b: Item) => (tag !== undefined ? !!b.tags?.includes(tag) : b.folder === folder);
  const plain = (s: string) => s.replace(/^(The|A|An) /, "");
  const last = (f: string) => f.split("/").at(-1);
  // The books already here come first, and stay put while boxes are ticked.
  const all = untrack(() => (papers ? app.papers!.map((p): Item => ({ id: p.id, title: p.title, author: [byline(p.authors), p.year].filter(Boolean).join(", "), tags: p.groups, within: p.within })) : app.shelf!.filter((b) => !apart(b)) as Item[]).toSorted((a, b) => Number(inIt(b)) - Number(inIt(a)) || plain(a.title).localeCompare(plain(b.title))));
  const here = new Set(untrack(() => all.filter(inIt).map((b) => b.id)));
  let picked = $state([...here]);
  // Not bind:group, which forgets the boxes a search hides.
  const toggle = (id: string, on: boolean) => { picked = on ? [...picked, id] : picked.filter((x) => x !== id); };
  let query = $state(""), problem = $state(""), busy = $state(false);
  const fold = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
  const has = (text: string) => { const t = fold(text); return fold(query).split(/\s+/).every((w) => t.includes(w)); };
  const shown = $derived(all.filter((b) => has(`${b.title} ${b.author} ${b.folder ?? ""} ${b.within ?? ""}`)));
  const moves = $derived(Object.fromEntries([...picked.filter((id) => !here.has(id)).map((id) => [id, folder ?? ""]), ...[...here].filter((id) => !picked.includes(id)).map((id) => [id, above])]));
  const count = $derived(Object.keys(moves).length);

  async function save() {
    busy = true;
    problem = !count ? "" : tag !== undefined ? await app.retag({ do: "set", tag, books: picked }, papers) : await app.arrange({ do: "move", books: moves });
    busy = false;
    if (!problem) onclose();
  }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="choose">
  <p>{#if papers}{tr`Tick what goes in “${tag}”.`}{:else if tag !== undefined}{tr`Tick the books to tag “${tag}”.`}{:else}{tr`Tick the books to keep in this folder. A book is in one folder at a time, so ticking it moves it here. Unticking moves it to ${above ? last(above) : word("your library")}.`}{/if}</p>
  <input type="search" aria-label={papers ? tr`Find a title` : tr`Find a book`} placeholder={papers ? tr`Find a title` : tr`Find a book`} bind:value={query} {@attach focus} />
  <div class="list">
    {#each shown as b (b.id)}
      <label>
        <input type="checkbox" checked={picked.includes(b.id)} onchange={(e) => toggle(b.id, e.currentTarget.checked)} />
        <strong>{papers ? b.title : b.title.split(":")[0]}</strong>
        <span>{b.author}{#if b.within && !has(`${b.title} ${b.author}`)}{b.author && ". "}{b.within}{/if}{#if tag !== undefined}{#if b.tags?.length}{(b.author || b.within && !has(b.title)) && ". "}{b.tags.join(", ")}{/if}{:else if b.folder && b.folder !== folder}{tr`. Now in ${last(b.folder)}`}{/if}</span>
      </label>
    {:else}<p>{papers ? tr`Nothing matches.` : tr`No books match.`}</p>{/each}
  </div>
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="arrange">
    <button class="button" disabled={busy || !count} onclick={save}>{!count ? tr`Save` : count === 1 ? tr`Save 1 change` : tr`Save ${count} changes`}</button>
    <button class="quiet" onclick={onclose}>{count ? tr`Cancel` : tr`Close`}</button>
  </div>
</div>
