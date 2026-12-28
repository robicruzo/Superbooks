<script lang="ts">
  import { tr } from "./lang";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  const here = $derived(app.route[0] ?? "");
  // The tab that's open is kept in sight.
  let list: HTMLElement;
  $effect(() => { void here; void tabs.list.length; list.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest", inline: "nearest" }); });
</script>

<div class="strip">
  <a href="#/" aria-current={!here || here === "folder" ? "page" : undefined}>{tr`Library`}</a>
  <a href="#/courses" aria-current={here === "courses" ? "page" : undefined}>{tr`Courses`}</a>
  <a href="#/programming" aria-current={here === "programming" ? "page" : undefined}>{tr`Programming`}</a>
  <div class="open" bind:this={list} role="group" aria-label={tr`Open books`}>
    {#each tabs.list as t, i (t.id)}
      <span class={["tab", { on: t.id === here }]}>
        <a href="#/{t.path}" aria-current={t.id === here ? "page" : undefined} title="{t.title}{i < 9 ? ` (⌥${i + 1})` : ""}" draggable="false"
          onclick={(e) => { if (e.metaKey || e.shiftKey || e.ctrlKey) return; e.preventDefault(); tabs.open(t.id); }}
          onauxclick={(e) => { if (e.button === 1) { e.preventDefault(); e.stopPropagation(); tabs.close(t.id); } }}>{t.title}</a>
        <button aria-label={tr`Close ${t.title}`} title={tr`Close`} onclick={() => tabs.close(t.id)}>×</button>
      </span>
    {/each}
  </div>
</div>
