<script lang="ts">
  import { tr, word } from "./lang";
  import type { Graph, GraphItem } from "../../../server/types";
  import { app } from "./state.svelte";

  let { item, name }: { item: string; name: string } = $props();

  // Points are kept as percentages of the axes, so a graph doesn't depend on how big it's drawn.
  const [W, H, L, T, PW, PH] = [480, 380, 46, 18, 404, 312];
  const X = (n: number) => L + (n / 100) * PW, Y = (n: number) => T + PH - (n / 100) * PH;
  const COLORS = ["blue", "red", "green", "black"] as const;
  const NAMES = { line: tr`Line`, curve: tr`Curve`, point: tr`Point` };

  const graph = $derived(app.saved.graphs[item]);
  let open = $state(false);
  let chosen = $state<number | null>(null);
  let svg = $state<SVGSVGElement>();
  let label = $state<HTMLInputElement>();
  const picked = $derived(chosen === null ? undefined : graph?.items[chosen]);

  const blank = (): Graph => ({ x: "Quantity", y: "Price", items: [] });
  function change(edit: (g: Graph) => void) {
    const g: Graph = $state.snapshot(graph) ?? blank();
    edit(g);
    app.setGraph(item, g);
  }
  const START: Record<GraphItem["t"], [number, number][]> = {
    line: [[15, 85], [85, 15]], curve: [[12, 80], [35, 32], [88, 14]], point: [[50, 50]],
  };
  function add(t: GraphItem["t"]) {
    const n = graph?.items.length ?? 0;
    const p = START[t].map(([x, y]) => [Math.min(96, x + (n % 5) * 4), Math.min(96, y + (n % 5) * 4)] as [number, number]);
    change((g) => g.items.push({ t, p, label: "", color: t === "point" ? "black" : COLORS[n % 3]! }));
    chosen = n;
    setTimeout(() => label?.focus());
  }
  function market() {
    change((g) => g.items.push({ t: "line", p: [[12, 88], [88, 12]], label: "D", color: "blue" }, { t: "line", p: [[12, 12], [88, 88]], label: "S", color: "red" }));
    chosen = null;
  }
  function remove() {
    const i = chosen!;
    chosen = null;
    change((g) => g.items.splice(i, 1));
  }
  function discard() { chosen = null; open = false; app.setGraph(item, null); }

  /** A curve bends through its middle handle. */
  const path = ({ p }: GraphItem) => {
    const [a, m, b] = p.map(([x, y]) => [X(x), Y(y)]) as [number[], number[], number[]];
    if (!b) return `M${a[0]} ${a[1]}L${m[0]} ${m[1]}`;
    const c = [2 * m[0]! - (a[0]! + b[0]!) / 2, 2 * m[1]! - (a[1]! + b[1]!) / 2];
    return `M${a[0]} ${a[1]}Q${c[0]} ${c[1]} ${b[0]} ${b[1]}`;
  };
  const end = (g: GraphItem) => g.p.toSorted((a, b) => b[0] - a[0])[0]!;

  const clamp = (n: number) => Math.round(Math.min(100, Math.max(0, n)) * 10) / 10;
  let drag: { i: number; k: number | null; x: number; y: number; from: [number, number][] } | null = null;
  function where(e: PointerEvent) {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg!.getScreenCTM()!.inverse());
    return { x: ((p.x - L) / PW) * 100, y: ((T + PH - p.y) / PH) * 100 };
  }
  function grab(e: PointerEvent, i: number, k: number | null) {
    e.preventDefault(); e.stopPropagation();
    chosen = i;
    drag = { i, k, ...where(e), from: $state.snapshot(graph!.items[i]!.p) };
    svg!.setPointerCapture(e.pointerId);
  }
  /** Move one handle, or the whole shape without letting any part leave the axes. */
  function shift(i: number, k: number | null, from: [number, number][], dx: number, dy: number) {
    if (k === null) {
      const [xs, ys] = [from.map((q) => q[0]), from.map((q) => q[1])];
      dx = Math.max(-Math.min(...xs), Math.min(100 - Math.max(...xs), dx));
      dy = Math.max(-Math.min(...ys), Math.min(100 - Math.max(...ys), dy));
    }
    change((g) => { g.items[i]!.p = from.map((q, j) => (k === null || j === k ? [clamp(q[0] + dx), clamp(q[1] + dy)] : q)); });
  }
  function move(e: PointerEvent) {
    if (!drag) return;
    const at = where(e);
    shift(drag.i, drag.k, drag.from, at.x - drag.x, at.y - drag.y);
  }
  function keys(e: KeyboardEvent, i: number, k: number | null) {
    const step = e.shiftKey ? 5 : 1;
    const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[e.key];
    if (by) { e.preventDefault(); e.stopPropagation(); chosen = i; shift(i, k, $state.snapshot(graph!.items[i]!.p), by[0]!, by[1]!); }
    else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); chosen = i; remove(); }
  }
  const title = (g: GraphItem) => `${NAMES[g.t]}${g.label ? ` ${g.label}` : ""}`;
