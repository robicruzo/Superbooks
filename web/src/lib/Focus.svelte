<script lang="ts">
  import { onMount, tick, untrack } from "svelte";
  import type { Section } from "../../../server/types";
  import { sentences } from "./sentences";
  import { app } from "./state.svelte";
  import { masked, nodes } from "./text";

  let { article, section, block, arriving, last, onend }: { article: HTMLElement; section: Section; block?: string; arriving: boolean; last: boolean; onend: () => void } = $props();

  /** One press of the key: a sentence, something seen whole, a paragraph looked back on, or the section's end. */
  interface Step { kind: "sentence" | "whole" | "back" | "end"; id: string; s: number; e: number; els: HTMLElement[]; left: number }

  const chapter = untrack(() => app.chapterOf(section.id)!);
  const key = untrack(() => `place:${app.book!.id}:${section.id}`);
  let now = $state.raw<Step>();
  let moves = $state(0);
  let writing = $state(false);
  let line = $state("");
  /** Whether a paragraph is looked back on before going on to the next. */
  let stops = $state(localStorage.getItem("stops") !== "off");

  /** Read from the page each time, since answers and proofs can open meanwhile. */
  function steps(): Step[] {
    const out: Step[] = [];
    const seen = new Set<HTMLElement>();
    for (const el of article.querySelectorAll<HTMLElement>("figure, .table, .plate, .text[data-b]")) {
      if (el.closest(".foot, .cards, .pop, .suggested") || el.parentElement!.closest(".table, .plate")) continue;
      const p = el.matches(".text") ? el.parentElement! : el;
      if (seen.has(p)) continue;
      seen.add(p);
      const id = p.dataset.id ?? "", text = el.matches(".text") ? masked(el) : "";
      if (el.matches(".text") && !text.trim()) continue;
      const cap = el.matches("figure") && el.nextElementSibling?.matches(".cap") ? [el.nextElementSibling as HTMLElement] : [];
      cap.forEach((c) => seen.add(c));
      if (!el.matches(".text") || p.matches("h2, h3, .cap, .verse, .eq, .attrib")) { out.push({ kind: "whole", id, s: 0, e: text.length, els: [p, ...cap], left: 0 }); continue; }
      const all = sentences(text);
      all.forEach(([s, e], i) => out.push({ kind: "sentence", id, s, e, els: [el], left: all.length - i - 1 }));
      if (stops && (all.length > 2 || all.length === 2 && text.length > 320)) out.push({ kind: "back", id, s: text.length, e: text.length, els: [p], left: 0 });
    }
    const turn = article.querySelector<HTMLElement>(".turn");
    if (turn) out.push({ kind: "end", id: "", s: 0, e: 0, els: [turn], left: 0 });
    return out;
  }

  function range(step: Step): Range {
    const r = document.createRange();
    if (step.kind !== "sentence") { r.setStartBefore(step.els[0]!); r.setEndAfter(step.els.at(-1)!); return r; }
    let at = 0, begun = false;
    for (const n of nodes(step.els[0]!)) {
      if (!begun && step.s < at + n.length) { r.setStart(n, step.s - at); begun = true; }
      if (begun && step.e <= at + n.length) { r.setEnd(n, step.e - at); break; }
      at += n.length;
    }
    return r;
  }

  function dark() {
    CSS.highlights?.delete("now");
    for (const el of article.querySelectorAll(".now")) el.classList.remove("now");
  }
  function light(step: Step) {
    dark();
    const r = range(step);
    if (step.kind === "sentence" && CSS.highlights) {
      CSS.highlights.set("now", new Highlight(r));
      for (const pic of step.els[0]!.querySelectorAll(".pic")) if (r.intersectsNode(pic)) pic.classList.add("now");
    } else for (const el of step.els) el.classList.add("now");
    return r;
  }

  function show(step: Step | undefined, glide = true) {
    if (!step) return;
    now = step;
    const box = light(step).getBoundingClientRect(), room = innerHeight;
    if (step.kind !== "end") localStorage.setItem(key, JSON.stringify([step.id, step.s]));
    // A paragraph looked back on stays where it is, if all of it is in view.
    if (step.kind === "back" && box.top > 40 && box.bottom < room - 110) return;
    const top = box.height > room * 0.7 || step.kind === "back" ? box.top - 60 : box.top + box.height / 2 - room * 0.45;
    const still = !glide || matchMedia("(prefers-reduced-motion: reduce)").matches;
    scrollTo({ top: scrollY + top, behavior: still ? "instant" : "smooth" });
  }

  const same = (a: Step, b: Step) => a.id === b.id && a.s === b.s && a.kind === b.kind;
  function move(by: 1 | -1) {
    const all = steps(), i = now ? all.findIndex((x) => same(x, now!)) : -1;
    moves++;
    if (by > 0 && now?.kind === "end") { localStorage.removeItem(key); if (last) app.focusing = false; onend(); return; }
    show(i < 0 ? all[0] : all[i + by]);
  }
  /** To the start of this paragraph, or from there to the start of the one before. */
  function again() {
    const all = steps(), i = now ? all.findIndex((x) => same(x, now!)) : -1;
    moves++;
    let to = all.findIndex((x) => x.id === now?.id);
    if (to === i && i > 0) to = all.findIndex((x) => x.id === all[i - 1]!.id);
    show(all[Math.max(to, 0)]);
  }

  function turnStops() {
    if (stops && now?.kind === "back") move(1);
    stops = !stops;
    if (stops) localStorage.removeItem("stops"); else localStorage.setItem("stops", "off");
    moves = 0;    // so that the bar shows what the key does now
    (document.activeElement as HTMLElement | null)?.blur();
  }

  async function turnBig() {
    app.big = !app.big;
    if (app.big) localStorage.removeItem("big"); else localStorage.setItem("big", "off");
    moves = 0;
    (document.activeElement as HTMLElement | null)?.blur();
    await tick();
    show(now, false);
  }

  function keep() {
    if (line.trim()) app.setNote(chapter.id, [(app.saved.notes[chapter.id] ?? "").trimEnd(), line.trim()].filter(Boolean).join("\n"));
    line = ""; writing = false;
    move(1);
  }

  function keys(e: KeyboardEvent) {
    const on = e.target as HTMLElement;
    if (e.metaKey || e.ctrlKey || e.altKey || on.closest("textarea, input, select, dialog")) return;
    if (e.key === "Escape") {
      if (!app.editing && !document.querySelector(".pop, dialog[open]")) app.focusing = false;
      return;
    }
    if (e.key === " " && on.closest("button, a, [data-term]")) return;
    const act = e.key === "ArrowRight" || e.key === " " && !e.shiftKey ? () => move(1) : e.key === "ArrowLeft" || e.key === " " ? () => move(-1) : e.key === "ArrowUp" ? again
      : e.key === "n" && (now?.kind === "back" || !stops && now?.kind === "sentence" && !now.left) ? () => { writing = true; }
      : e.key === "p" ? turnStops : e.key === "b" ? turnBig : undefined;
    if (act) { e.preventDefault(); if (now) act(); }      // not before the place has been found
  }

  /** Clicking a sentence goes to it. */
  function click(e: MouseEvent) {
    const on = e.target as HTMLElement;
    if (!article.contains(on) || on.closest("a, button, textarea, input, [data-term], [data-h], .pop") || !getSelection()?.isCollapsed) return;
    const all = steps(), at = document.caretRangeFromPoint?.(e.clientX, e.clientY);
    const to = all.find((x) => x.kind === "sentence" ? at && range(x).isPointInRange(at.startContainer, at.startOffset) : x.kind === "whole" && x.els.some((el) => el.contains(on)));
    if (to) show(to);
  }

  onMount(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    // After the page has settled, so that its own scrolling doesn't win.
    const frame = requestAnimationFrame(() => {
      const all = steps();
      let kept: [string, number] | null = null;
      try { kept = JSON.parse(localStorage.getItem(key) ?? "null"); } catch { /* start afresh */ }
      const place = kept && all.findLast((x) => x.kind !== "end" && x.id === kept[0] && x.s <= kept[1]);
      const view = all.find((x) => range(x).getBoundingClientRect().bottom > 90);
      show(place ?? (block ? all.find((x) => x.id === block || x.els.some((el) => el.dataset.id === block)) : undefined) ?? (!arriving && scrollY > 200 ? view : undefined) ?? all[0], false);
    });
    return () => { cancelAnimationFrame(frame); dark(); };
  });

  // A new highlight redraws the paragraph, so the light has to be put back.
  $effect(() => {
    for (const h of app.saved.highlights) void h.color;
    void app.editing;
    void tick().then(() => {
      if (!now) return;
      const step = steps().find((x) => same(x, now!));
      if (step) light(step);
    });
  });
  const attend = (el: HTMLElement) => el.focus({ preventScroll: true });
