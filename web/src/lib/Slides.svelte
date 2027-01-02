<script lang="ts">
  import { onMount } from "svelte";
  import type { Deck, SlideCourse } from "../../../server/types";
  import { match } from "./alike";
  import CoursePick, { key, meant, unpicked } from "./CoursePick.svelte";
  import { tr } from "./lang";
  import { app, go } from "./state.svelte";

  /** Decks of slides, from when they're dropped on Courses until they're in one. With "adding", they're looked over here. */
  let { adding }: { adding: boolean } = $props();
  type Part = { title: string; slides: Deck["slides"] };
  interface Row { deck: Deck; parts: Part[]; name: string; replaces: string; keep: number[]; touched: boolean }

  let input: HTMLInputElement, pdfs: HTMLInputElement;
  let rows = $state<Row[]>([]), courses = $state.raw<SlideCourse[]>([]), loaded = $state(false);
  let working = $state(""), problems = $state<string[]>([]), over = $state(false), busy = $state(false);
  let sending: AbortController | undefined, wanting = "";
  let picked = $state(unpicked());

  const natural = (a: string, b: string) => a.localeCompare(b, "en", { numeric: true });
  const stem = (name: string) => name.replace(/\.[a-z]+$/i, "").replace(/\s*\(\d+\)$/, "").replace(/[_\s]+/g, " ").trim();
  /** A deck's name without its course's, which it's listed under. */
  const bare = (name: string, code: string) => { const at = [...name].findIndex((_, i) => name.slice(0, i + 1).replace(/[^a-z0-9]/gi, "").toLowerCase() === code.replace(/[^a-z0-9]/gi, "").toLowerCase()); return (at >= 0 && /^[^\p{L}\p{N}]/u.test(name.slice(at + 1)) && name.slice(at + 1).replace(/^[^\p{L}\p{N}]+/u, "")) || name; };
  const same = (a: string, b: string) => stem(a).toLowerCase() === stem(b).toLowerCase();
  const into = $derived(meant(picked, courses)), course = $derived(into && courses.find((c) => key(c) === key(into)));
  const chosen = $derived(rows.filter((r) => r.keep.length)), slides = $derived(chosen.reduce((n, r) => n + r.keep.length, 0));

  /** The slides that are in the course already, or in a deck above this one. */
  function repeated(row: Row): Set<number> {
    const had = new Set(course?.decks.filter((c) => !rows.some((r) => r.replaces === c.id)).flatMap((c) => c.keys));
    for (const r of rows) { if (r === row) break; for (const s of r.deck.slides) if (s.key) had.add(s.key); }
    const seen = new Set<string>(), out = new Set<number>();
    for (const s of row.deck.slides) { if (s.key && had.has(s.key) || seen.has(s.same)) out.add(s.n); seen.add(s.same); }
    return out;
  }
  /** What to take unless you say otherwise: a slide that's hidden, was there before, or was left out of the older version is not. */
  function usual(row: Row): number[] {
    const again = repeated(row), left = new Set(course?.decks.find((c) => c.id === row.replaces)?.left);
    return row.deck.slides.filter((s) => !s.hidden && !again.has(s.n) && !(s.key && left.has(s.key))).map((s) => s.n);
  }
  /** After the course or the decks changed: which deck each one replaces, and its slides. */
  function settle(anew = true) {
    if (anew) for (const r of rows) {
      const old = course?.decks.find((c) => same(c.file, r.deck.name) && !rows.some((o) => o !== r && o.replaces === c.id));
      r.replaces = old?.id ?? "";
      if (old) r.name = old.title; else if (into) r.name = bare(r.name, into.code);
    }
    for (const r of rows) if (!r.touched) r.keep = usual(r);
  }
  function enter(deck: Deck) {
    const parts: Part[] = [];
    for (const s of deck.slides) { const last = parts.at(-1); if (last?.title === s.part) last.slides.push(s); else parts.push({ title: s.part, slides: [s] }); }
    rows = [...rows, { deck, parts, name: stem(deck.name), replaces: "", keep: [], touched: false }].sort((a, b) => natural(stem(a.deck.name), stem(b.deck.name)));
  }
  /** Which course the decks say they're for. */
  function guess() {
    const said = rows.map((r) => `${r.deck.name} ${r.deck.slides[0]?.title} ${r.deck.slides[0]?.text}`).join("\n"), flat = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
    const found = courses.find((c) => flat(said).includes(flat(c.code)));
    if (found) picked.to = key(found);
    else {
      picked.to = ""; picked.code ||= /\b[A-Z]{2,5}[ -]?\d{3,4}\b/.exec(said)?.[0] ?? "";
      const term = /\b(Spring|Summer|Fall)\s+(20\d\d)\b/i.exec(said);
      if (term) { picked.season = term[1]![0]!.toUpperCase() + term[1]!.slice(1).toLowerCase(); picked.year = Number(term[2]); }
    }
  }

  const why = (name: string, problem?: string) => ({
    kind: tr`“${name}” isn’t a PowerPoint deck. Save it as .pptx, then drop it here.`,
    locked: tr`“${name}” has a password, so it can’t be read.`,
    size: tr`“${name}” is too large to add.`,
    empty: tr`There are no slides in “${name}”.`,
    python: tr`Adding slides needs Python, with lxml and Pillow. Install those, then try again.`,
  })[problem ?? ""] ?? tr`“${name}” couldn’t be read, so nothing was added.`;

  async function take(files: File[], deck = "") {
    if (working || busy || !files.length) return;
    problems = [];
    const first = !rows.length;
    sending = new AbortController();
    try {
      for (const f of files.filter((f) => !/\.pdf$/i.test(f.name))) {
        if (!/\.pp[ts][xm]$/i.test(f.name)) { problems.push(why(f.name, "kind")); continue; }
        working = tr`Reading ${f.name}`;
        const said = await fetch(`/api/slides?${new URLSearchParams({ name: f.name })}`, { method: "PUT", body: f, signal: sending.signal }).then((r) => r.json()) as { deck?: Deck; problem?: string };
        if (said.deck) enter(said.deck); else problems.push(why(f.name, said.problem));
      }
      if (rows.length) { if (first) guess(); settle(); }
      for (const f of files.filter((f) => /\.pdf$/i.test(f.name))) await picture(f, deck);
    } catch (e) { if ((e as Error).name !== "AbortError") problems.push(tr`This couldn’t be added. Check that Superbooks is running, then try again.`); if (rows.length) settle(); }
    finally { working = ""; sending = undefined; }
    if (rows.length && !adding && !problems.length) go("courses/add");
  }

  /** Takes the picture of every slide out of a PDF of the deck. */
  async function picture(file: File, id: string) {
    const row = rows.find((r) => (id ? r.deck.id === id : same(r.deck.name, file.name))) ?? (rows.length === 1 && !id ? rows[0] : undefined);
    if (!row) { problems.push(tr`No deck here is called “${stem(file.name)}”. Give the PDF its deck’s name, or add it from beside the deck.`); return; }
    const { drawPages, pageWords } = await import("./pdf"), all = row.deck.slides, shown = all.filter((s) => !s.hidden), { signal } = sending!;
    working = tr`Reading ${file.name}`;
    try {
      const pages = await pageWords(file, signal), slides = pages.length === all.length ? all : pages.length === shown.length ? shown : null;
      if (!slides) { problems.push(tr`“${file.name}” has ${pages.length} pages, but the deck has ${all.length} slides, so they can’t be matched. Export the PDF from this version of the deck, one slide to a page.`); return; }
      const { is, doubts } = match(pages, slides), drawn = new Map<number, Blob>();
      if (is === "no") { problems.push(tr`“${file.name}” says something else than “${row.deck.name}”, so its pictures weren’t taken. Export the PDF from this version of the deck.`); return; }
      await drawPages(file, signal, (page, of, png) => { working = tr`Taking pictures from ${file.name}: ${page} of ${of}`; drawn.set(slides[page - 1]!.n, png); });
      if (is === "yes") { await put(row, drawn, signal); return; }
      unask(row.deck.id);
      asking = [...asking, { deck: row.deck.id, file: file.name, drawn, pairs: doubts.map((i) => ({ slide: slides[i]!, page: i + 1, src: URL.createObjectURL(drawn.get(slides[i]!.n)!) })) }];
    } catch (e) {
      if ((e as Error).name === "AbortError" || e instanceof TypeError) throw e;
      problems.push(tr`“${file.name}” couldn’t be read, so nothing was added.`);
    }
  }
  /** PDFs that may not be of their deck, until you've said. */
  let asking = $state.raw<{ deck: string; file: string; drawn: Map<number, Blob>; pairs: { slide: Deck["slides"][number]; page: number; src: string }[] }[]>([]);
  function unask(deck: string) {
    for (const a of asking) if (deck === a.deck || !deck) for (const p of a.pairs) URL.revokeObjectURL(p.src);
    asking = asking.filter((a) => deck && a.deck !== deck);
  }
  async function agree(row: Row) {
    const a = asking.find((a) => a.deck === row.deck.id);
    if (!a || working) return;
    unask(a.deck);
    problems = []; working = tr`Reading ${a.file}`; sending = new AbortController();
    try { await put(row, a.drawn, sending.signal); }
    catch (e) { if ((e as Error).name !== "AbortError") problems.push(tr`This couldn’t be added. Check that Superbooks is running, then try again.`); }
    finally { working = ""; sending = undefined; }
  }
  /** Keeps the pictures with the deck. */
  async function put({ deck: { id } }: Row, drawn: Map<number, Blob>, signal: AbortSignal) {
    const has = new Set<number>();
    try {
      for (const [n, png] of drawn) {
        const r = await fetch(`/api/slides/${id}/page/${n}`, { method: "PUT", body: png, signal });
        if (!r.ok) throw new TypeError();
        has.add(n);
      }
    } finally {
      const row = rows.find((r) => r.deck.id === id);
      if (row) {
        const slides = row.deck.slides.map((s) => (has.has(s.n) ? { ...s, page: true as const } : s)), by = new Map(slides.map((s) => [s.n, s]));
        row.deck = { ...row.deck, slides };
        row.parts = row.parts.map((p) => ({ ...p, slides: p.slides.map((s) => by.get(s.n)!) }));
      }
    }
  }

  const tick = (row: Row, slides: Deck["slides"], on: boolean) => {
    const these = new Set(slides.map((s) => s.n));
    row.touched = true;
    row.keep = on ? [...new Set([...row.keep, ...these])] : row.keep.filter((n) => !these.has(n));
  };
  async function drop(gone: Row[]) {
    for (const r of gone) unask(r.deck.id);
    rows = rows.filter((r) => !gone.includes(r));
    settle(false);
    await Promise.all(gone.map((r) => fetch(`/api/slides/${r.deck.id}`, { method: "DELETE" }).catch(() => { /* it goes in a week */ })));
    if (!rows.length && adding) location.replace("#/courses");
  }
  async function add() {
    if (busy || working || !chosen.length || !into || chosen.some((r) => !r.name.trim())) return;
    busy = true; problems = [];
    try {
      const r = await fetch("/api/slides/add", { method: "PUT", body: JSON.stringify({ ...into, decks: chosen.map((r) => ({ id: r.deck.id, name: r.name, replaces: r.replaces || null, was: course?.decks.find((c) => c.id === r.replaces)?.rev, keep: r.keep })) }) });
      if (r.status === 409) { await load(); problems = [tr`This course or these decks were changed in another tab. Look them over, then try again.`]; return; }
      if (!r.ok) throw new Error();
      const { ids } = await r.json() as { ids: string[] };
      const left = rows.filter((r) => !chosen.includes(r));
      rows = [];
      await Promise.all(left.map((r) => fetch(`/api/slides/${r.deck.id}`, { method: "DELETE" }).catch(() => { /* it goes in a week */ })));
      if (ids.length > 1) await app.loadShelf();
      location.replace(ids.length === 1 ? `#/${ids[0]}` : "#/courses");
    } catch { problems = [tr`This couldn’t be added. Check that Superbooks is running, then try again.`]; }
    finally { busy = false; }
  }
  async function load() {
    const said = await fetch("/api/slides").then((r) => r.json()) as { decks: Deck[]; courses: SlideCourse[] };
    courses = said.courses.sort((a, b) => natural(a.code, b.code));
    rows = [];
    for (const d of said.decks) enter(d);
    if (rows.length) { guess(); settle(); }
    loaded = true;
  }
  onMount(() => { void load().catch(() => { loaded = true; }); return () => { sending?.abort(); unask(""); }; });

  const files = (e: DragEvent) => !!e.dataTransfer?.types.includes("Files");
  function keys(e: KeyboardEvent) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && adding) { e.preventDefault(); void add(); return; }
    if (e.key !== "a" || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || (e.target as HTMLElement).closest("input, textarea, select, dialog, [contenteditable=true]")) return;
    e.preventDefault();
    input.click();
  }
