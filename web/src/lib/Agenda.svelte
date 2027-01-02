<script lang="ts">
  import { onMount } from "svelte";
  import type { Due } from "../../../server/types";
  import { between, chaptersOf, dated, dayOf, hours, isDone, plan, rehearsal } from "./agenda";
  import { agenda, trouble } from "./due.svelte";
  import DueForm, { blank } from "./DueForm.svelte";
  import { lasting, locale, tr } from "./lang";
  import { paged } from "./paged.svelte";
  import Pages from "./Pages.svelte";
  import { onPage } from "./sort";

  /** Coursework, under this term's courses: what's late, the next seven days, the exams after them, and the rest. */
  const all = $derived(agenda.all), today = $derived(dayOf(agenda.now));
  const laid = $derived(all && plan(all, agenda.now));
  let edited = $state.raw<Due | null>(null), open = $state(false);
  const isNew = $derived(!!edited && !all?.items.some((d) => d.id === edited!.id));
  const close = (id: string) => { if (edited?.id === id) edited = null; };
  const later = paged(() => "later"), done = paged(() => "done");
  const ahead = $derived(onPage([], laid?.later ?? [], later.page)), over = $derived(onPage([], laid?.done ?? [], done.page));
  const empty = $derived(!!all && !all.items.some((d) => !d.hidden) && !all.meetings.length);

  onMount(() => {
    void agenda.visit();
    const tick = setInterval(() => { agenda.now = Date.now(); }, 60_000);
    return () => { clearInterval(tick); agenda.gone = null; agenda.problem = ""; };
  });

  const weekday = (day: string) => (day === today ? tr`Today` : dated(day).toLocaleDateString(locale, { weekday: "short", day: "numeric" }));
  const date = (at: number) => new Date(at).toLocaleDateString(locale, { weekday: "short", month: "short", day: "numeric" });
  const time = (at: number) => new Date(at).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" });
  /** The end of the day is when most things are due, so only another time is said. */
  const late = (at: number) => { const d = new Date(at); return d.getHours() === 23 && d.getMinutes() === 59; };
  const course = (d: Due) => d.course?.code ?? d.feed?.from.replace(/ Section \w+$/, "") ?? "";
  const away = (d: Due) => { const n = between(today, dayOf(d.at)); return n === 1 ? tr`tomorrow` : tr`in ${n} days`; };
  /** What's left of the chapters. */
  function reading(d: Due) {
    const chapters = chaptersOf(d, all!.courses), left = chapters.filter((c) => c.done < c.sections), minutes = left.reduce((n, c) => n + c.minutes, 0);
    return { left, said: !chapters.length ? "" : !left.length ? tr`All of its reading is done` : chapters.length === 1 ? "" : tr`${chapters.length - left.length} of ${chapters.length} chapters read, ${lasting(minutes, true)} left` };
  }
</script>

<svelte:window onfocus={() => void agenda.load()} />

