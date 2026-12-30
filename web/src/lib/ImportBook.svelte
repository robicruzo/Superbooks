<script lang="ts">
  import { onMount } from "svelte";
  import type { Imported } from "../../../server/types";
  import { tr } from "./lang";
  import { app, go } from "./state.svelte";

  /** An EPUB, chosen, dropped on the shelf or from Calibre, until it can be looked at. Leaving the shelf doesn't stop it. */
  let { folder = "" }: { folder?: string } = $props();
  type Waiting = { id: string; name: string; state: Imported["state"]; title?: string };
  let input: HTMLInputElement;
  let working = $state.raw<{ name: string; id: string } | null>(null), slow = $state(false);
  let problem = $state(""), over = $state(false);
  let waiting = $state.raw<Waiting[]>([]);
  let sending: AbortController | undefined, here = true;

  export const choose = () => input.click();
  /** Brings in a book from Calibre. */
  export const bring = (b: { id: number; title: string }) => take([{ name: b.title, send: (signal) => fetch(`/api/calibre/${b.id}`, { method: "PUT", signal }) }]);

  const why = (name: string, problem?: string) => ({
    kind: tr`“${name}” isn’t an EPUB, or it’s damaged.`,
    locked: tr`“${name}” is copy-protected, so it can’t be added.`,
    size: tr`“${name}” is too large to add.`,
    empty: tr`There’s no text in “${name}”. Its pages may be pictures.`,
    gone: tr`Calibre lists an EPUB of “${name}”, but the file isn’t there.`,
    python: tr`Adding an EPUB needs Python, with lxml and Pillow. Install those, then try again.`,
  })[problem ?? ""] ?? tr`“${name}” couldn’t be read, so nothing was added.`;

  const look = async () => { waiting = await fetch("/api/imports").then((r) => r.json()).catch(() => []); };
  /** Waits until it's done, or has failed. */
  async function done(id: string, signal?: AbortSignal): Promise<Imported | null> {
    for (;;) {
      // Not cached: a browser holds back other requests to the same address, and one of those is Cancel's.
      const r = await fetch(`/api/imports/${id}`, { cache: "no-store", signal });
      if (r.status === 404) return null;      // cancelled
      const now = await r.json() as Imported;
      if (now.state !== "working") return now;
    }
  }
  type Coming = { name: string; send: (signal: AbortSignal) => Promise<Response> };
  const chosen = (files: File[]) => take(files.map((f): Coming => ({ name: f.name, send: (signal) => fetch(`/api/imports?${new URLSearchParams({ name: f.name })}`, { method: "PUT", body: f, signal }) })), true);
  async function take(files: Coming[], named = false) {
    if (working || !files.length) return;
    problem = "";
    for (const f of files) {
      if (named && !/\.epub$/i.test(f.name)) { problem = why(f.name, "kind"); continue; }
      working = { name: f.name, id: "" };
      const timer = setTimeout(() => (slow = true), 700);
      try {
        sending = new AbortController();
        const sent = await f.send(sending.signal).then((r) => r.json());
        if (!sent.id) { problem = why(f.name, sent.problem); continue; }
        working = { name: f.name, id: sent.id };
        const now = await done(sent.id, sending.signal);
        if (now?.state === "failed") problem = why(f.name, now.problem);
        else if (now && files.length === 1 && here) { app.into = folder; go(now.id); return; }
      } catch (e) {
        if ((e as Error).name !== "AbortError") problem = tr`This couldn’t be added. Check that Superbooks is running, then try again.`;
        else break;
      } finally { clearTimeout(timer); slow = false; working = null; }
    }
    await look();
  }
  function cancel() {
    const id = working?.id;
    sending?.abort();
    if (id) void discard(id);
  }
  async function discard(id: string) { await fetch(`/api/imports/${id}`, { method: "DELETE" }).catch(() => { /* it stays in the list */ }); await look(); }

  onMount(() => {
    void look().then(async () => {
      for (const w of waiting.filter((w) => w.state !== "ready")) {
        const now = await done(w.id).catch(() => null);
        if (!here) return;
        if (now?.state === "failed") problem = why(w.name, now.problem);
        await look();
      }
    });
    return () => { here = false; };
  });

  function keys(e: KeyboardEvent) {
    if (e.key !== "a" || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || (e.target as HTMLElement).closest("input, textarea, select, dialog, [contenteditable=true]")) return;
    e.preventDefault();
    choose();
  }
  const files = (e: DragEvent) => !!e.dataTransfer?.types.includes("Files");
</script>

<svelte:window onkeydown={keys}
  ondragover={(e) => { if (files(e)) { e.preventDefault(); over = true; } }}
  ondragleave={(e) => { if (!e.relatedTarget) over = false; }}
  ondrop={(e) => { if (files(e)) { e.preventDefault(); over = false; void chosen([...e.dataTransfer!.files]); } }} />

<input type="file" accept=".epub,application/epub+zip" multiple hidden bind:this={input} onchange={() => { const all = [...input.files!]; input.value = ""; void chosen(all); }} />
{#if over}<div class="drop" aria-hidden="true"><span>{tr`Drop an EPUB to add it`}</span></div>{/if}
{#if working && slow}
  <p class="importing" role="status">{tr`Reading ${working.name}`} <button class="quiet" onclick={cancel}>{tr`Cancel`}</button></p>
{:else if problem}
  <p class="importing" role="alert">{problem} <button class="quiet" onclick={() => (problem = "")}>{tr`Close`}</button></p>
{/if}
{#if !working && waiting.some((w) => w.state === "ready")}
  <p class="importing">{tr`Not added yet:`}
    {#each waiting.filter((w) => w.state === "ready") as w (w.id)}<span><a href="#/{w.id}">{w.title === "Untitled" ? w.name : w.title}</a> <button class="quiet" aria-label={tr`Discard ${w.title ?? w.name}`} onclick={() => discard(w.id)}>{tr`Discard`}</button></span>{/each}
  </p>
{/if}
