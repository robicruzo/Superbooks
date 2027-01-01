<script lang="ts">
  import type { SlideCourse } from "../../../server/types";
  import CoursePick, { key, meant, unpicked } from "./CoursePick.svelte";
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** Gives the deck on the screen another name, or puts it in another course. */
  let asking = $state(false), busy = $state(false), problem = $state(""), name = $state("");
  let courses = $state.raw<SlideCourse[]>([]), picked = $state(unpicked());
  const to = $derived(meant(picked, courses));
  const failed = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`;
  async function ask() {
    problem = "";
    try {
      const { title, course } = app.book!;
      courses = ((await fetch("/api/slides").then((r) => r.json())).courses as SlideCourse[]).sort((a, b) => a.code.localeCompare(b.code, "en", { numeric: true }));
      name = title; picked = { ...unpicked(), to: key(course!) }; asking = true;
    } catch { problem = failed; }
  }
  async function save(e: SubmitEvent) {
    e.preventDefault();
    if (busy || !to || !name.trim()) return;
    busy = true;
    problem = await app.placeDeck(app.book!.id, { title: name.trim(), ...to });
    busy = false;
    if (!problem) asking = false;
  }
  const focus = (el: HTMLInputElement) => el.select();
</script>

<svelte:window onkeydown={(e) => { if (asking && e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); asking = false; } }} />

<div class="dropbook">
  {#if asking}
    <form class="move" onsubmit={save}>
      <label>{tr`Name`} <input maxlength="200" bind:value={name} {@attach focus} /></label>
      <CoursePick {courses} bind:picked />
      <button class="quiet" disabled={busy || !to || !name.trim()}>{tr`Save`}</button>
      <button type="button" class="quiet" disabled={busy} onclick={() => (asking = false)}>{tr`Cancel`}</button>
    </form>
  {:else}<button class="quiet rid" onclick={ask}>{tr`Rename or move`}</button>{/if}
  {#if problem}<p role="alert">{problem}</p>{/if}
</div>
