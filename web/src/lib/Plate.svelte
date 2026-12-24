<script lang="ts">
  import type { PlateBlock } from "../../../server/types";
  import Inline from "./Inline.svelte";

  let { b, fixed = false }: { b: PlateBlock; fixed?: boolean } = $props();

  // --pt is one printed point: big enough for the book's text width to fill the column.
  const px = (n: number) => `calc(var(--pt) * ${n})`;

  // The Mac's fonts run a little wider than the book's. Narrow a line that would touch its neighbor.
  const fit = (room: number) => (el: HTMLElement) => {
    const ratio = (room * el.parentElement!.offsetWidth) / b.w / el.offsetWidth;
    if (ratio < 1) el.style.setProperty("--fit", String(Math.max(0.7, ratio)));
  };
  // A tall bracket round a matrix, and a brace lying under a sum.
  const round = (x0: number, y0: number, x1: number, y1: number, kind: string) => {
    const [from, to] = kind === "(" ? [x1, x0] : [x0, x1];
    return `M${from} ${y0}C${to} ${y0 + (y1 - y0) * 0.28} ${to} ${y1 - (y1 - y0) * 0.28} ${from} ${y1}`;
  };
  const under = (x0: number, y0: number, x1: number, y1: number) => {
    const [m, c, h] = [(x0 + x1) / 2, (y0 + y1) / 2, 3];
    return `M${x0} ${y0}Q${x0} ${c} ${x0 + h} ${c}H${m - h}Q${m} ${c} ${m} ${y1}Q${m} ${c} ${m + h} ${c}H${x1 - h}Q${x1} ${c} ${x1} ${y0}`;
  };
  const brace = (x0: number, y0: number, x1: number, y1: number, kind: string) => {
    const [m, h] = [(y0 + y1) / 2, Math.min((x1 - x0) / 2, 4)];
    const [from, tip] = kind === "}" ? [x0, x0 + 2 * h] : [x1, x1 - 2 * h];
    const c = (from + tip) / 2;
    return `M${from} ${y0}Q${c} ${y0} ${c} ${y0 + h}V${m - h}Q${c} ${m} ${tip} ${m}Q${c} ${m} ${c} ${m + h}V${y1 - h}Q${c} ${y1} ${from} ${y1}`;
  };
</script>

<div class={["plate", { shown: b.ex, fits: b.eq || b.fit, eqs: b.eq }]} style:--w={b.w} data-id={b.id}>
  <div class="set" style:width={px(b.w)} style:height={px(b.h)}>
    {#if b.rules || b.shades}
      <svg viewBox="0 0 {b.w} {b.h}" aria-hidden="true">
        {#each b.shades ?? [] as [x0, y0, x1, y1, level]}<rect class="shade l{level}" x={x0} y={y0} width={x1 - x0} height={y1 - y0} />{/each}
        {#each b.rules ?? [] as [x0, y0, x1, y1, kind]}
          {#if kind === "{" || kind === "}"}<path d={brace(x0, y0, x1, y1, kind)} />{:else if kind === "(" || kind === ")"}<path d={round(x0, y0, x1, y1, kind)} />{:else if kind === "_"}<path d={under(x0, y0, x1, y1)} />{:else}<line class={kind} x1={x0} y1={y0} x2={x1} y2={y1} />{/if}
        {/each}
      </svg>
    {/if}
    {#each b.lines as l, i}
      <span class={["at", l.turn]} style:left={px(l.x)} style:top={px(l.y)} style:font-size={px((l.z ?? (b.ex ? 10 : 9)) * 0.94)} {@attach fit(l.w)}><Inline id="{b.id}.l{i}" runs={l.r} {fixed} /></span>{" "}
    {/each}
  </div>
</div>