</script>

<svelte:window onkeydown={keys}
  ondragover={(e) => { if (files(e)) { e.preventDefault(); over = true; } }}
  ondragleave={(e) => { if (!e.relatedTarget) over = false; }}
  ondrop={(e) => { if (files(e)) { e.preventDefault(); over = false; void take([...e.dataTransfer!.files]); } }} />

<div hidden>
<input type="file" accept=".pptx,.pptm,.ppsx,.pdf" multiple bind:this={input} onchange={() => { const all = [...input.files!]; input.value = ""; void take(all); }} />
<input type="file" accept=".pdf,application/pdf" bind:this={pdfs} onchange={() => { const all = [...pdfs.files!]; pdfs.value = ""; void take(all, wanting); }} />
</div>
{#if over}<div class="drop" aria-hidden="true"><span>{tr`Drop slides to add them to a course`}</span></div>{/if}

{#snippet told()}
  {#if working}<p class="importing" role="status">{working} <button type="button" class="quiet" onclick={() => sending?.abort()}>{tr`Cancel`}</button></p>{/if}
  {#if problems.length}<div class="importing" role="alert">{#each problems as p}<p>{p}</p>{/each} <button type="button" class="quiet" onclick={() => (problems = [])}>{tr`Close`}</button></div>{/if}
{/snippet}

{#if !adding}
  <p class="bring"><button class="button second" title="A" onclick={() => input.click()}>{tr`Add slides`}</button>
    {#if rows.length && !working}<span>{tr`Not added yet:`} <a href="#/courses/add">{rows.length === 1 ? stem(rows[0]!.deck.name) : tr`${rows.length} decks`}</a> <button class="quiet" onclick={() => drop(rows)}>{tr`Discard`}</button></span>{/if}</p>
  {@render told()}
{:else if !rows.length}
  {@render told()}
  {#if loaded && !working}<p class="none">{tr`Drop PowerPoint decks here, or choose them:`} <button class="button" onclick={() => input.click()}>{tr`Add slides`}</button></p>{/if}
{:else}
  <form class="decks" onsubmit={(e) => { e.preventDefault(); void add(); }}>
    <CoursePick {courses} bind:picked onchange={() => settle()} />
    {@render told()}
    {#each rows as row (row.deck.id)}
      {const again = $derived(repeated(row))}{const lacking = $derived(row.deck.slides.filter((s) => s.lacks && !s.page && row.keep.includes(s.n)).length)}
      <section aria-label={row.deck.name}>
        <div class="head">
          <input aria-label={tr`Deck name`} maxlength="200" bind:value={row.name} />
          {#if course?.decks.length}<select aria-label={tr`Where it goes`} bind:value={row.replaces} onchange={() => { row.touched = false; settle(false); }}><option value="">{tr`New deck`}</option>{#each course.decks as c (c.id)}<option value={c.id} disabled={rows.some((r) => r !== row && r.replaces === c.id)}>{tr`Replace “${c.title}”`}</option>{/each}</select>{/if}
          <button type="button" class="quiet" aria-label={tr`Discard ${row.deck.name}`} onclick={() => drop([row])}>{tr`Discard`}</button>
        </div>
        {#if row.replaces}<p>{tr`Your notes and highlights stay with the slides that are still in it.`}</p>{/if}
        {#if row.deck.slides.length > 1 && again.size === row.deck.slides.length}<p>{tr`Every slide of this deck is in another one, or in the course already.`}</p>{/if}
        {#if lacking}<p>{lacking === 1 ? tr`1 slide has a drawing that can’t be read from the deck. To see it, export the deck as a PDF and add that too.` : tr`${lacking} slides have drawings that can’t be read from the deck. To see them, export the deck as a PDF and add that too.`} <button type="button" class="quiet" onclick={() => { wanting = row.deck.id; pdfs.click(); }}>{tr`Add its PDF`}</button></p>{/if}
        {#each asking.filter((a) => a.deck === row.deck.id) as a (a.deck)}
          <div class="sure" role="group" aria-label={a.file}>
            <p>{tr`Is “${a.file}” this deck? Its words don’t settle it, so look at these.`}</p>
            {#each a.pairs as p (p.page)}<div><img src={p.src} alt={tr`Page ${p.page}`} /><p><b>{tr`Slide ${p.slide.n}`}</b> {[p.slide.title, p.slide.text].filter(Boolean).join(". ") || tr`No words`}</p></div>{/each}
            <button type="button" class="button second" disabled={!!working} onclick={() => agree(row)}>{tr`Yes, take its pictures`}</button> <button type="button" class="quiet" onclick={() => unask(a.deck)}>{tr`No`}</button>
          </div>
        {/each}
        <details open={rows.length === 1}>
          <summary>{tr`${row.keep.length} of ${row.deck.slides.length} slides`}</summary>
          {#each row.parts as part}
            {const on = $derived(part.slides.filter((s) => row.keep.includes(s.n)).length)}
            <label class="part"><input type="checkbox" checked={on === part.slides.length} indeterminate={on > 0 && on < part.slides.length} onchange={(e) => tick(row, part.slides, e.currentTarget.checked)} /> <strong>{part.title}</strong></label>
            {#each part.slides as s (s.n)}
              <label class="slide"><input type="checkbox" checked={row.keep.includes(s.n)} onchange={(e) => tick(row, [s], e.currentTarget.checked)} />
                <span class="shot">{#if s.page || s.fig}<img src="/api/slides/{row.deck.id}/{s.page ? `page/${s.n}` : `fig/${s.fig}`}" alt="" loading="lazy" />{/if}</span>
                <span class="says"><b>{s.n}</b> {s.title}{s.title && s.text ? (/[.?!:]$/.test(s.title) ? " " : ". ") : ""}<span>{s.text}</span></span>
                <span class="is">{[again.has(s.n) && tr`Repeated`, s.hidden && tr`Hidden`, s.lacks && !s.page && tr`Drawing`].filter(Boolean).join(", ")}</span>
              </label>
            {/each}
          {/each}
        </details>
      </section>
    {/each}
    <div class="end">
      <button class="button" title="⌘↵" disabled={busy || !!working || !chosen.length || !into || chosen.some((r) => !r.name.trim())}>{slides === 1 ? tr`Add 1 slide` : tr`Add ${slides} slides`}</button>
      <button type="button" class="quiet" disabled={!!working} onclick={() => input.click()}>{tr`Add another deck`}</button>
      <button type="button" class="quiet" onclick={() => drop(rows)}>{rows.length === 1 ? tr`Discard` : tr`Discard all`}</button>
    </div>
  </form>
{/if}
