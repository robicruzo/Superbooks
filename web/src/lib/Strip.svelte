<script lang="ts">
  import { tr } from "./lang";
  import { split } from "./halves.svelte";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  const PLACES = [["", tr`Library`], ["courses", tr`Courses`], ["programming", tr`Programming`], ["notes", tr`Notes`], ["highlights", tr`Highlights`], ["articles", tr`Articles`], ["papers", tr`Papers`], ["vocab", tr`Vocab`]] as const;
  const here = $derived(["folder", "calibre"].includes(app.route[0] ?? "") ? "" : app.route[0] ?? "");
  // The tab that's open, or the place, is kept in sight. Only the strip scrolls: scrollIntoView would take the page along.
  let list: HTMLElement, strip: HTMLElement, ends: HTMLElement;
  const shown = (id: string) => split.on && (split.tab("left") === id || split.tab("right") === id);
  const close = (id: string) => { if (split.on) void split.drop(id); else tabs.close(id); };
  $effect(() => {
    void here; void tabs.here; void tabs.list.length;
    // In a narrow window the whole strip scrolls, between the Library and the signs, which stay at its ends.
    const all = strip.scrollWidth > strip.clientWidth, over = all ? strip : list;
    const on = list.querySelector("[aria-current]")?.closest(".tab") ?? (all ? strip.querySelector("[aria-current]") : null);
    if (!on || on === strip.firstElementChild || ends.contains(on)) { if (all) strip.scrollLeft = 0; return; }
    const at = on.getBoundingClientRect(), box = over.getBoundingClientRect(), left = box.left + (all ? strip.firstElementChild!.getBoundingClientRect().width : 0);
    over.scrollLeft += Math.min(0, at.left - left) || Math.max(0, at.right - (all ? ends.getBoundingClientRect().left : box.right));
  });
</script>

{#snippet halves()}<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="1.7" y="2.7" width="12.6" height="10.6" rx="1.5" /><path d="M8 3v10" /></svg>{/snippet}

<div class="strip" bind:this={strip}>
  {#each PLACES as [to, name] (to)}<a href="#/{to}" aria-current={here === to ? "page" : undefined}>{name}</a>{/each}
  <div class="open" bind:this={list} role="group" aria-label={tr`Open books and notes`}>
    {#each tabs.list as t, i (t.id)}
      <span class={["tab", { on: t.id === tabs.here, also: t.id !== tabs.here && shown(t.id) }]}>
        <a href="#/{t.path}" aria-current={t.id === tabs.here ? "page" : undefined} title="{t.title}{i < 9 ? ` (⌥${i + 1})` : ""}" draggable="false"
          onclick={(e) => { if (e.metaKey || e.shiftKey || e.ctrlKey) return; e.preventDefault(); tabs.open(t.id); }}
          onauxclick={(e) => { if (e.button === 1) { e.preventDefault(); e.stopPropagation(); close(t.id); } }}>{t.title}</a>
        <button class="side" aria-label={tr`Open ${t.title} beside`} title={tr`Open beside`} onclick={() => split.beside(t.path)}>{@render halves()}</button>
        <button aria-label={tr`Close ${t.title}`} title={tr`Close`} onclick={() => close(t.id)}>×</button>
      </span>
    {/each}
  </div>
  <div class="ends" bind:this={ends}>
  <a class="sign" href="#/time" aria-label={tr`Reading time`} title={tr`Reading time`} aria-current={here === "time" ? "page" : undefined}><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.1" /><path d="M8 4.6V8l2.3 1.5" /></svg></a>
  <a class="sign" href="#/settings" aria-label={tr`Settings`} title={tr`Settings`} aria-current={here === "settings" ? "page" : undefined}><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M2 5h6.2M12 5h2M2 11h2M7.8 11H14" /><circle cx="10.1" cy="5" r="1.9" /><circle cx="5.9" cy="11" r="1.9" /></svg></a>
  {#if split.on}<button class="whole" aria-label={tr`Close the right half`} title={tr`Close the right half`} onclick={() => void split.close()}>×</button>{/if}
  </div>
</div>
