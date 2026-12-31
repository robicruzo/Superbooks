<script lang="ts">
  import Banners from "./Banners.svelte";
  import { shared, type Side } from "./half";
  import { tr } from "./lang";
  import { split } from "./halves.svelte";
  import Strip from "./Strip.svelte";
  import { tabs } from "./tabs.svelte";

  const from = { left: split.start("left"), right: split.start("right") };
  const LEAST = 25;      // of a hundred, for each half
  let at = $state(Number(localStorage.getItem("split")) || 50), dragging = $state(false), box: HTMLElement;
  const move = (to: number) => { at = Math.min(100 - LEAST, Math.max(LEAST, Math.round(to * 10) / 10)); };
  function kept() { dragging = false; if (at === 50) localStorage.removeItem("split"); else localStorage.setItem("split", String(at)); }
  function drag(e: PointerEvent) {
    if (!dragging) return;
    const r = box.getBoundingClientRect();
    move((e.clientX - r.left) / r.width * 100);
  }
  function keys(e: KeyboardEvent) {
    const by = e.key === "ArrowLeft" ? -5 : e.key === "ArrowRight" ? 5 : 0;
    if (!by || e.metaKey || e.altKey || e.ctrlKey) return;
    e.preventDefault();
    move(at + by); kept();
  }
  /** The strip's links and those of a message go to the half you were in. */
  function click(e: MouseEvent) {
    const a = (e.target as HTMLElement).closest<HTMLAnchorElement>('a[href^="#/"]');
    if (!a || a.closest(".tab") || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    split.show(split.active, a.getAttribute("href")!.slice(2));
  }
  function ready(side: Side) {
    if (side === split.active) split.focus();
    if (side === "left" && split.hears) { shared.left?.hear(split.hears); split.hears = ""; }
  }
</script>

<svelte:window onkeydown={tabs.key} onhashchange={() => split.show("left", location.hash.slice(2))} />
<svelte:document onclickcapture={tabs.click} onauxclickcapture={tabs.click} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class={["two", { dragging }]} style:--at="{at}fr" style:--rest="{100 - at}fr" onclick={click}>
  <Strip />
  <div><Banners /></div>
  <div class="halves" bind:this={box}>
    <iframe class={["left", { on: split.active === "left" }]} title={tr`Left half`} src={from.left} allow="fullscreen; autoplay" onload={() => ready("left")}></iframe>
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <div class="divider" role="separator" tabindex="0" aria-orientation="vertical" aria-label={tr`Width of the halves`} aria-valuenow={Math.round(at)} aria-valuemin={LEAST} aria-valuemax={100 - LEAST}
      onpointerdown={(e) => { if (e.button) return; e.currentTarget.setPointerCapture(e.pointerId); dragging = true; }} onpointermove={drag} onpointerup={kept} onpointercancel={kept}
      ondblclick={() => { move(50); kept(); }} onkeydown={keys}></div>
    <iframe class={["right", { on: split.active === "right" }]} title={tr`Right half`} src={from.right} allow="fullscreen; autoplay" onload={() => ready("right")}></iframe>
  </div>
</div>
