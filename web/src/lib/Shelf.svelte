<script lang="ts">
  import type { BookSummary } from "../../../server/types";
  import { lasting } from "../../../server/pace";
  import { minutesLeft } from "./sort";
  import { app } from "./state.svelte";

  /** Books with a page of their own, one to a line: a course's code or a language, and where to go on. */
  let { books }: { books: BookSummary[] } = $props();
  const next = (b: BookSummary) => (b.course ?? b.programming)!.next;
  const status = (b: BookSummary) => (b.words < 300 ? "Nothing to read yet" : b.done === b.sections ? "Finished" : `${lasting(minutesLeft(b, app.all), true)} ${b.read || b.done ? "left" : "to read"}`);
</script>

<ul>
  {#each books as b (b.id)}
    <li><a href="#/{b.id}">
      <span class="code">{b.course?.code ?? b.programming!.about}</span>
      <strong>{b.title}</strong>
      <span class="what">{b.words < 300 ? "" : b.last ? `Continue with ${next(b)}` : `Starts with ${next(b)}`}</span>
      <span class="time">{status(b)}</span>
      {#if b.done}<progress max={b.sections} value={b.done} aria-label="{b.done} of {b.sections} sections complete" title="{b.done} of {b.sections} sections complete"></progress>{/if}
    </a></li>
  {/each}
</ul>
