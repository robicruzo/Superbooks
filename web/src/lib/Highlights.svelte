<script lang="ts">
  import { onMount, tick } from "svelte";
  import type { Marked } from "../../../server/types";
  import { alike } from "../../../server/texts";
  import { highlights as many, locale, tr, word } from "./lang";
  import Pages from "./Pages.svelte";
  import { onPage } from "./sort";
  import { app, COLORS } from "./state.svelte";

  /** Everything you've highlighted, wherever it is. A click on one goes to its place. */
  let all = $state.raw<Marked[] | null>(null), problem = $state(""), field = $state<HTMLInputElement>();
  const at = app.marked;      // kept while one is looked at, and on the way back

  onMount(async () => {
    try {
      await app.settle();      // the last one made may still be on its way
      const r = await fetch("/api/highlights");
      if (!r.ok) throw new Error();
      all = await r.json();
    } catch { problem = tr`Superbooks isn’t running. Start it from your terminal, then reload.`; return; }
    // What was picked may have gone since.
    if (!all!.some((h) => h.book === at.book)) at.book = "";
    at.tags = at.tags.filter((t) => all!.some((h) => h.tags.includes(t)));
    at.colors = at.colors.filter((c) => all!.some((h) => h.color === c));
    if (!at.y) return;
    await tick();
    scrollTo(0, at.y);
    at.y = 0;
  });

  const fold = (s: string) => alike(s).normalize("NFD").replace(/\p{M}/gu, "").replace(/[’‘]/g, "'").toLowerCase();
  const texts = $derived(new Map((all ?? []).map((h) => [h, fold([h.text, h.note, h.name, h.where].join("\n"))])));
  const sources = $derived([...new Map((all ?? []).map((h) => [h.book, h.name]))]);
  const found = $derived.by(() => {
    const words = fold(at.query).split(/\s+/).filter(Boolean);
    return (all ?? []).filter((h) => (!at.book || h.book === at.book) && words.every((w) => texts.get(h)!.includes(w)));
  });
  const tagged = (h: Marked) => at.tags.every((t) => h.tags.includes(t)), colored = (h: Marked) => !at.colors.length || at.colors.includes(h.color);
  /** Any of the colors, and all of the tags. Each number is how many there are with the other choices as they are. */
  const shown = $derived(found.filter((h) => tagged(h) && colored(h)));
  const colors = $derived(COLORS.map((color) => ({ color, n: found.filter((h) => h.color === color && tagged(h)).length })).filter((c) => c.n || at.colors.includes(c.color)));
  const tags = $derived([...new Set((all ?? []).flatMap((h) => h.tags))].sort((a, b) => a.localeCompare(b))
    .map((tag) => ({ tag, n: shown.filter((h) => h.tags.includes(tag)).length })).filter((t) => t.n || at.tags.includes(t.tag)));
  const flip = (list: string[], x: string) => { at.page = 1; return list.includes(x) ? list.filter((y) => y !== x) : [...list, x]; };

  const titled = (s: string) => s[0]!.toUpperCase() + s.slice(1);
  const month = (h: Marked) => new Date(h.created).toLocaleDateString(locale, { month: "long", year: "numeric" });
  const day = (h: Marked) => new Date(h.created).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });
  // The server sends them by title, in reading order.
  const sheet = $derived(onPage([], at.by === "newest" ? [...shown].sort((a, b) => b.created - a.created) : shown, at.page));
  const groups = $derived.by(() => {
    const newest = at.by === "newest", out: { key: string; items: Marked[] }[] = [];
    for (const h of sheet.books) {
      const key = newest ? month(h) : h.book;
      if (out.at(-1)?.key === key) out.at(-1)!.items.push(h); else out.push({ key, items: [h] });
    }
    return out;
  });
  function keys(e: KeyboardEvent) {
    if (!field || !(e.key === "k" && (e.metaKey || e.ctrlKey) || (e.key === "/" && !(e.target as HTMLElement).closest("input, select")))) return;
    e.preventDefault();
    field.focus(); field.select();
  }
</script>

<svelte:window onkeydown={keys} />

<main class="vocab collected">
  <a class="up" href="#/">{tr`Library`}</a>
  <h1>{tr`Highlights`}</h1>
  {#if problem}<p role="alert">{problem}</p>
  {:else if all && !all.length}<p class="none">{tr`Nothing highlighted yet. Select some text while you read, and it’s gathered here.`}</p>
  {:else if all}
    <div class="tools">
      <input type="search" aria-label={tr`Search your highlights`} placeholder={tr`Search your highlights`} bind:value={at.query} bind:this={field} oninput={() => (at.page = 1)} onkeydown={(e) => { if (e.key === "Escape") { at.query = ""; at.page = 1; } else if (e.key === "Enter" && !e.isComposing && shown.length === 1) { at.y = scrollY; location.hash = shown[0]!.to; } }} />
      {#if sources.length > 1}
        <select aria-label={tr`Show only`} bind:value={at.book} onchange={() => (at.page = 1)}>
          <option value="">{tr`Everything you’ve read`}</option>
          {#each sources as [id, name] (id)}<option value={id}>{name}</option>{/each}
        </select>
      {/if}
    </div>
    {#if colors.length > 1 || at.colors.length || tags.length}
      <div class="picks" role="group" aria-label={tr`Show only`}>
        {#each colors as { color, n } (color)}<button aria-pressed={at.colors.includes(color)} onclick={() => (at.colors = flip(at.colors, color))}><i class={["hue", color]}></i>{titled(word(color))} <span>{n}</span></button>{/each}
        {#each tags as { tag, n } (tag)}<button aria-pressed={at.tags.includes(tag)} onclick={() => (at.tags = flip(at.tags, tag))}>{tag} <span>{n}</span></button>{/each}
        {#if at.colors.length || at.tags.length}<button class="quiet" onclick={() => { at.colors = []; at.tags = []; at.page = 1; }}>{tr`Clear`}</button>{/if}
      </div>
    {/if}
    <div class="tools">
      <select aria-label={tr`Sort by`} bind:value={at.by} onchange={() => (at.page = 1)}><option value="newest">{tr`Newest first`}</option><option value="book">{tr`Title`}</option></select>
      <span class="count" role="status">{shown.length ? many(shown.length) : tr`No highlights match.`}</span>
    </div>
    <Pages pages={sheet.pages} page={sheet.page} onturn={(to) => (at.page = to)}>
    {#each groups as g (g.key)}
      <h2>{#if at.by === "newest"}{g.key}{:else}<a href="#/{g.key}">{g.items[0]!.name}</a>{/if}</h2>
      {#each g.items as h (`${h.book} ${h.id}`)}
        <div class="kept">
          <a href={h.to} onclick={() => (at.y = scrollY)}><mark class="hl {h.color}">{h.text}</mark></a>
          {#if h.note}<p class="written">{h.note}</p>{/if}
          <p class="none">{[at.by === "newest" ? h.name : "", h.page ? tr`Page ${h.page}` : h.where, h.gone && tr`From an earlier version of the deck`, day(h)].filter(Boolean).join(", ")}</p>
        </div>
      {/each}
    {/each}
    </Pages>
  {/if}
</main>
