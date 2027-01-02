<script lang="ts">
  import { tr } from "./lang";
  import type { BookSummary } from "../../../server/types";
  import { rank, termOf } from "../../../server/course";
  import { dayOf, rehearsal } from "./agenda";
  import { agenda } from "./due.svelte";
  import Agenda from "./Agenda.svelte";
  import Brightspace from "./Brightspace.svelte";
  import ClassTimes from "./ClassTimes.svelte";
  import Line from "./Line.svelte";
  import { app } from "./state.svelte";
  import Slides from "./Slides.svelte";
  import Tick from "./Tick.svelte";
  import Undo from "./Undo.svelte";

  let { page }: { page?: string } = $props();
  const adding = $derived(page === "add");
  const natural = (a: string, b: string) => a.localeCompare(b, "en", { numeric: true });
  interface Course { code: string; primers: BookSummary[]; decks: BookSummary[] }
  /** Courses by term, the latest first. Each holds its primer, if it has one, and its decks. */
  const terms = $derived.by(() => {
    const by = new Map<string, Map<string, Course>>();
    for (const b of app.shelf ?? []) if (b.course) {
      const { term, code } = b.course, all = by.get(term) ?? new Map<string, Course>(), course = all.get(code.toLowerCase()) ?? { code, primers: [], decks: [] };
      by.set(term, all.set(code.toLowerCase(), course));
      (b.slides ? course.decks : course.primers).push(b);
    }
    return [...by].sort((a, b) => rank(b[0]) - rank(a[0])).map(([term, all]) => ({ term, courses: [...all.values()].sort((a, b) => natural(a.code, b.code)).map((c) => ({ ...c, decks: c.decks.sort((a, b) => natural(a.title, b.title)) })) }));
  });
  /** This term's courses come first, in short, then what's due. The other terms are below. */
  const term = $derived(termOf(agenda.now));
  /** A primer to rehearse from, when no exam that's still to come has a button for it. */
  const alone = (b: BookSummary) => !!agenda.all && rehearsal(b.course!, agenda.all.courses)?.id === b.id && !agenda.all.items.some((d) => d.kind === "exam" && !d.hidden && dayOf(d.at) >= dayOf(agenda.now) && d.course && rehearsal(d.course, agenda.all!.courses)?.id === b.id);
</script>

{#snippet held(t: (typeof terms)[number], brief: boolean)}
  <h2>{t.term}</h2>
  <ul class={{ brief }}>{#each t.courses as c (c.code)}
    <li>
      {#each c.primers as b (b.id)}<Line {b} {brief} />{#if alone(b)}<div class="held"><span class="code"></span><a href="#/{b.id}/rehearse">{tr`Rehearse for an exam`}</a></div>{/if}{/each}
      {#if c.decks.length}<div class="held"><span class="code">{c.primers.length ? "" : c.code}</span><span id="slides-{c.decks[0]!.id}">{tr`Slides`}</span>
        <ul aria-labelledby="slides-{c.decks[0]!.id}">{#each c.decks as d (d.id)}<li><a href="#/{d.id}" title={d.done ? tr`${d.done} of ${d.sections} sections complete` : undefined}>{d.title}</a>{#if d.done === d.sections}<Tick />{/if}</li>{/each}</ul></div>{/if}
    </li>
  {/each}</ul>
{/snippet}

<main class="vocab courses">
  {#if page === "brightspace"}<Brightspace />
  {:else if page === "times"}<ClassTimes />
  {:else}
  {#if adding}<a class="up" href="#/courses">{tr`Courses`}</a><h1>{tr`Add slides`}</h1>
  {:else}<h1>{tr`Courses`}</h1><Undo />{#each terms.filter((t) => t.term === term) as t (t.term)}{@render held(t, true)}{/each}<Agenda />{/if}
  <Slides {adding} />
  {#if !adding}{#each terms.filter((t) => t.term !== term) as t (t.term)}{@render held(t, false)}{/each}
    {#if app.shelf && !terms.length}<p class="none">{tr`No courses yet. Drop your slides here, or import your primers from the terminal:`}</p><pre>superbooks import path/to/primers</pre>{/if}{/if}
  {/if}
</main>
