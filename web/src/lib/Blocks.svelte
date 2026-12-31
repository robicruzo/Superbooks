<script lang="ts">
  import { tr } from "./lang";
  import type { Block, Run } from "../../../server/types";
  import { app } from "./state.svelte";
  import Code from "./Code.svelte";
  import Exercise from "./Exercise.svelte";
  import Inline from "./Inline.svelte";
  import Proof from "./Proof.svelte";
  import Skills from "./Skills.svelte";
  import Plate from "./Plate.svelte";
  import Self from "./Blocks.svelte";

  let { blocks, fixed = false }: { blocks: Block[]; fixed?: boolean } = $props();

  const isExample = (b: Block) => (b.t === "fig" ? b.ex : b.t !== "box" && b.t !== "plate" && "exm" in b && !!b.exm);
  // Neighboring examples share one frame, so versions are easy to compare.
  const groups = $derived.by(() => {
    const out: { ex: boolean; items: Block[] }[] = [];
    for (const b of blocks) {
      const ex = isExample(b);
      if (ex && out.at(-1)?.ex) out.at(-1)!.items.push(b);
      else out.push({ ex, items: [b] });
    }
    return out;
  });
</script>

{#snippet show(b: Block)}
  {#if b.t === "box"}
    {#if b.kind === "exercise"}
      <Exercise box={b} />
    {:else if b.kind === "proof" || b.kind === "solution"}
      <Proof box={b} />
    {:else if b.kind === "skills"}
      <Skills box={b} />
    {:else}
      <section class="box {b.kind}" data-id={b.id}>{#if b.from}<p class="from">{b.from}</p>{/if}{#if b.title}<h3>{b.title}</h3>{/if}<Self blocks={b.blocks} {fixed} /></section>
    {/if}
  {:else if b.t === "fig" && b.shut}
    <details class="shut" data-id={b.id}><summary>{tr`Slide ${b.slide!}`}</summary><img src="/api/fig/{app.book!.id}/{b.src}" alt="" style:width="{b.w * 1.62}px" style:aspect-ratio="{b.w} / {b.h}" loading="lazy" /></details>
  {:else if b.t === "fig"}
    <figure class={{ photo: b.photo, eqs: b.eq }} data-id={b.id}><img src="/api/fig/{app.book!.id}/{b.src}" alt="{b.photo ? "" : "Diagram: "}{b.alt}" style:width="{b.w * 1.62}px" style:aspect-ratio="{b.w} / {b.h}" loading="lazy" /></figure>
  {:else if b.t === "code"}
    <Code {b} {fixed} />
  {:else if b.t === "table" && b.lay}
    <div class="table grid" data-id={b.id}><table>
      {#snippet line(row: Run[][], r: number)}<tr>{#each row as cell, c}<svelte:element this={r < (b.hd ?? 0) ? "th" : "td"} class={{ l: "", c: "mid", r: "end" }[b.lay![c] ?? "l"]}>{#if cell.length}<Inline id="{b.id}.r{r}.c{c}" runs={cell} {fixed} />{/if}</svelte:element>{/each}</tr>{/snippet}
      {#if b.hd}<thead>{#each b.rows.slice(0, b.hd) as row, r}{@render line(row, r)}{/each}</thead>{/if}
      <tbody>{#each b.rows.slice(b.hd ?? 0) as row, r}{@render line(row, r + (b.hd ?? 0))}{/each}</tbody>
    </table></div>
  {:else if b.t === "table"}
    <div class="table" data-id={b.id}><table><tbody>
      {#each b.rows as row, r}<tr>
        {#if b.d}<td class="scope" style:--deep={Math.max(...b.d)}>{#each { length: b.d[r]! } as _, k}<i class={{ from: (b.d[r - 1] ?? 0) <= k, to: (b.d[r + 1] ?? 0) <= k }} style:--k={k}></i>{/each}</td>{/if}{#each row as cell, c}<td colspan={c === row.length - 1 && !b.d ? Math.max(1, ...b.rows.map((x) => x.length - c)) : 1}>{#if cell.length}<Inline id="{b.id}.r{r}.c{c}" runs={cell} {fixed} />{/if}</td>{/each}</tr>{/each}
    </tbody></table></div>
  {:else if b.t === "plate"}
    <Plate {b} {fixed} />
  {:else if b.t === "h3"}
    <h3 data-id={b.id}><Inline id={b.id} runs={b.r} {fixed} /></h3>
  {:else if b.t === "cap"}
    <p class="cap" data-id={b.id}><Inline id={b.id} runs={b.r} {fixed} plain /></p>
  {:else if b.t === "h2"}
    <h2 data-id={b.id}><Inline id={b.id} runs={b.r} {fixed} /></h2>
  {:else if b.t === "attrib"}
    <p class="attrib" data-id={b.id}><Inline id={b.id} runs={b.r} {fixed} /></p>
  {:else}
    <p class={{ item: b.mk, good: b.check, line: b.ln, foot: b.fn, hang: b.hang, verse: b.verse, mid: b.mid, eq: b.eq, gap: b.gap }} style:--in={b.in ?? 0} data-id={b.id}>
      {#if b.check}<span class="check" role="img" aria-label={tr`Better version`}>✓</span>{/if}
      {#if b.mk}<span class={["mk", { b: b.mb, wide: b.mk.length > 2 }]}>{#if b.st}<span class="star" title={tr`Answered in the key`}>*</span>{/if}{b.mk === "-" ? "–" : b.mk}</span>{/if}
      <Inline id={b.id} runs={b.r} {fixed} />
    </p>
  {/if}
{/snippet}

{#each groups as g}
  {#if g.ex}<div class="example">{#each g.items as b (b.id)}{@render show(b)}{/each}</div>
  {:else}{#each g.items as b}{@render show(b)}{/each}{/if}
{/each}
