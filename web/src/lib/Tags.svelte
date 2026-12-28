<script lang="ts">
  import { books as many, tr } from "./lang";
  import { apart, app, tagName } from "./state.svelte";
  import ChooseBooks from "./ChooseBooks.svelte";

  // "onrename" hears what a tag is called now, or null if it's gone.
  let { onrename, onclose }: { onrename: (was: string, now: string | null) => void; onclose: () => void } = $props();
  const books = $derived(app.shelf!.filter((b) => !apart(b)));
  const tags = $derived([...new Set(books.flatMap((b) => b.tags ?? []))].sort((a, b) => a.localeCompare(b)));
  let fresh = $state(""), choosing = $state(""), at = $state(""), doing = $state<"" | "rename" | "delete">(""), name = $state(""), problem = $state(""), busy = $state(false);
  const count = (t: string) => books.filter((b) => b.tags?.includes(t)).length;
  function start(what: typeof doing, tag: string) { doing = what; at = tag; name = tag; problem = ""; }
  async function change() {
    const now = tagName(name, []);
    if (busy || doing === "rename" && !now) return;
    busy = true;
    problem = await app.retag(doing === "rename" ? { do: "rename", tag: at, name: now } : { do: "delete", tag: at });
    busy = false;
    if (problem) return;
    onrename(at, doing === "rename" ? now : null);
    doing = "";
  }
  const ready = (el: HTMLInputElement) => { el.focus(); el.select(); };
</script>

{#if choosing}
  <ChooseBooks tag={choosing} onclose={() => { if (!tags.includes(choosing)) onrename(choosing, null); choosing = fresh = ""; }} />
{:else}
  <div class="tags">
    <form class="arrange" onsubmit={(e) => { e.preventDefault(); choosing = tagName(fresh, tags); }}>
      <input type="text" aria-label={tr`New tag`} placeholder={tr`New tag`} maxlength="40" bind:value={fresh} />
      <button class="button" disabled={!tagName(fresh, tags)}>{tr`Choose books`}</button>
      <button type="button" class="quiet" onclick={onclose}>{tr`Close`}</button>
    </form>
    {#if tags.length}
      <ul>
        {#each tags as t (t)}
          <li>
            <span>{t}<small>{many(count(t))}</small></span>
            {#if doing && at === t}
              {#if doing === "rename"}
                <form class="arrange" onsubmit={(e) => { e.preventDefault(); void change(); }}>
                  <input type="text" aria-label={tr`Tag name`} maxlength="40" bind:value={name} onkeydown={(e) => { if (e.key === "Escape") doing = ""; }} {@attach ready} />
                  <button class="button" disabled={busy || !name.trim()}>{tr`Rename`}</button>
                  <button type="button" class="quiet" onclick={() => (doing = "")}>{tr`Cancel`}</button>
                </form>
              {:else}
                <div class="arrange"><span>{tr`Delete this tag? The books stay.`}</span>
                  <button class="quiet" disabled={busy} onclick={change}>{tr`Delete`}</button><button class="quiet" onclick={() => (doing = "")}>{tr`Keep`}</button></div>
              {/if}
              {#if problem}<p role="alert">{problem}</p>{/if}
            {:else}
              <button class="quiet" aria-label={tr`Add or remove books: ${t}`} onclick={() => (choosing = t)}>{tr`Add or remove books`}</button>
              <button class="quiet" aria-label={tr`Rename ${t}`} onclick={() => start("rename", t)}>{tr`Rename`}</button>
              <button class="quiet" aria-label={tr`Delete ${t}`} onclick={() => start("delete", t)}>{tr`Delete`}</button>
            {/if}
          </li>
        {/each}
      </ul>
    {:else}<p>{tr`No tags yet. Name one, then tick the books it fits. A book can have several.`}</p>{/if}
  </div>
{/if}
