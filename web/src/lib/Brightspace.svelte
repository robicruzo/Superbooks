<script lang="ts">
  import { onMount } from "svelte";
  import { courseKey as key, courseName, rank, sameCourse } from "../../../server/course";
  import { agenda, trouble } from "./due.svelte";
  import { lasting, tr } from "./lang";

  /** Where the deadlines come from: a private link, or a file. */
  let link = $state(""), problem = $state(""), told = $state(""), input = $state<HTMLInputElement>();
  onMount(() => void agenda.load());
  const all = $derived(agenda.all);
  const ago = $derived(all?.link ? (agenda.now - all.link.at) / 60_000 : 0);
  const count = () => agenda.all?.items.filter((d) => d.feed).length ?? 0;
  async function run(work: () => Promise<string>) {
    const before = count();
    problem = told = "";
    problem = await work();
    if (problem || agenda.all?.link?.problem) return;
    const n = count() - before;
    told = n > 0 ? (n === 1 ? tr`1 deadline added.` : tr`${n} deadlines added.`) : tr`Everything is up to date.`;
  }
  async function connect() { await run(() => agenda.connect(link)); if (!problem) link = ""; }
  /** Every course, those of a term first. */
  const from = (term: string) => [...all!.courses].sort((a, b) => Number(b.term === term) - Number(a.term === term) || rank(b.term) - rank(a.term) || a.code.localeCompare(b.code));
</script>

<a class="up" href="#/courses">{tr`Courses`}</a>
<h1>{tr`Brightspace`}</h1>
{#if all}
  {#if all.link}
    <p class="how">{tr`Your calendar from ${all.link.host} is updated when you open Courses.`} {ago < 1 ? tr`Updated just now.` : tr`Updated ${lasting(ago, true)} ago.`}</p>
    {#if all.link.problem && !agenda.busy}<p role="alert">{trouble(all.link.problem)}</p>{/if}
    <p class="bar"><button class="button" disabled={agenda.busy} onclick={() => run(() => agenda.refresh())}>{agenda.busy ? tr`Updating…` : tr`Update now`}</button>
      <button class="quiet rid" disabled={agenda.busy} onclick={() => void agenda.disconnect()}>{tr`Forget the link`}</button></p>
  {:else}
    <p class="how">{tr`In Brightspace, open Calendar, choose Subscribe, pick all your courses, and copy the link.`}</p>
    <form class="tools" onsubmit={(e) => { e.preventDefault(); void connect(); }}>
      <input type="password" autocomplete="off" aria-label={tr`Your private calendar link`} placeholder={tr`Your private calendar link`} bind:value={link} />
      <button class="button" disabled={agenda.busy || !link.trim()}>{agenda.busy ? tr`Fetching…` : tr`Connect`}</button>
    </form>
    <p class="none">{tr`The link works like a password, so it’s kept in a file on this Mac that only you can read, and used only to fetch your calendar.`}</p>
  {/if}
  {#if problem || agenda.problem}<p role="alert">{problem || agenda.problem}</p>{:else if told}<p class="none" role="status">{told}</p>{/if}
  <p class="none">{tr`You can also add a calendar file:`} <button class="quiet" disabled={agenda.busy} onclick={() => input!.click()}>{tr`Choose a file`}</button></p>
  <div hidden><input type="file" accept=".ics,text/calendar" bind:this={input} onchange={() => { const f = input!.files?.[0]; input!.value = ""; if (f) void run(() => agenda.file(f)); }} /></div>
  <p class="none">{tr`What’s already past when it comes is put under Done.`}</p>
  {#if all.names.length}
    <h2>{tr`Which course is which`}</h2>
    <ul class="pairs">{#each [...all.names].sort((a, b) => rank(b.term) - rank(a.term) || a.name.localeCompare(b.name)) as n (n.id)}
      <li><label><span>{n.name} <small>{n.term}</small></span>
        <select value={n.course ? key(n.course) : ""} onchange={(e) => { const c = all.courses.find((c) => key(c) === e.currentTarget.value); void agenda.match(n.id, c ? { code: c.code, term: c.term } : null); }}>
          <option value="">{tr`None of them`}</option>{#each from(n.term) as c (key(c))}<option value={key(c)}>{c.code} {c.title}{c.term === n.term ? "" : ` (${c.term})`}</option>{/each}{#if n.course && !all.courses.some((c) => sameCourse(c, n.course))}<option value={key(n.course)}>{courseName(n.course)}</option>{/if}</select></label></li>
    {/each}</ul>
  {/if}
{/if}
