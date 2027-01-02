<script lang="ts">
  import { tr } from "./lang";
  import { untrack } from "svelte";
  import { app } from "./state.svelte";
  import { mentions, within } from "./text";

  let { form, loose, at, x, y, onclose }: { form: string; loose: boolean; at: { section: string; b: string }; x: number; y: number; onclose: () => void } = $props();

  const found = untrack(() => mentions(app.book!, form, at, loose));
  const open = (el: HTMLElement) => { within(el); el.focus({ preventScroll: true }); el.scrollIntoView({ block: "nearest" }); };
  function keys(e: KeyboardEvent & { currentTarget: HTMLElement }) {
    if (e.metaKey || e.ctrlKey || e.altKey || e.key === "Tab" || e.key === "Enter") return;
    e.stopPropagation();
    const by = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (by) e.currentTarget.scrollBy({ top: by * e.currentTarget.clientHeight * 0.6 });
    else if (/^( |Escape|ArrowLeft|ArrowRight)$/.test(e.key)) onclose();
    else return;
    e.preventDefault();
  }
</script>

{#snippet passage(m: (typeof found.list)[number], i: number)}<small>{i ? m.where : tr`First mention, ${m.where}`}</small><span>{m.before}<b>{m.match}</b>{m.after}</span>{/snippet}

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div class="pop mentions-pop" role="dialog" aria-label={tr`Earlier mentions`} tabindex="-1" style:left="{x}px" style:top="{y}px" onkeydown={keys} {@attach open}>
  <p class="head"><strong>{form}</strong> {#if found.total}<span>{found.total === 1 ? tr`In 1 earlier passage` : found.total > found.list.length ? tr`In ${found.total} earlier passages, showing the first and the latest ${found.list.length - 1}` : tr`In ${found.total} earlier passages`}</span>{/if}</p>
  {#if found.total}
    <ol>
      {#each found.list as m, i (m.section + m.block)}
        <!-- While reading by sentence, going there would lose your place. -->
        <li>{#if app.focusing}<div>{@render passage(m, i)}</div>{:else}<a href="#/{app.book!.id}/{m.section}/{m.block}">{@render passage(m, i)}</a>{/if}</li>
      {/each}
    </ol>
  {:else}<p class="none">{tr`It hasn’t come up before this paragraph.`}</p>{/if}
</div>