</script>

{#if !graph && !open}
  <button class="quiet" onclick={() => (open = true)}>{tr`Draw a graph`}</button>
{:else}
  <div class="pad" role="group" aria-label={tr`Your graph for ${name}`}>
    <div class="tools">
      <button onclick={() => add("line")}>{tr`Add line`}</button>
      <button onclick={() => add("curve")}>{tr`Add curve`}</button>
      <button onclick={() => add("point")}>{tr`Add point`}</button>
      {#if !graph?.items.length}<button onclick={market}>{tr`Start with supply and demand`}</button>{/if}
      <button class="quiet" onclick={discard}>{graph ? tr`Delete graph` : tr`Cancel`}</button>
    </div>
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <svg bind:this={svg} viewBox="0 0 {W} {H}" role="application" aria-label={tr`Graph. Drag shapes and handles, or move them with the arrow keys.`}
      onpointerdown={() => (chosen = null)} onpointermove={move} onpointerup={() => (drag = null)} onpointercancel={() => (drag = null)}>
      <path class="grid" d={[20, 40, 60, 80, 100].map((n) => `M${X(n)} ${Y(0)}V${Y(100)}M${X(0)} ${Y(n)}H${X(100)}`).join("")} />
      <path class="axes" d="M{X(0)} {T - 6}V{Y(0)}H{X(100) + 8}" />
      <text class="name" x={X(100)} y={Y(0) + 30} text-anchor="end">{graph?.x ?? "Quantity"}</text>
      <text class="name" transform="translate({L - 18} {T}) rotate(-90)" text-anchor="end">{graph?.y ?? "Price"}</text>
      {#each (graph?.items ?? []).map((g) => ({ g, end: end(g) })) as { g, end: [ex, ey] }, i}
        <g class={["shape", g.color, { chosen: chosen === i }]}>
          {#if g.t === "point"}
            <path class="drop" d="M{X(0)} {Y(ey)}H{X(ex)}V{Y(0)}" />
          {:else}
            <path class="stroke" d={path(g)} />
            <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
            <path class="reach" d={path(g)} role="button" tabindex="0" aria-label={tr`Move ${title(g)}`} onpointerdown={(e) => grab(e, i, null)} onkeydown={(e) => keys(e, i, null)} />
          {/if}
          {#each g.p as [x, y], k}
            {#if g.t === "point"}<circle class="dot" cx={X(x)} cy={Y(y)} r="5" />{/if}
            <circle class={["handle", { solid: g.t === "point" }]} cx={X(x)} cy={Y(y)} r="9" role="button" tabindex="0"
              aria-label={tr`${title(g)}, handle ${k + 1} of ${g.p.length}`} onpointerdown={(e) => grab(e, i, k)} onkeydown={(e) => keys(e, i, k)} />
          {/each}
          {#if g.label}<text x={X(ex) + (ex > 90 ? -12 : 12)} y={Y(ey) + (ey > 95 ? 16 : -8)} text-anchor={ex > 90 ? "end" : "start"}>{g.label}</text>{/if}
        </g>
      {/each}
    </svg>
    {#if picked}
      <div class="picked">
        <label>{tr`${NAMES[picked.t]} label`} <input bind:this={label} value={picked.label} maxlength="24" oninput={(e) => { const v = e.currentTarget.value; change((g) => { g.items[chosen!]!.label = v; }); }} /></label>
        {#each COLORS as c}<button class={["ink", c, { on: picked.color === c }]} aria-label={tr`Make it ${word(c)}`} aria-pressed={picked.color === c} title={tr`Make it ${word(c)}`} onclick={() => change((g) => { g.items[chosen!]!.color = c; })}></button>{/each}
        <button class="quiet" onclick={remove}>{tr`Remove`}</button>
      </div>
    {:else}
      <div class="picked">
        <label>{tr`Vertical axis`} <input value={graph?.y ?? "Price"} maxlength="40" oninput={(e) => { const v = e.currentTarget.value; change((g) => { g.y = v; }); }} /></label>
        <label>{tr`Horizontal axis`} <input value={graph?.x ?? "Quantity"} maxlength="40" oninput={(e) => { const v = e.currentTarget.value; change((g) => { g.x = v; }); }} /></label>
      </div>
    {/if}
  </div>
{/if}
