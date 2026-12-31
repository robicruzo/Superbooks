<script lang="ts">
  import type { PDFDocumentProxy } from "pdfjs-dist";
  import { onMount } from "svelte";
  import type { Block, Flow, Run } from "./flow";
  import { tr } from "./lang";

  /** A PDF's words as text that rewraps. "onplace" says where you've scrolled to, and "onpage" asks for that place as it was printed. */
  let { pdf, text, by, onplace, onpage, onhits }: {
    pdf: PDFDocumentProxy; text: Flow; by: number;
    onplace: (p: number, y: number, moved: boolean) => void; onpage: (p: number, y: number) => void; onhits: (h: { current: number; total: number } | null) => void;
  } = $props();
  let box: HTMLDivElement, moved = false;
  const blockAt = (n: number) => box.querySelector<HTMLElement>(`[data-n="${n}"]`);

  /** Goes to a page, or a height on it. */
  export function go(p: number, y = 0, then: "auto" | "smooth" = "auto") {
    const mark = [...box.querySelectorAll<HTMLElement>(".pg")].find((m) => Number(m.dataset.p) >= p);
    const n = text.blocks.findLastIndex((b) => b.p === p && b.t !== "note" && b.y <= y + 4), el = (n >= 0 && y ? blockAt(n) : null) ?? mark ?? box.querySelector<HTMLElement>("[data-n]:last-child");
    if (el) box.scrollTo({ top: box.scrollTop + el.getBoundingClientRect().top - box.getBoundingClientRect().top - 24, behavior: then });
    if (then === "auto") place();
  }
  export const focus = () => box.focus({ preventScroll: true });

  // What's at the top, and how much of it is past, so that it stays there when the text is set again.
  let held: { el: HTMLElement; part: number } | null = null;
  function hold() {
    if (!box || !held?.el.isConnected) return;
    const r = held.el.getBoundingClientRect();
    box.scrollTop += r.top + held.part * r.height - box.getBoundingClientRect().top - 40;
  }
  let waiting = 0;
  function place() {
    waiting = 0;
    if (!box) return;
    const top = box.getBoundingClientRect().top + 40, all = box.querySelectorAll<HTMLElement>("[data-n]");
    let low = 0, high = all.length - 1;
    while (low < high) { const mid = (low + high) >> 1; if (all[mid]!.getBoundingClientRect().bottom > top) high = mid; else low = mid + 1; }
    const el = all[low], b = el && text.blocks[Number(el.dataset.n)];
    if (!el || !b) return;
    const r = el.getBoundingClientRect();
    held = { el, part: Math.min(1, (top - r.top) / r.height) };
    // A paragraph can run over several pages.
    const inner = [...el.querySelectorAll<HTMLElement>(".pg")].findLast((m) => m.getBoundingClientRect().top <= top), p = Number(inner?.dataset.p ?? b.p);
    onplace(p, p === b.p ? b.y : 0, moved);
  }
  const scrolled = () => { waiting ||= requestAnimationFrame(place); };

  // Finding words
  let found: Range[] = [], now = 0;
  const paint = () => {
    if (!("highlights" in CSS)) return;
    CSS.highlights.delete("pdf-found"); CSS.highlights.delete("pdf-now");
    if (found.length) { CSS.highlights.set("pdf-found", new Highlight(...found)); CSS.highlights.set("pdf-now", new Highlight(found[now]!)); }
  };
  export function look(query: string, again = false, back = false) {
    const q = query.trim().toLowerCase().replace(/\s+/g, " ");
    if (!q) { found = []; onhits(null); paint(); return; }
    if (again && found.length) now = (now + (back ? -1 : 1) + found.length) % found.length;
    else {
      found = [];
      for (const el of box.querySelectorAll<HTMLElement>("[data-n]")) {
        const nodes: Text[] = [], walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        while (walk.nextNode()) nodes.push(walk.currentNode as Text);
        const all = nodes.map((n) => n.data).join(""), low = all.toLowerCase();
        // A letter or two gets longer in lower case, and then places wouldn't agree.
        if (low.length !== all.length) continue;
        const at = (i: number, end: boolean): [Text, number] => { for (const n of nodes) { if (i < n.length || (end && i === n.length)) return [n, i]; i -= n.length; } const n = nodes.at(-1)!; return [n, n.length]; };
        for (let i = low.indexOf(q); i >= 0; i = low.indexOf(q, i + q.length)) { const r = document.createRange(); r.setStart(...at(i, false)); r.setEnd(...at(i + q.length, true)); found.push(r); }
      }
      const top = box.getBoundingClientRect().top;
      now = Math.max(0, found.findIndex((r) => r.getBoundingClientRect().top >= top));
    }
    onhits({ current: found.length ? now + 1 : 0, total: found.length });
    paint();
    const r = found[now]?.getBoundingClientRect(), view = box.getBoundingClientRect();
    if (r && (r.top < view.top + 20 || r.bottom > view.bottom - 40)) box.scrollTop += r.top - view.top - view.height / 3;
  }

  /** Draws its part of the page once it's nearly in view. */
  const drawn = (b: Block) => (canvas: HTMLCanvasElement) => {
    let task: { cancel: () => void; promise: Promise<void> } | undefined, gone = false;
    const near = new IntersectionObserver(async ([e]) => {
      if (!e!.isIntersecting) return;
      near.disconnect();
      const page = await pdf.getPage(b.p), [x, y, w, h] = b.box!, scale = Math.min(3 * Math.max(1, devicePixelRatio), 4000 / Math.max(w, h));
      if (gone) return;
      canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale);
      task = page.render({ canvas, viewport: page.getViewport({ scale, offsetX: -x * scale, offsetY: -y * scale }) });
      await task.promise.catch(() => {});
    }, { root: box, rootMargin: "600px" });
    near.observe(canvas);
    return () => { gone = true; near.disconnect(); task?.cancel(); };
  };

  onMount(() => {
    const move = () => { moved = true; };
    for (const e of ["wheel", "pointerdown", "keydown", "touchmove"]) box.addEventListener(e, move, { passive: true });
    const wide = new ResizeObserver(hold);
    wide.observe(box);
    return () => { wide.disconnect(); cancelAnimationFrame(waiting); found = []; paint(); };
  });
  $effect(() => { void by; hold(); });
