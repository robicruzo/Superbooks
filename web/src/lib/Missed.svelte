<script lang="ts">
  import type { BoxBlock } from "../../../server/types";
  import Exercise from "./Exercise.svelte";
  import { app } from "./state.svelte";

  // Taken once, so an item stays in place while you redo it.
  const missed = new Set(app.missed);
  const groups = app.sections.flatMap((s) => s.blocks
    .filter((b): b is BoxBlock => b.t === "box" && !!b.ex && [...missed].some((k) => k.startsWith(`${b.ex}:`)))
    .map((box) => ({ section: s, box })));
</script>

<article>
  <header><h1>{app.book!.graphs ? "Come back to these" : "Missed items"}</h1></header>
  {#if groups.length}
    <p>Try these again. An item leaves this list once you mark it right{app.book!.graphs ? " or say you’re confident" : ""}.</p>
  {:else}
    <p class="empty">Nothing here. When you {app.book!.graphs ? "mark a question missed, or choose “Come back to this”" : "reveal a suggested answer and mark an item missed"}, it’s listed on this page.</p>
  {/if}
  {#each groups as { section, box } (box.id)}
    <p class="origin"><a href="#/{app.book!.id}/{section.id}/{box.id}">{section.title}</a></p>
    <Exercise {box} only={missed} />
  {/each}
</article>
