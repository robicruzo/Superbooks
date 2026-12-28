<script lang="ts">
  import { tr } from "./lang";
  import type { CodeBlock } from "../../../server/types";
  import Inline from "./Inline.svelte";
  import { plain } from "./text";

  let { b, fixed = false }: { b: CodeBlock; fixed?: boolean } = $props();
  let copied = $state(false);
  /** What can be run: without what the code printed, or the prompt before what's typed. */
  function typed(text: string): string {
    const lines = text.split("\n"), prompt = b.lang === "console" ? "$ " : b.lang === "ocaml" && text.startsWith("# ") ? "# " : "";
    if (!prompt || !lines.some((l) => l.startsWith(prompt))) return lines.filter((l) => !l.startsWith("#>")).join("\n");
    let more = false;
    return lines.filter((l) => {
      const mine = more || l.startsWith(prompt);
      if (mine) more = prompt === "$ " ? l.endsWith("\\") : !l.trimEnd().endsWith(";;");
      return mine;
    }).map((l) => (l.startsWith(prompt) ? l.slice(2) : l)).join("\n");
  }
  async function copy() {
    await navigator.clipboard.writeText(typed(plain(b.r)));
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }
</script>

<div class={["code", { out: b.out }]} data-id={b.id}>
  {#if b.name || b.note}<p>{b.name}{#if b.note}<em>{b.note}</em>{/if}</p>{/if}
  <pre><Inline id={b.id} runs={b.r} {fixed} /></pre>
  {#if !b.out}<button class="quiet" aria-label={tr`Copy code`} onclick={copy}>{copied ? tr`Copied` : tr`Copy`}</button>{/if}
</div>
