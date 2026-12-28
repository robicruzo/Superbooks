<script lang="ts">
  import { app, type Cover } from "./state.svelte";

  const COVERS: { is: Cover; name: string; what: string }[] = [
    { is: "bars", name: "Bars", what: "A bar over every line that’s hidden." },
    { is: "nothing", name: "Nothing", what: "Only the sentence you’re on, where it stands on the page." },
    { is: "mark", name: "End mark", what: "The same, with a ■ once you reach the paragraph’s last sentence." },
    { is: "box", name: "Box", what: "A rectangle around the paragraph, so you can see how long it is." },
  ];
</script>

<main class="vocab settings">
  <a class="up" href="#/">Library</a>
  <h1>Settings</h1>
  <fieldset>
    <legend>Hidden sentences on slides</legend>
    <p>What you see in place of the sentences you’re not on. On a slide, <kbd>R</kbd> hides them or shows them again.</p>
    <div class="covers">
      {#each COVERS as c (c.is)}
        <label>
          <span class={["sample", `as-${c.is}`]} aria-hidden="true"><span><i>One paragraph fills the screen. You read it a sentence at a time.</i> The last one ends it.{#if c.is === "mark"}<b>&nbsp;■</b>{/if}</span></span>
          <span class="name"><input type="radio" name="cover" aria-label={c.name} aria-describedby="cover-{c.is}" value={c.is} checked={app.cover === c.is} onchange={() => app.setCover(c.is)} /> {c.name}</span>
          <span class="what" id="cover-{c.is}">{c.what}</span>
        </label>
      {/each}
    </div>
  </fieldset>
</main>
