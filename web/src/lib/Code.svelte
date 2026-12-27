<script lang="ts">
  import type { CodeBlock } from "../../../server/types";
  import Inline from "./Inline.svelte";
  import { plain } from "./text";

  let { b, fixed = false }: { b: CodeBlock; fixed?: boolean } = $props();
  let copied = $state(false);
  // What the code printed, on lines that start with "#>", stays behind.
  async function copy() {
    await navigator.clipboard.writeText(plain(b.r).split("\n").filter((l) => !l.startsWith("#>")).join("\n"));
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }
</script>

<div class={["code", { out: b.out }]} data-id={b.id}>
  <pre><Inline id={b.id} runs={b.r} {fixed} /></pre>
  {#if !b.out}<button class="quiet" aria-label="Copy code" onclick={copy}>{copied ? "Copied" : "Copy"}</button>{/if}
</div>
