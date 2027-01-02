<script lang="ts" module>
  import type { Due, DueKind } from "../../../server/types";
  import { dayOf, plus } from "./agenda";
  /** Due tomorrow, at the end of the day. */
  export const blank = (now: number): Due => ({ id: `own-${crypto.randomUUID()}`, title: "", at: new Date(`${plus(dayOf(now), 1)}T23:59`).getTime(), kind: "homework", course: null, about: "", done: null, covers: [] });
</script>

<script lang="ts">
  import { untrack } from "svelte";
  import { courseKey, courseName, rank } from "../../../server/course";
  import { agenda } from "./due.svelte";
  import { lasting, locale, tr } from "./lang";

  /** One thing that's due. What came from a calendar can't be rewritten here, but its kind and chapters are yours. */
  let { item, onclose }: { item: Due; onclose: (id: string) => void } = $props();
  const was = untrack(() => item), two = (n: number) => String(n).padStart(2, "0"), at = new Date(was.at);
  const courses = $derived([...agenda.all!.courses].sort((a, b) => rank(b.term) - rank(a.term) || a.code.localeCompare(b.code)));
  const key = (c: Due["course"]) => (c ? courseKey(c) : ""), close = () => onclose(was.id);
  const KINDS: [DueKind, string][] = [["homework", tr`Homework`], ["reading", tr`Reading`], ["quiz", tr`Quiz`], ["exam", tr`Exam`], ["other", tr`Something else`]];
  const fresh = !agenda.all!.items.some((d) => d.id === was.id);

  let title = $state(was.title), kind = $state(was.kind), course = $state(key(was.course)), about = $state(was.about);
  let day = $state(dayOf(was.at)), hour = $state(was.allDay ? "" : `${two(at.getHours())}:${two(at.getMinutes())}`);
  let covers = $state(was.covers), listed = $state(was.kind === "reading" || was.covers.length > 0), saving = $state(false), problem = $state("");
  const chosen = $derived(courses.find((c) => key(c) === course) ?? null);
  const ready = $derived(!!was.feed || !!title.trim() && !!day);
  const has = (book: string, chapter: string) => covers.some((c) => c.book === book && c.chapter === chapter);
  const cover = (book: string, chapter: string, on: boolean) => { covers = on ? [...covers, { book, chapter }] : covers.filter((c) => c.book !== book || c.chapter !== chapter); };

  /** The form stays, with what was typed, until it's saved. */
  async function save() {
    if (!ready || saving) return;
    saving = true; problem = "";
    // A kind that's finished in its own way is asked again when that changes.
    const yours = { kind, covers: $state.snapshot(covers) };
    problem = await agenda.save(was.feed ? { ...was, ...yours } : { ...was, ...yours, title: title.trim(), about: about.trim(), at: new Date(`${day}T${hour || "23:59"}`).getTime(), allDay: hour ? undefined : true,
      course: chosen ? { code: chosen.code, term: chosen.term } : course ? was.course : null });
    saving = false;
    if (!problem) close();
  }
  const focus = (el: HTMLElement) => el.focus();
  const escape = (el: HTMLElement) => {
    const on = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
    el.addEventListener("keydown", on);
    return () => el.removeEventListener("keydown", on);
  };
</script>

<form class="edit" onsubmit={(e) => { e.preventDefault(); void save(); }} {@attach escape}>
  {#if was.feed}
    <p><strong>{was.title}</strong><br /><small>{[was.course?.code ?? was.feed.from, new Date(was.at).toLocaleString(locale, { weekday: "long", month: "long", day: "numeric", ...was.allDay ? {} : { hour: "numeric", minute: "2-digit" } })].filter(Boolean).join(", ")}</small></p>
    {#if was.about}<p class="about">{was.about}</p>{/if}
    {#if was.feed.url}<p><a href={was.feed.url} target="_blank" rel="noopener noreferrer">{tr`Open in Brightspace`}</a></p>{/if}
  {:else}
    <input aria-label={tr`What’s due`} placeholder={tr`What’s due`} maxlength="300" bind:value={title} {@attach focus} />
  {/if}
  {#if !was.feed}<div class="fields">
    <label>{tr`Date`} <input type="date" required bind:value={day} /></label>
    <label>{tr`Time (optional)`} <input type="time" bind:value={hour} /></label>
  </div>{/if}
  <div class="fields">
    {#if !was.feed}
      <label>{tr`Course`} <select bind:value={course}><option value="">{tr`No course`}</option>{#each courses as c (key(c))}<option value={key(c)}>{courseName(c)}</option>{/each}{#if was.course && !courses.some((c) => key(c) === key(was.course))}<option value={key(was.course)}>{courseName(was.course)}</option>{/if}</select></label>
    {/if}
    <label>{tr`Kind`} <select bind:value={kind} onchange={() => { listed = kind === "reading" || covers.length > 0; }}>{#each KINDS as [k, name] (k)}<option value={k}>{name}</option>{/each}</select></label>
  </div>
  {#if !was.feed}<textarea class="grow" rows="2" maxlength="4000" aria-label={tr`Details`} placeholder={tr`Details (optional)`} bind:value={about}></textarea>{/if}
  {#if chosen?.books.length}
    <details bind:open={listed}><summary id="reads-{was.id}">{tr`What to read for it`}{#if covers.length}{" "}<span>{covers.length}</span>{/if}</summary><fieldset aria-labelledby="reads-{was.id}">
      {#each chosen.books as b (b.id)}
        {#if b.slides}{const c = $derived(b.chapters)}<label><input type="checkbox" checked={has(b.id, "")} onchange={(e) => cover(b.id, "", e.currentTarget.checked)} /> <span>{b.title}</span> <small>{c.every((x) => x.done === x.sections) ? tr`Finished` : tr`Slides`}</small></label>
        {:else}{#each b.chapters as c (c.id)}<label><input type="checkbox" checked={has(b.id, c.id)} onchange={(e) => cover(b.id, c.id, e.currentTarget.checked)} /> <span>{c.title}</span> <small>{c.done === c.sections ? tr`Finished` : tr`${lasting(c.minutes, true)} left`}</small></label>{/each}{/if}
      {/each}
    </fieldset></details>
  {/if}
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="bar">
    <button class="button" disabled={!ready || saving}>{tr`Save`}</button>
    <button type="button" class="quiet" onclick={close}>{tr`Cancel`}</button>
    {#if !fresh}<button type="button" class="quiet rid far" onclick={() => { void agenda.drop(was); close(); }}>{tr`Delete`}</button>{/if}
  </div>
</form>
