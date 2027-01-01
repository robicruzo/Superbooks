<script lang="ts">
  import { tick, untrack } from "svelte";
  import { lasting, tr } from "./lang";
  import { listener } from "./listen.svelte";
  import { SPEEDS } from "./prefs";
  import { app, short } from "./state.svelte";
  import { stretch } from "./text";

  const here = $derived(listener.at(app.route[1] ?? "") && !app.focusing);
  const block = $derived(listener.line?.b.replace(/:title$|^epigraph$/, "") ?? "");
  const place = $derived(`#/${listener.book!.id}/${listener.section}${block ? `/${block}` : ""}`);

  /** What's being read, on the page: a sentence, or a title. */
  function ranges(): Range[] {
    const line = listener.line, article = document.querySelector<HTMLElement>("main article");
    if (!line || !article || !here) return [];
    const whole = (el: Element) => { const r = document.createRange(); r.selectNodeContents(el); return r; };
    if (!line.b) return [...article.querySelectorAll(":scope > header h1, :scope > .lead")].map(whole);
    if (line.b.endsWith(":title")) return [...article.querySelectorAll(`[data-id="${CSS.escape(line.b.slice(0, -6))}"] > h3`)].map(whole);
    const el = article.querySelector<HTMLElement>(`.text[data-b="${CSS.escape(line.b)}"]`);
    return el ? [stretch(el, line.s, line.e)] : [];
  }
  const inView = (r: DOMRect) => r.bottom > 60 && r.top < innerHeight - 110;
  let gliding = 0;      // until then, it's the page that scrolls and not you
  function follow(far = false) {
    const box = ranges()[0]?.getBoundingClientRect();
    if (!box || !far && box.top > 70 && box.bottom < innerHeight - 130) return;
    gliding = Date.now() + 1000;
    scrollTo({ top: scrollY + box.top - innerHeight * 0.28, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }
  function scrolled() {
    if (!here || Date.now() < gliding) return;
    const box = ranges()[0]?.getBoundingClientRect();
    if (box) listener.away = !inView(box);
  }
  $effect(() => {
    void [listener.line, here, app.book, app.route];
    for (const h of app.saved.highlights) void h.color;      // a new one redraws the paragraph
    void tick().then(() => {
      const all = ranges();
      if (all.length) CSS.highlights?.set("heard", new Highlight(...all)); else CSS.highlights?.delete("heard");
      if (untrack(() => !listener.away && listener.playing)) follow();
    });
  });
  $effect(() => () => { CSS.highlights?.delete("heard"); });
  // By sentence, on slides and full screen, the light is what shows it. Back from there, the page goes to it.
  let own = false;
  $effect(() => {
    const now = app.focusing;
    untrack(() => { if (!now && own && listener.at(app.route[1] ?? "")) {      // the page settles first
         if (!listener.playing) listener.catchUp(); setTimeout(() => { if (here) { listener.away = false; follow(); } }, 80); } });
    own = now;
  });

  function back(e: MouseEvent) {
    listener.away = false;
    if (here) { e.preventDefault(); follow(true); } else gliding = Date.now() + 1500;
  }

  let now = $state(Date.now());
  $effect(() => { const t = setInterval(() => (now = Date.now()), 5000); return () => clearInterval(t); });
  const left = $derived(typeof listener.sleep === "number" ? Math.max(1, Math.ceil((listener.sleep - now) / 60_000)) : 0);
  function rest(to: string) {
    listener.asked = to; now = Date.now();
    listener.sleep = to === "section" ? "section" : to ? now + Number(to) * 60_000 : null;
  }
</script>

<svelte:window onscroll={scrolled} />

{#if !app.focusing}
  <section class="player" aria-label={tr`Reading aloud`}>
    <button class="go" aria-label={listener.playing ? tr`Pause` : tr`Play`} title="{listener.playing ? tr`Pause` : tr`Play`} (L)" onclick={() => listener.toggle()}>
      <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true">{#if listener.playing}<path d="M4 3h3v10H4zM9 3h3v10H9z" fill="currentColor" />{:else}<path d="M4.5 2.5v11l9-5.5z" fill="currentColor" />{/if}</svg>
    </button>
    <button aria-label={tr`Say the sentence again, or go back one`} title="{tr`Say the sentence again, or go back one`} (,)" onclick={() => listener.back()}>
      <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true"><path d="M3.5 3v10" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /><path d="M13 3v10L5.5 8z" fill="currentColor" /></svg>
    </button>
    <button aria-label={tr`Forward one sentence`} title="{tr`Forward one sentence`} (.)" onclick={() => listener.forward()}>
      <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true"><path d="M12.5 3v10" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /><path d="M3 3v10l7.5-5z" fill="currentColor" /></svg>
    </button>
    <p>
      <span role="status">{#if listener.problem}{listener.problem}
      {:else if listener.waiting}{tr`Getting the voice ready…`}
      {:else if !here || listener.away}<a href={place} onclick={back}>{here ? tr`Go to the sentence being read` : listener.title}</a>
      {:else}{listener.title}{/if}</span>
      {#if !listener.problem}<small>{!here && !listener.book!.article ? `${short(listener.book!)}. ` : ""}{tr`About ${lasting(Math.max(1, listener.left), true)} left`}</small>{/if}
    </p>
    <label title="{tr`Speed`} (&lt; &gt;)">{tr`Speed`}
      <select value={listener.speed} onchange={(e) => listener.setSpeed(Number(e.currentTarget.value))}>{#each SPEEDS as s (s)}<option value={s}>{s}×</option>{/each}</select>
    </label>
    <label>{tr`Stop`}
      <select value={listener.sleep === null ? "" : listener.asked} onchange={(e) => rest(e.currentTarget.value)}>
        <option value="">{tr`Never`}</option>
        {#each [15, 30, 45, 60] as m (m)}<option value={String(m)}>{listener.asked === String(m) && left ? left === 1 ? tr`In a minute` : tr`In ${left} minutes` : tr`In ${m} minutes`}</option>{/each}
        <option value="section">{listener.book!.article ? tr`After this article` : tr`After this section`}</option>
      </select>
    </label>
    <button aria-label={tr`Stop listening`} title={tr`Stop listening`} onclick={() => listener.close()}>
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg>
    </button>
  </section>
{/if}
