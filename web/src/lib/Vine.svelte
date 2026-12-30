<script lang="ts">
  import { onMount } from "svelte";
  import { MIDDLE, strand, vine } from "./vine";

  /** The band at the head of a page in a manuscript, with a leaf for every book you've finished. */
  let { leaves, onend }: { leaves: number; onend: () => void } = $props();
  const width = document.documentElement.clientWidth;
  // svelte-ignore state_referenced_locally
  const { places, step, leaves: all } = vine(leaves, width);
  onMount(() => { const t = setTimeout(onend, 9500); return () => clearTimeout(t); });
</script>

<svg class="vine" {width} height="52" aria-hidden="true">
  <defs>{#each { length: Math.floor(places / 2) } as _, i}<clipPath id="over{i}"><rect x={(2 * i + 0.75) * step} y={MIDDLE - 9} width={step / 2} height="18" /></clipPath>{/each}</defs>
  {#each all as l}<g transform="translate({l.x} {l.y}) rotate({l.turn})"><path class="leaf" style:animation-delay="{0.3 + (l.x / width) * 2.8}s" d="M0 0C4 -5.5 11 -5 16 0C11 5 4 5.5 0 0Z" /></g>{/each}
  <g class="band">
    <path d={strand(0, places, step, true)} />
    <path class="other gap" d={strand(0, places, step, false)} /><path class="other" d={strand(0, places, step, false)} />
    <!-- At every second crossing the first strand goes over. -->
    {#each { length: Math.floor(places / 2) } as _, i}<g clip-path="url(#over{i})"><path class="gap" d={strand(2 * i, Math.min(2 * i + 2, places), step, true)} /><path d={strand(2 * i, Math.min(2 * i + 2, places), step, true)} /></g>{/each}
  </g>
</svg>
