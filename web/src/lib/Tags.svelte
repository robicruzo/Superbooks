<script lang="ts">
  import { books as many, documents, papers as manyPapers, tr } from "./lang";
  import { untrack } from "svelte";
  import { apart, app, tagName } from "./state.svelte";
  import ChooseBooks from "./ChooseBooks.svelte";

  // The tags on your books, or the groups your papers and documents are in. "onrename" hears what one is called now, or null if it's gone.
  let { papers = false, onrename, onclose }: { papers?: boolean; onrename: (was: string, now: string | null) => void; onclose: () => void } = $props();
  const books = $derived(papers ? app.papers!.map((p) => p.groups ?? []) : app.shelf!.filter((b) => !apart(b)).map((b) => b.tags ?? []));
  const tags = $derived([...new Set(books.flat())].sort((a, b) => a.localeCompare(b)));
  let fresh = $state(""), choosing = $state(""), at = $state(""), doing = $state<"" | "rename" | "delete">(""), name = $state(""), problem = $state(""), busy = $state(false);
  const count = (t: string) => books.filter((b) => b.includes(t)).length;
  function size(t: string) {
    if (!papers) return many(count(t));
    const all = app.papers!.filter((p) => p.groups?.includes(t)), docs = all.filter((p) => p.doc).length;
    return [all.length > docs && manyPapers(all.length - docs), docs && documents(docs)].filter(Boolean).join(", ");
  }
  const say = untrack(() => papers)
    ? { fresh: tr`New group`, choose: tr`Choose what goes in`, name: tr`Group name`, gone: tr`Delete this group? What’s in it stays.`, edit: tr`Add or remove`, none: tr`No groups yet. Name one, then tick what goes in it. Papers and documents can share a group.` }
    : { fresh: tr`New tag`, choose: tr`Choose books`, name: tr`Tag name`, gone: tr`Delete this tag? The books stay.`, edit: tr`Add or remove books`, none: tr`No tags yet. Name one, then tick the books it fits. A book can have several.` };
  function start(what: typeof doing, tag: string) { doing = what; at = tag; name = tag; problem = ""; }
  async function change() {
    const now = tagName(name, []);
    if (busy || doing === "rename" && !now) return;
    busy = true;
    problem = await app.retag(doing === "rename" ? { do: "rename", tag: at, name: now } : { do: "delete", tag: at }, papers);
    busy = false;
    if (problem) return;
    onrename(at, doing === "rename" ? now : null);
    doing = "";
  }
  const ready = (el: HTMLInputElement) => { el.focus(); el.select(); };
</script>

{#if choosing}
  <ChooseBooks {papers} tag={choosing} onclose={() => { if (!tags.includes(choosing)) onrename(choosing, null); choosing = fresh = ""; }} />
{:else}
  <div class="tags">
    <form class="arrange" onsubmit={(e) => { e.preventDefault(); choosing = tagName(fresh, tags); }}>
      <input type="text" aria-label={say.fresh} placeholder={say.fresh} maxlength="40" bind:value={fresh} />
      <button class="button" disabled={!tagName(fresh, tags)}>{say.choose}</button>
      <button type="button" class="quiet" onclick={onclose}>{tr`Close`}</button>
    </form>
    {#if tags.length}
      <ul>
        {#each tags as t (t)}
          <li>
            <span>{t}<small>{size(t)}</small></span>
            {#if doing && at === t}
              {#if doing === "rename"}
                <form class="arrange" onsubmit={(e) => { e.preventDefault(); void change(); }}>
                  <input type="text" aria-label={say.name} maxlength="40" bind:value={name} onkeydown={(e) => { if (e.key === "Escape") doing = ""; }} {@attach ready} />
                  <button class="button" disabled={busy || !name.trim()}>{tr`Rename`}</button>
                  <button type="button" class="quiet" onclick={() => (doing = "")}>{tr`Cancel`}</button>
                </form>
              {:else}
                <div class="arrange"><span>{say.gone}</span>
                  <button class="quiet" disabled={busy} onclick={change}>{tr`Delete`}</button><button class="quiet" onclick={() => (doing = "")}>{tr`Keep`}</button></div>
              {/if}
              {#if problem}<p role="alert">{problem}</p>{/if}
            {:else}
              <button class="quiet" aria-label="{say.edit}: {t}" onclick={() => (choosing = t)}>{say.edit}</button>
              <button class="quiet" aria-label={tr`Rename ${t}`} onclick={() => start("rename", t)}>{tr`Rename`}</button>
              <button class="quiet rid" aria-label={tr`Delete ${t}`} onclick={() => start("delete", t)}>{tr`Delete`}</button>
            {/if}
          </li>
        {/each}
      </ul>
    {:else}<p>{say.none}</p>{/if}
  </div>
{/if}