</script>

{#snippet said(runs: Run[])}{#each runs as r}{#if r.p}<button class="pg" data-p={r.p} aria-label={tr`Page ${r.p}`} title={tr`See this page`} onclick={() => onpage(r.p!, 0)}></button>{:else if r.sup}<sup>{r.s.trim()}</sup>{" "}{:else if r.b && r.i}<b><i>{r.s}</i></b>{:else if r.b}<b>{r.s}</b>{:else if r.i}<i>{r.s}</i>{:else}{r.s}{/if}{/each}{/snippet}

<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="sheets flowing" bind:this={box} tabindex="0" role="region" aria-label={tr`Text`} onscroll={scrolled}>
  <div class="flow" style:--by={by}>
    {#each text.blocks as b, n}
      {#if b.t === "pic"}<div class={["cut", { drawing: b.drawing }]} data-n={n}>{@render said(b.runs)}<button class="crop" aria-label={tr`Picture from page ${b.p}`} title={tr`See this page`} style:width="{b.box![2] / text.body}em" style:aspect-ratio="{b.box![2]} / {b.box![3]}" onclick={() => onpage(b.p, b.y)}><canvas {@attach drawn(b)}></canvas></button></div>
      {:else if b.t === "h"}<svelte:element this={b.level! < 2 ? "h2" : b.level === 2 ? "h3" : "h4"} class={{ first: b.level === 0 }} data-n={n}>{@render said(b.runs)}</svelte:element>
      {:else}<p class={b.t} data-n={n}>{@render said(b.runs)}</p>{/if}
    {/each}
  </div>
</div>
