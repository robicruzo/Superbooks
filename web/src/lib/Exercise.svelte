<script lang="ts">
  import type { Block, BoxBlock } from "../../../server/types";
  import Answer from "./Answer.svelte";
  import Blocks from "./Blocks.svelte";
  import { app } from "./state.svelte";

  let { box }: { box: BoxBlock } = $props();
  const label = (b: Block) => (b.t === "p" && /^\d/.test(b.mk ?? "") ? b.mk!.replace(".", "") : "");
  const key = $derived(app.book!.answers[box.ex!] ?? []);
  const items = $derived(box.blocks.map(label).filter(Boolean));

  /** The book's answer to an item: its line in the key, plus any lines that follow it. */
  function given(item: string): Block[] {
    const at = key.findIndex((b) => label(b) === item);
    if (at < 0) return [];
    let end = at + 1;
    while (end < key.length && !label(key[end]!)) end++;
    return key.slice(at, end);
  }
  // Remarks before the first answer, or answers to items printed in an earlier exercise.
  const general = $derived.by(() => {
    if (!items.length) return key;
    const first = key.findIndex(label);
    return first < 0 ? key : key.slice(0, first);
  });
</script>

<section class="box exercise" data-id={box.id}>
  <h3>{box.title}</h3>
  {#each box.blocks as b (b.id)}
    <Blocks blocks={[b]} />
    {#if label(b)}<Answer item="{box.ex}:{label(b)}" name="{box.title}, {label(b)}" suggested={given(label(b))} />{/if}
  {/each}
  {#if !items.length}<Answer item="{box.ex}:" name={box.title} suggested={general} tall />
  {:else if general.length}<details class="remark"><summary>Note on the suggested answers</summary><Blocks blocks={general} fixed /></details>{/if}
</section>
