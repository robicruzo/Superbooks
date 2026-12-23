<script lang="ts">
  import type { Block, BoxBlock } from "../../../server/types";
  import Answer from "./Answer.svelte";
  import Blocks from "./Blocks.svelte";
  import { app } from "./state.svelte";

  let { box, only }: { box: BoxBlock; only?: Set<string> } = $props();
  const label = (b: Block) => (b.t === "p" && !b.ref && /^\d/.test(b.mk ?? "") ? b.mk!.replace(".", "") : "");
  const key = $derived(app.book!.answers[box.ex!] ?? []);

  /** Questions with every line that belongs to them, and the text in between. */
  const parts = $derived.by(() => {
    const out: { item: string; blocks: Block[] }[] = [];
    for (const b of box.blocks) {
      const item = label(b), last = out.at(-1);
      if (!item && last && (last.item ? b.t === "table" || b.t === "fig" || (b.t === "p" && b.ln) : true)) last.blocks.push(b);
      else out.push({ item, blocks: [b] });
    }
    return out;
  });
  const items = $derived(parts.filter((p) => p.item));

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

  const count = (mark: string) => items.filter((p) => app.saved.marks[`${box.ex}:${p.item}`] === mark).length;
  const [right, missed] = $derived([count("right"), count("missed")]);
  const answered = $derived(items.filter((p) => given(p.item).length).length);
</script>

<section class="box exercise" data-id={box.id}>
  <h3>{box.title}</h3>
  {#if !only && right + missed}<p class="score">{right} right, {missed} missed, of {answered} with answers in the book</p>{/if}
  {#each parts as p (p.blocks[0]!.id)}
    {#if !only || !p.item || only.has(`${box.ex}:${p.item}`)}
      <Blocks blocks={p.blocks} />
      {#if p.item}<Answer item="{box.ex}:{p.item}" name="{box.title}, {p.item}" suggested={given(p.item)} symbols={!!box.sym} />{/if}
    {/if}
  {/each}
  {#if !items.length}<Answer item="{box.ex}:" name={box.title} suggested={general} symbols={!!box.sym} tall />
  {:else if general.length}<details class="remark"><summary>Note on the suggested answers</summary><Blocks blocks={general} fixed /></details>{/if}
</section>
