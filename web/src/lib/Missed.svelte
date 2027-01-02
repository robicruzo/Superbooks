<script lang="ts">
  import { tr } from "./lang";
  import type { Block, BoxBlock } from "../../../server/types";
  import Blocks from "./Blocks.svelte";
  import Exercise from "./Exercise.svelte";
  import { app } from "./state.svelte";
  import { asked } from "../../../server/drills";
  import { every } from "../../../server/texts";

  // Taken once, so an item stays in place while you redo it.
  const missed = new Set(app.missed);
  function question(blocks: Block[], box: BoxBlock): Block[] {
    const within = [blocks, ...every(blocks).flatMap((b) => (b.t === "box" ? [b.blocks] : []))].find((bs) => bs.includes(box))!;
    return asked(within, within.indexOf(box));
  }
  const groups = app.sections.flatMap((s) => every(s.blocks)
    .filter((b): b is BoxBlock => b.t === "box" && !!b.ex && [...missed].some((k) => k.startsWith(`${b.ex}:`)))
    // A proof needs the theorem it's a proof of.
    .map((box) => ({ section: s, box, claim: box.kind === "solution" ? question(s.blocks, box) : box.kind === "proof" ? s.blocks.slice(0, s.blocks.indexOf(box)).filter((b) => b.t === "box" && b.kind === "math").slice(-1) : [] })));
</script>

<article>
  <header><h1>{app.book!.graphs ? tr`Come back to these` : tr`Missed items`}</h1></header>
  {#if groups.length}
    <p>{app.book!.graphs ? tr`Try these again. An item leaves this list once you mark it right or say you’re confident.` : tr`Try these again. An item leaves this list once you mark it right.`}</p>
  {:else}
    <p class="empty">{app.book!.graphs ? tr`Nothing here. When you mark a question missed, or choose “Come back to this”, it’s listed on this page.` : tr`Nothing here. When you reveal a suggested answer and mark an item missed, it’s listed on this page.`}</p>
  {/if}
  {#each groups as { section, box, claim } (box.id)}
    <p class="origin"><a href="#/{app.book!.id}/{section.id}/{box.id}">{section.title}</a></p>
    {#if box.kind === "proof" || box.kind === "solution"}<Blocks blocks={[...claim, box]} />{:else}<Exercise {box} only={missed} />{/if}
  {/each}
</article>