{#snippet row(d: Due, dates: boolean)}
  {const did = $derived(isDone(d, all!.courses, agenda.now))}{const read = $derived(reading(d))}{const primer = $derived(d.kind === "exam" ? rehearsal(d.course, all!.courses) : undefined)}{const when = $derived([dates && date(d.at), !d.allDay && !late(d.at) && time(d.at)].filter(Boolean).join(", "))}
  <li class={["due", { did, slight: d.kind === "other" }]}>
    {#if edited?.id === d.id}<DueForm item={d} onclose={close} />{:else}
      <input type="checkbox" id="due-{d.id}" checked={did} onchange={(e) => void agenda.put({ ...d, done: e.currentTarget.checked })} />
      <div>
        <label for="due-{d.id}">{d.title}</label>
        <small>{#if when}<b>{when}</b>{/if}<span>{[course(d), d.kind === "exam" && !did && dayOf(d.at) > today && away(d), d.feed?.gone && tr`No longer in Brightspace`, !did && read.said].filter(Boolean).join(", ")}</span></small>
        {#if read.left.length && !did}<ul class="toread">{#each read.left.slice(0, 3) as c (`${c.book}/${c.id}`)}<li><a href="#/{c.book}/{c.next}">{c.title}</a> <span>{tr`${lasting(c.minutes, true)} left`}</span></li>{/each}{#if read.left.length > 3}<li class="none">{tr`and ${read.left.length - 3} more`}</li>{/if}</ul>{/if}
      </div>
      {#if primer}<a class="quiet" href="#/{primer.id}/rehearse/{d.id}" aria-label={tr`Rehearse for ${d.title}`}>{tr`Rehearse`}</a>{/if}
      <button class="quiet" aria-label={d.feed ? tr`Details of ${d.title}` : tr`Edit ${d.title}`} onclick={() => (edited = d)}>{d.feed ? tr`Details` : tr`Edit`}</button>
    {/if}
  </li>
{/snippet}

{#if all && laid}
  <section class="agenda" aria-labelledby="week">
    <div class="tools">
      <h2 id="week">{tr`This week`}</h2>
      {#if !isNew}<button class="button" onclick={() => (edited = blank(agenda.now))}>{tr`Add what’s due`}</button>{/if}
      <a class="quiet" href="#/courses/brightspace">{tr`Brightspace`}</a>
      <a class="quiet" href="#/courses/times">{tr`Class times`}</a>
    </div>
    {#if agenda.problem}<p role="alert">{agenda.problem}</p>{/if}
    {#if all.link?.problem && !agenda.busy}<p class="none" role="status">{tr`Your Brightspace calendar wasn’t updated.`} {trouble(all.link.problem)}</p>{/if}
    {#if agenda.gone}<p class="none" role="status">{tr`Deleted “${agenda.gone.title}”.`} <button class="quiet" onclick={() => void agenda.undo()}>{tr`Undo`}</button></p>{/if}
    {#if isNew}<DueForm item={edited!} onclose={close} />{/if}
    {#if empty}
      {#if !isNew}<p class="none">{tr`Nothing here yet. Bring in your deadlines from Brightspace, or add them yourself.`}</p>{/if}
    {:else}
      {#if laid.late.length}<div class="day late"><h3>{tr`Overdue`}</h3><ul>{#each laid.late as d (d.id)}{@render row(d, true)}{/each}</ul></div>{/if}
      {#each laid.days as { day, meetings, items } (day)}
        {#if day === today || items.length || meetings.length}
          <div class={["day", { present: day === today }]}><h3>{weekday(day)}</h3>
            <ul>
              {#each meetings as m (m.id)}<li class="meets"><span>{hours(m, locale)}</span> {m.course.code}{m.room && `, ${m.room}`}</li>{/each}
              {#each items as d (d.id)}{@render row(d, false)}{/each}
              {#if !items.length && day === today}<li class="none">{tr`Nothing due today`}</li>{/if}
            </ul>
          </div>
        {/if}
      {/each}
      {#if laid.exams.length}<div class="day"><h3>{tr`Exams`}</h3><ul>{#each laid.exams as d (d.id)}{@render row(d, true)}{/each}</ul></div>{/if}
      {#if laid.later.length}<div class="day"><h3>{tr`Later`}</h3><div><Pages pages={ahead.pages} page={ahead.page} onturn={(to) => (later.page = to)}><ul>{#each ahead.books as d (d.id)}{@render row(d, true)}{/each}</ul></Pages></div></div>{/if}
      {#if laid.done.length}<details class="over" bind:open><summary>{tr`Done`} <span>{laid.done.length}</span></summary>
        {#if open}<Pages pages={over.pages} page={over.page} onturn={(to) => (done.page = to)}><ul>{#each over.books as d (d.id)}{@render row(d, true)}{/each}</ul></Pages>{/if}</details>{/if}
    {/if}
  </section>
{/if}
