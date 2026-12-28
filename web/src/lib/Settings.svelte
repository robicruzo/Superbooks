<script lang="ts">
  import { app, type Cover } from "./state.svelte";

  const FONTS = [["iowan", "Iowan Old Style"], ["charter", "Charter"], ["georgia", "Georgia"], ["libron", "Libron"], ["palatino", "Palatino"], ["seravek", "Seravek"], ["avenir", "Avenir Next"]] as const;
  const SIZES = [[0.9, "Smaller"], [1, "Regular"], [1.15, "Large"], [1.3, "Larger"], [1.5, "Largest"]] as const;
  /** Libron doesn't come with the Mac, so it's offered only where it's installed. */
  let libron = $state(app.font === "libron");
  new FontFace("Libron there", 'local("Libron-Regular"), local("Libron Regular"), local("Libron")').load().then(() => (libron = true), () => {});

  const COVERS: { is: Cover; name: string; what: string }[] = [
    { is: "bars", name: "Bars", what: "A bar over every line that’s hidden." },
    { is: "nothing", name: "Nothing", what: "Only the sentence you’re on, where it stands on the page." },
    { is: "end", name: "End mark", what: "The same, with a ■ where the paragraph ends, so you can see how far it goes." },
    { is: "mark", name: "End mark, last sentence only", what: "The ■ stays hidden until you reach the paragraph’s last sentence." },
    { is: "box", name: "Box", what: "A rectangle around the paragraph, so you can see how long it is." },
  ];
</script>

<main class="vocab settings">
  <a class="up" href="#/">Library</a>
  <h1>Settings</h1>
  <section>
    <h2>Text of your books</h2>
    <fieldset class="choice">
      <legend>Font</legend>
      {#each FONTS.filter(([is]) => is !== "libron" || libron) as [is, name] (is)}
        <label data-font={is}><input type="radio" name="font" value={is} checked={(app.font || "iowan") === is} onchange={() => app.setFont(is === "iowan" ? "" : is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label="Default font" disabled={!app.font} onclick={() => app.setFont("")}>Default</button>
    </fieldset>
    <fieldset class="choice sizes">
      <legend>Size</legend>
      {#each SIZES as [is, name] (is)}
        <label><input type="radio" name="size" value={is} checked={app.size === is} onchange={() => app.setSize(is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label="Default size" disabled={app.size === 1} onclick={() => app.setSize(1)}>Default</button>
    </fieldset>
    <div class="specimen"><div>
      <h3>How a page will look</h3>
      <p>Every book, article and primer is set this way. A sentence can hold <em>a title in italics</em>, <strong>a word in bold</strong> or a year such as 1936, and it should still read easily after an hour. Pick the font and size that you stop noticing.</p>
    </div></div>
  </section>
  <fieldset>
    <legend>Hidden sentences on slides</legend>
    <p>What you see in place of the sentences you’re not on. On a slide, <kbd>R</kbd> hides them or shows them again.</p>
    <div class="covers">
      {#each COVERS as c (c.is)}
        <label>
          <span class={["sample", `as-${c.is}`]} aria-hidden="true">{#if c.is === "end"}<span>One paragraph fills the screen. <i>You read it a sentence at a time. The last one ends it.</i><b>&nbsp;■</b></span>{:else}<span><i>One paragraph fills the screen. You read it a sentence at a time.</i> The last one ends it.{#if c.is === "mark"}<b>&nbsp;■</b>{/if}</span>{/if}</span>
          <span class="name"><input type="radio" name="cover" aria-label={c.name} aria-describedby="cover-{c.is}" value={c.is} checked={app.cover === c.is} onchange={() => app.setCover(c.is)} /> {c.name}</span>
          <span class="what" id="cover-{c.is}">{c.what}</span>
        </label>
      {/each}
    </div>
  </fieldset>
</main>
