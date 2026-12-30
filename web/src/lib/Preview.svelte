<script lang="ts">
  import { untrack } from "svelte";
  import type { Imported, Kind } from "../../../server/types";
  import Correct from "./Correct.svelte";
  import { lang, tr } from "./lang";
  import { app, folderPath } from "./state.svelte";

  /** Over a book that isn't on the shelf yet: what it's called, where it goes, and what to look at first. */
  let { height = $bindable() }: { height: number } = $props();
  const id = untrack(() => app.book!.id);
  let info = $state.raw<Imported | null>(null);
  let title = $state(""), author = $state(""), folder = $state(untrack(() => app.into));
  let busy = $state(false), slow = $state(false), problem = $state(""), leaving = $state(false);
  let correct = $state<Correct>(), correcting = $state(false);

  $effect(() => {
    void fetch(`/api/imports/${id}`).then(async (r) => { if (r.ok) { info = await r.json(); title = info!.title ?? ""; author = info!.author ?? ""; } });
    void fetch("/api/folders").then(async (r) => { if (r.ok) { app.folders = await r.json(); if (!app.folders.includes(folder)) folder = ""; } });
  });
  const LOOK: Record<string, string> = { note: tr`Note`, table: tr`Table`, picture: tr`Caption`, list: tr`List`, verse: tr`Verse`, quote: tr`Quote` };
  const home = () => location.replace(app.into ? folderPath(app.into) : "#/");

  async function add() {
    if (busy || !title.trim()) return;
    busy = true; problem = "";
    try {
      const r = await fetch(`/api/imports/${id}/add`, { method: "PUT", body: JSON.stringify({ title, author, folder }) });
      if (!r.ok) throw new Error();
      app.into = "";
      location.replace(`#/${(await r.json()).id}`);
    } catch { problem = tr`This couldn’t be added. Check that Superbooks is running, then try again.`; busy = false; }
  }
  async function cancel() {
    if (info?.steps && !leaving) { leaving = true; return; }
    await fetch(`/api/imports/${id}`, { method: "DELETE" }).catch(() => { /* it can be discarded from the shelf */ });
    home();
  }
  /** Changes a paragraph, or takes back the last change. Returns where that paragraph is now. */
  async function change(body: { block: string; kind: Kind; all: boolean } | null): Promise<string | null> {
    if (busy) return null;
    busy = true; problem = "";
    const timer = setTimeout(() => (slow = true), 500);
    try {
      const r = await fetch(`/api/imports/${id}/${body ? "fix" : "undo"}`, { method: "PUT", body: JSON.stringify(body ?? {}) });
      if (!r.ok) throw new Error();
      const done = await r.json() as { at: string | null; now: Imported };
      await app.reopen(id);
      info = done.now;
      return done.at;
    } catch { problem = tr`This couldn’t be changed. Everything is as it was.`; return null; }
    finally { clearTimeout(timer); busy = slow = false; }
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); void add(); }
    else if (e.key === "Escape" && leaving) { e.preventDefault(); leaving = false; }
  }
</script>

<svelte:window onkeydown={keys} />
<section class="adding" aria-label={tr`Add this book`} bind:offsetHeight={height}>
  <form onsubmit={(e) => { e.preventDefault(); void add(); }}>
    <input class="name" aria-label={tr`Title`} placeholder={tr`Title`} maxlength="300" bind:value={title} />
    <input aria-label={tr`Author`} placeholder={tr`Author`} maxlength="300" bind:value={author} />
    <select aria-label={tr`Folder`} bind:value={folder}><option value="">{tr`No folder`}</option>{#each app.folders as f (f)}<option value={f}>{f.split("/").join(" / ")}</option>{/each}</select>
    <button class="button" disabled={busy || !title.trim() || !info} title="⌘↵">{tr`Add to library`}</button>
    {#if leaving}<span>{tr`Your corrections will be lost.`}</span><button type="button" class="quiet" onclick={cancel}>{tr`Discard`}</button><button type="button" class="quiet" onclick={() => (leaving = false)}>{tr`Keep`}</button>
    {:else}<button type="button" class="quiet" onclick={cancel}>{tr`Cancel`}</button>{/if}
  </form>
  {#if info?.twin}<p>{info.twin.same ? tr`This EPUB is already in your library:` : tr`You may already have this book:`} <a href="#/{info.twin.id}">{info.twin.title.split(":")[0]}</a>{lang === "am" ? "።" : "."} {tr`Adding it makes a second copy.`}</p>{/if}
  {#if info?.text && !info.text.same}<p>{info.text.missing ? tr`Some words didn’t come through: ${info.text.missing}.` : tr`The order of the text may differ from the EPUB’s.`}</p>{/if}
  {#if info?.lost}<p>{info.lost === 1 ? tr`1 picture couldn’t be read.` : tr`${info.lost} pictures couldn’t be read.`}</p>{/if}
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="look">
    {#if correcting}<span><kbd>↑</kbd> <kbd>↓</kbd> {tr`choose a paragraph`}, <kbd>↵</kbd> {tr`change it`}, <kbd>Esc</kbd> {tr`stop`}</span>
    {:else if info?.look?.length}<span>{tr`Worth a look:`} {#each info.look as [name, at], i (name)}{i ? ", " : ""}<a href="#/{id}/{at}">{LOOK[name]}</a>{/each}</span>{/if}
    <span class="fix" role="status">{slow ? tr`Changing…` : ""}</span>
    {#if info?.steps}<button class="quiet" disabled={busy} onclick={() => correct?.undo()}>{tr`Undo`} <kbd>⌘Z</kbd></button>{/if}
    {#if !correcting}<button class="quiet" onclick={() => correct?.begin()}>{tr`Correct a paragraph`} <kbd>C</kbd></button>{/if}
  </div>
</section>
<Correct bind:this={correct} bind:on={correcting} {id} {busy} titles={info?.titles ?? []} undoable={!!info?.steps} {change} />
