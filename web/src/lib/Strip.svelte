<script lang="ts">
  import { tr } from "./lang";
  import { split } from "./halves.svelte";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  const here = $derived(app.route[0] ?? "");
  // The tab that's open is kept in sight. Only the strip scrolls: scrollIntoView would take the page along.
  let list: HTMLElement;
  const shown = (id: string) => split.on && (split.tab("left") === id || split.tab("right") === id);
  const close = (id: string) => { if (split.on) void split.drop(id); else tabs.close(id); };
  $effect(() => {
    void tabs.here; void tabs.list.length;
    const tab = list.querySelector("[aria-current]")?.closest(".tab")?.getBoundingClientRect(), box = list.getBoundingClientRect();
    if (tab) list.scrollLeft += Math.min(0, tab.left - box.left) || Math.max(0, tab.right - box.right);
  });
</script>

{#snippet halves()}<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="1.7" y="2.7" width="12.6" height="10.6" rx="1.5" /><path d="M8 3v10" /></svg>{/snippet}

<div class="strip">
  <a href="#/" aria-current={!here || here === "folder" ? "page" : undefined}>{tr`Library`}</a>
  <a href="#/courses" aria-current={here === "courses" ? "page" : undefined}>{tr`Courses`}</a>
  <a href="#/programming" aria-current={here === "programming" ? "page" : undefined}>{tr`Programming`}</a>
  <a href="#/notes" aria-current={here === "notes" ? "page" : undefined}>{tr`Notes`}</a>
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
  {#if split.on}<button class="whole" aria-label={tr`Close the right half`} title={tr`Close the right half`} onclick={() => void split.close()}>×</button>{/if}
</div>
