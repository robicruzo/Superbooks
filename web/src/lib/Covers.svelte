<script lang="ts">
  import { untrack } from "svelte";
  import { COLORS, DESIGNS, SHADES } from "../../../server/covers";
  import { tr } from "./lang";

  /** The covers a book can have: its own, or one that's drawn from its title and author. */
  let { id, own, title, author, look = $bindable() }: { id: string; own: boolean; title: string; author: string; look: string } = $props();
  const NAMES: Record<string, string> = { label: tr`Cover with a label`, band: tr`Cover with a band`, block: tr`Cover with a block of color`, lamp: tr`Cover with a light`, hills: tr`Cover with hills`, arch: tr`Cover with a doorway` };
  const SAID: Record<string, string> = { red: tr`Red`, brown: tr`Brown`, ochre: tr`Ochre`, moss: tr`Moss`, green: tr`Green`, teal: tr`Teal`, blue: tr`Blue`, indigo: tr`Indigo`, plum: tr`Plum`, wine: tr`Wine`, umber: tr`Umber`, night: tr`Night` };
  let color = $state<string>(untrack(() => look.split("-")[1] ?? COLORS[[...title].reduce((n, c) => n + c.codePointAt(0)!, 0) % COLORS.length]!));
  function paint(c: string) { color = c; if (look !== "own") look = `${look.split("-")[0]}-${c}`; }
</script>

<div class="designs" role="group" aria-label={tr`Cover`}>
  {#if own}<button type="button" aria-pressed={look === "own"} aria-label={tr`The book’s own cover`} title={tr`The book’s own cover`} onclick={() => (look = "own")}><img src="/api/fig/{id}/cover.png" alt="" /></button>{/if}
  {#each DESIGNS as d (d)}
    <button type="button" aria-pressed={look === `${d}-${color}`} aria-label={NAMES[d]} onclick={() => (look = `${d}-${color}`)}><img src="/api/imports/{id}/cover/{d}-{color}?{new URLSearchParams({ title, author })}" alt="" /></button>
  {/each}
</div>
<div class="paints" role="group" aria-label={tr`Color of the cover`}>
  {#each COLORS as c (c)}<button type="button" aria-pressed={c === color} aria-label={SAID[c]} title={SAID[c]} style:background={SHADES[c]} onclick={() => paint(c)}></button>{/each}
</div>
