<script lang="ts">
  import { lasting, tr } from "./lang";
  import type { BookSummary } from "../../../server/types";
  import { minutesLeft } from "./sort";
  import { app } from "./state.svelte";

  /** A book with a page of its own, on one line: a course's code or a language, and where to go on. In short, it has no bar, and only says where you stopped. */
  let { b, brief = false }: { b: BookSummary; brief?: boolean } = $props();
  const next = $derived((b.course ?? b.programming)!.next);
  const status = $derived(b.words < 300 ? tr`Nothing to read yet` : b.done === b.sections ? tr`Finished` : b.read || b.done ? tr`${lasting(minutesLeft(b, app.all), true)} left` : tr`${lasting(minutesLeft(b, app.all), true)} to read`);
</script>

<a class="entry" href="#/{b.id}">
  <span class="code">{b.course?.code ?? b.programming!.about}</span>
  <strong>{b.course ? b.title.replace(`${b.course.code} `, "") : b.title}</strong>
  <span class="what">{b.words < 300 ? "" : b.last ? tr`Continue with ${next}` : brief ? "" : tr`Starts with ${next}`}</span>
  <span class="time">{status}</span>
  {#if b.done && !brief}<progress max={b.sections} value={b.done} aria-label={tr`${b.done} of ${b.sections} sections complete`} title={tr`${b.done} of ${b.sections} sections complete`}></progress>{/if}
</a>
