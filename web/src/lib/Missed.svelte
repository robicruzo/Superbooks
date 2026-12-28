<script lang="ts">
  import { tr } from "./lang";
  import type { Block, BoxBlock } from "../../../server/types";
  import Blocks from "./Blocks.svelte";
  import Exercise from "./Exercise.svelte";
  import { app } from "./state.svelte";
  import { every } from "../../../server/texts";

  // Taken once, so an item stays in place while you redo it.
  const missed = new Set(app.missed);
  /** What a solution answers: the text above it, up to a heading or the solution before. */
  function question(blocks: Block[], box: BoxBlock): Block[] {
    const within = [blocks, ...every(blocks).flatMap((b) => (b.t === "box" ? [b.blocks] : []))].find((bs) => bs.includes(box))!;
    const out: Block[] = [];
    for (let i = within.indexOf(box) - 1; i >= 0 && out.length < 8; i--) {
      const b = within[i]!;
      if (b.t === "h2" || b.t === "h3" || b.t === "box" && b.kind === "solution") break;
      out.unshift(b);
      if (b.t === "box" || b.t === "p" && !b.mk && b.r[0]?.[1].split(" ").includes("b")) break;      // "1.2 A die is loaded..." begins a question
    }
    return out;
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
