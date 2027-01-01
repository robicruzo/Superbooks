<script lang="ts" module>
  import type { SlideCourse } from "../../../server/types";
  export interface Picked { to: string; code: string; season: string; year: number }
  export const key = (c: { code: string; term: string }) => `${c.code}, ${c.term}`;
  const now = new Date();
  export const unpicked = (): Picked => ({ to: "", code: "", season: now.getMonth() < 5 ? "Spring" : now.getMonth() < 7 ? "Summer" : "Fall", year: now.getFullYear() });
  /** The course that's meant, as one that's there or a new one. Null until it has a code and a year. */
  export function meant(p: Picked, courses: SlideCourse[]): { code: string; term: string } | null {
    const term = `${p.season} ${p.year}`, code = p.code.trim();
    return courses.find((c) => (p.to ? key(c) === p.to : c.term === term && c.code.toLowerCase() === code.toLowerCase())) ?? (!p.to && code && p.year >= 2000 && p.year <= 2099 ? { code, term } : null);
  }
</script>

<script lang="ts">
  import { tr } from "./lang";

  /** Chooses one of the courses, or names a new one. */
  let { courses, picked = $bindable(), onchange }: { courses: SlideCourse[]; picked: Picked; onchange?: () => void } = $props();
  const SEASONS: Record<string, string> = { Spring: tr`Spring`, Summer: tr`Summer`, Fall: tr`Fall` };
</script>

<div class="course">
  <label>{tr`Course`} <select bind:value={picked.to} {onchange}>{#each courses as c (key(c))}<option value={key(c)}>{key(c)}</option>{/each}<option value="">{tr`New course`}</option></select></label>
  {#if !picked.to}
    <input aria-label={tr`Course code`} placeholder={tr`Course code`} maxlength="40" bind:value={picked.code} {onchange} />
    <select aria-label={tr`Season`} bind:value={picked.season} {onchange}>{#each Object.entries(SEASONS) as [s, name] (s)}<option value={s}>{name}</option>{/each}</select>
    <input class="year" type="number" min="2000" max="2099" aria-label={tr`Year`} bind:value={picked.year} {onchange} />
  {/if}
</div>
