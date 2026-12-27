<script lang="ts">
  import { untrack } from "svelte";
  import { apart, app } from "./state.svelte";

  let { folder, above, onclose }: { folder: string; above: string; onclose: () => void } = $props();
  const plain = (s: string) => s.replace(/^(The|A|An) /, "");
  const last = (f: string) => f.split("/").at(-1);
  // The books already here come first, and stay put while boxes are ticked.
  const all = untrack(() => app.shelf!.filter((b) => !apart(b)).toSorted((a, b) => Number(b.folder === folder) - Number(a.folder === folder) || plain(a.title).localeCompare(plain(b.title))));
  const here = new Set(untrack(() => all.filter((b) => b.folder === folder).map((b) => b.id)));
  let picked = $state([...here]);
  // Not bind:group, which forgets the boxes a search hides.
  const toggle = (id: string, on: boolean) => { picked = on ? [...picked, id] : picked.filter((x) => x !== id); };
  let query = $state(""), problem = $state(""), busy = $state(false);
  const fold = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
  const shown = $derived(all.filter((b) => fold(query).split(/\s+/).every((w) => fold(`${b.title} ${b.author} ${b.folder ?? ""}`).includes(w))));
  const moves = $derived(Object.fromEntries([...picked.filter((id) => !here.has(id)).map((id) => [id, folder]), ...[...here].filter((id) => !picked.includes(id)).map((id) => [id, above])]));
  const count = $derived(Object.keys(moves).length);

  async function save() {
    busy = true;
    problem = count ? await app.arrange({ do: "move", books: moves }) : "";
    busy = false;
    if (!problem) onclose();
  }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="choose">
  <p>Tick the books to keep in this folder. A book is in one folder at a time, so ticking it moves it here. Unticking moves it to {above ? last(above) : "your library"}.</p>
  <input type="search" aria-label="Find a book" placeholder="Find a book" bind:value={query} {@attach focus} />
  <div class="list">
    {#each shown as b (b.id)}
      <label>
        <input type="checkbox" checked={picked.includes(b.id)} onchange={(e) => toggle(b.id, e.currentTarget.checked)} />
        <strong>{b.title.split(":")[0]}</strong>
        <span>{b.author}{#if b.folder && b.folder !== folder}. Now in {last(b.folder)}{/if}</span>
      </label>
    {:else}<p>No books match.</p>{/each}
  </div>
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="arrange">
    <button class="button" disabled={busy || !count} onclick={save}>Save{count ? ` ${count} ${count === 1 ? "change" : "changes"}` : ""}</button>
    <button class="quiet" onclick={onclose}>{count ? "Cancel" : "Close"}</button>
  </div>
</div>