</script>

<svelte:window onkeydown={keys} onclick={click} />

{#snippet choice()}<button onclick={turnStops}><kbd>P</kbd> {stops ? "don’t stop after paragraphs" : "stop after paragraphs"}</button>{/snippet}

<div class="pace">
  {#if writing}
    <form onsubmit={(e) => { e.preventDefault(); keep(); }}>
      <input bind:value={line} {@attach attend} aria-label="Its point, in your words" placeholder="Its point, in your words" onkeydown={(e) => { if (e.key === "Escape") { e.stopPropagation(); writing = false; } }} />
      <span><kbd>Return</kbd> saves it to this {app.book!.article ? "article" : "chapter"}’s notes</span>
    </form>
  {:else if now?.kind === "back"}
    <p><strong>What was the point?</strong></p>
    <p><kbd>Space</kbd> go on <kbd>↑</kbd> read it again <kbd>N</kbd> write it down {@render choice()}</p>
  {:else if now?.kind === "end"}
    <p><strong>That’s the end of this {app.book!.article ? "article" : "section"}.</strong></p>
    <p><kbd>Space</kbd> {app.book!.article ? "move it to the archive" : last ? "finish" : "go on to the next one"} <kbd>Esc</kbd> stop here</p>
  {:else if now}
    <p>{now.kind === "whole" ? "\u00a0" : now.left ? `${now.left} more ${now.left === 1 ? "sentence" : "sentences"} in this paragraph` : "Last sentence of this paragraph"}</p>
    {#if moves < 4}<p><kbd>Space</kbd> next <kbd>←</kbd> back <kbd>↑</kbd> start of the paragraph {@render choice()} <button onclick={turnBig}><kbd>B</kbd> {app.big ? "smaller text" : "bigger text"}</button> <kbd>Esc</kbd> leave</p>{/if}
  {/if}
</div>
