<script lang="ts">
  import { onMount } from "svelte";
  import type { Meeting } from "../../../server/types";
  import { courseKey as key, courseName, rank, sameCourse } from "../../../server/course";
  import { dated, hours } from "./agenda";
  import { agenda } from "./due.svelte";
  import { locale, tr } from "./lang";

  /** When each course meets. A course can have more than one, such as a lab. */
  onMount(() => void agenda.load());
  const all = $derived(agenda.all);
  // One whose books are all gone is still a course here while it has class times.
  const met = $derived((all?.meetings ?? []).map((m) => m.course).filter((c, i, cs) => !all!.courses.some((x) => sameCourse(x, c)) && cs.findIndex((x) => sameCourse(x, c)) === i));
  const courses = $derived([...all?.courses ?? [], ...met].sort((a, b) => rank(b.term) - rank(a.term) || a.code.localeCompare(b.code)));
  const DAYS = [1, 2, 3, 4, 5, 6, 0].map((n) => ({ n, name: new Date(2026, 1, 1 + n).toLocaleDateString(locale, { weekday: "short" }) }));
  const date = (d: string) => dated(d).toLocaleDateString(locale, { month: "short", day: "numeric" });

  let edited = $state<(Omit<Meeting, "course"> & { course: string }) | null>(null);
  const isNew = $derived(!!edited && !all?.meetings.some((m) => m.id === edited!.id));
  const ready = $derived(!!edited?.course && edited.days.length > 0 && !!edited.from);
  const start = () => { edited = { id: crypto.randomUUID(), course: courses[0] ? key(courses[0]) : "", days: [], from: "", to: "", room: "", first: "", last: "" }; };
  async function save() {
    const { course, ...m } = $state.snapshot(edited!), c = courses.find((c) => key(c) === course);
    if (ready && c && await agenda.putMeeting({ ...m, course: { code: c.code, term: c.term } })) edited = null;
  }
</script>

{#snippet form()}
  <form class="edit" onsubmit={(e) => { e.preventDefault(); void save(); }}>
    <div class="fields"><label>{tr`Course`} <select bind:value={edited!.course}>{#each courses as c (key(c))}<option value={key(c)}>{courseName(c)}</option>{/each}</select></label>
      <label>{tr`Starts`} <input type="time" required bind:value={edited!.from} /></label>
      <label>{tr`Ends (optional)`} <input type="time" bind:value={edited!.to} /></label>
      <label>{tr`Room (optional)`} <input maxlength="100" bind:value={edited!.room} /></label></div>
    <fieldset class="days"><legend>{tr`Days`}</legend>{#each DAYS as { n, name } (n)}<label><input type="checkbox" value={n} bind:group={edited!.days} /> {name}</label>{/each}</fieldset>
    <div class="fields"><label>{tr`First day (optional)`} <input type="date" bind:value={edited!.first} /></label><label>{tr`Last day (optional)`} <input type="date" bind:value={edited!.last} /></label></div>
    <div class="bar"><button class="button" disabled={!ready}>{tr`Save`}</button> <button type="button" class="quiet" onclick={() => (edited = null)}>{tr`Cancel`}</button>
      {#if !isNew}<button type="button" class="quiet rid far" onclick={() => { void agenda.dropMeeting(edited!.id); edited = null; }}>{tr`Delete`}</button>{/if}</div>
  </form>
{/snippet}

<a class="up" href="#/courses">{tr`Courses`}</a>
<h1>{tr`Class times`}</h1>
{#if all}
  {#if agenda.problem}<p role="alert">{agenda.problem}</p>{/if}
  {#if courses.length}{#if !edited}<p class="bring"><button class="button" onclick={start}>{tr`Add a class time`}</button></p>{/if}
  {:else}<p class="none">{tr`Add slides or a primer first, so that there’s a course to choose.`}</p>{/if}
  {#if isNew}{@render form()}{/if}
  <ul class="pairs">{#each all.meetings as m (m.id)}
    <li>{#if edited?.id === m.id}{@render form()}{:else}
      <div><span>{courseName(m.course)}</span><small>{[DAYS.filter((d) => m.days.includes(d.n)).map((d) => d.name).join(", "), hours(m, locale), m.room, m.first && tr`from ${date(m.first)}`, m.last && tr`until ${date(m.last)}`].filter(Boolean).join(", ")}</small></div>
      <button class="quiet" aria-label={tr`Edit ${courseName(m.course)}`} onclick={() => { edited = { ...m, course: key(m.course) }; }}>{tr`Edit`}</button>{/if}</li>
  {/each}</ul>
{/if}
