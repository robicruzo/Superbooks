<script lang="ts">
  import type { Run } from "../../../server/types";
  import { app } from "./state.svelte";
  import { HEADING_REF, INDEX_REF, PAGE_REF, pieces, PLACE_REF, SECTION_REF } from "./text";

  let { id, runs, fixed = false, plain = false }: { id: string; runs: Run[]; fixed?: boolean; plain?: boolean } = $props();
  const links = $derived.by(() => {
    if (fixed || plain || app.book!.linked || id.startsWith("appendix-2") || id.startsWith("references.")) return null;
    if (app.book!.reference) return !id.startsWith("index-") ? HEADING_REF : id.split(".")[1] === "1" ? null : INDEX_REF;
    if (app.book!.links) return app.section(id.split(".").slice(0, 2).join("."))?.cards ? PAGE_REF : PLACE_REF;
    return app.book!.sectionRefs ? SECTION_REF : PAGE_REF;
  });
  const parts = $derived(pieces(id, runs, fixed ? [] : app.saved.highlights, links, !fixed && app.slide?.id === id ? app.slide : null));

  /** Where a cross-reference leads, or null when the book has no such place. */
  function target(ref: string): string | null {
    const book = app.book!;
    const to = (book.reference && !id.startsWith("index-")) || (book.links && !/^\d/.test(ref)) ? app.places.get(ref) : book.sectionRefs ? app.numbered(ref) : app.page(parseInt(ref));
    return to ? `#/${book.id}/${to}` : null;
  }

  /** A letter no font has, or a fraction, drawn at the size of the text: "pic:name:WxH:drop", in printer's points for 10-point type.
   *  A long formula shrinks to the page on a phone. */
  function picture(mark: string) {
    const [, name, size, drop] = mark.split(":");
    const [w, h] = size!.split("x").map(Number);
    return `background-image: url(/api/fig/${app.book!.id}/${name}.png); ${w! > 150 ? `width: min(${w! / 10}em, 100%); aspect-ratio: ${w} / ${h}` : `width: ${w! / 10}em; height: ${h! / 10}em`}; vertical-align: ${-Number(drop ?? 0) / 10}em`;
  }
  const look = (marks: string) => marks.replace(/\bout:\S+/, "").replace(/\b(term|to|go|file|math):\S+/g, "").trim();
  const term = (marks: string) => (app.book!.terms ? marks.match(/term:(\S+)/)?.[1] : undefined);
</script>

{#snippet piece(p: (typeof parts)[number])}
  {#if p.marks.startsWith("pic:")}<span class="pic" role="img" aria-label={app.book!.reference ? "Ethiopic letter" : p.text} style={picture(p.marks)}>{p.text}</span>
  {:else if p.marks.includes("math:")}{@html app.book!.math?.[Number(p.marks.match(/math:(\d+)/)![1])]?.m ?? p.text}
  {:else if p.marks.includes("go:")}<a class="ref" href="#/{p.marks.match(/\bgo:(\S+)/)![1]}" draggable="false">{p.text}</a>
  {:else if p.marks.includes("file:")}<a class="ref" href="/api/file/{app.book!.id}/{p.marks.match(/\bfile:(\S+)/)![1]}" draggable="false">{p.text}</a>
  {:else if p.marks.includes("out:http")}<a class="ref" href={p.marks.match(/\bout:(\S+)/)![1]} target="_blank" rel="noreferrer" draggable="false">{p.text}</a>
  {:else if p.ref && target(p.ref)}<a class="ref" href={target(p.ref)} draggable="false">{p.text}</a>
  {:else if p.marks.includes("to:")}<a class="ref" href="#/{app.book!.id}/{p.marks.match(/\bto:(\S+)/)![1]}" draggable="false">{p.text}</a>
  {:else if term(p.marks)}<span class="term" role="button" tabindex={/\bword\b/.test(p.marks) ? -1 : 0} data-term={term(p.marks)}>{p.text}</span>
  {:else}{p.text}{/if}
{/snippet}

<!-- Text offsets are counted from this element, so it must hold the book's words and nothing else. -->
<span class="text" data-b={fixed ? undefined : id}>{#each parts as p}{#if p.h}<mark class={["hl", p.h.color, look(p.marks), { noted: p.tail && p.h.note, active: app.editing === p.h.id }]} hidden={p.off} data-h={p.h.id}>{@render piece(p)}</mark>{:else if p.marks || p.ref || p.off}<span hidden={p.off} class={p.marks.startsWith("pic:") ? "" : look(p.marks)}>{@render piece(p)}</span>{:else}{p.text}{/if}{/each}</span>
