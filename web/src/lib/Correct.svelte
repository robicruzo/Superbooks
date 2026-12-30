<script lang="ts">
  import { tick } from "svelte";
  import type { Kind } from "../../../server/types";
  import { tr } from "./lang";
  import { app, go } from "./state.svelte";

  /** Says what a paragraph is where the EPUB was misread. With the keyboard, or by right-clicking it. */
  let { id, busy, titles, undoable, change, on = $bindable() }: { id: string; busy: boolean; titles: string[]; undoable: boolean; change: (to: { block: string; kind: Kind; all: boolean } | null) => Promise<string | null>; on: boolean } = $props();
  const KINDS: [Kind, string][] = [["body", tr`Paragraph`], ["heading", tr`Heading`], ["subheading", tr`Smaller heading`], ["quote", tr`Quote`], ["verse", tr`Verse`], ["attribution", tr`Who said it`], ["list", tr`List`], ["caption", tr`Caption`], ["note", tr`Note`], ["reference", tr`Reference entry`]];
  const SHOWN = 60;

  let at = $state<string | null>(null);      // the block that's chosen
  let menu = $state.raw<{ x: number; y: number; kind: Kind; others: { at: string; text: string }[] } | null>(null);
  let all = $state(false);
  $effect(() => { on = at !== null; });

  const blocks = () => [...document.querySelectorAll<HTMLElement>("article :is(p, h1, h2, h3)[data-id]")].filter((el) => el.tagName !== "H1" || titles.includes(el.dataset.id!));
  const find = (b: string) => blocks().find((el) => el.dataset.id === b);
  $effect(() => {
    void app.book; void app.route;
    if (at === null) return;
    const b = at;
    let el: HTMLElement | undefined;
    void tick().then(() => { if (at === b && (el = find(b))) el.classList.add("chosen"); });
    return () => el?.classList.remove("chosen");
  });
  /** The keyboard is on the paragraph too, so that it's read out. */
  function choose(el: HTMLElement | undefined) {
    if (!el) return;
    at = el.dataset.id!;
    el.tabIndex = -1;
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: "nearest" });
  }
  export function begin() {
    const top = document.querySelector(".adding")!.getBoundingClientRect().bottom, all = blocks();
    choose(all.find((el) => el.getBoundingClientRect().top >= top) ?? all.at(-1));
  }
  function stop() { at = null; menu = null; (document.activeElement as HTMLElement | null)?.blur(); }

  async function open(x?: number, y?: number) {
    const block = at, el = block && find(block);
    if (!el || busy) return;
    const r = await fetch(`/api/imports/${id}/block/${block}`).catch(() => null);
    if (!r?.ok || at !== block) return;
    // Beside the paragraph if there's room, or else under its beginning.
    const box = el.getBoundingClientRect(), beside = box.right + 260 < innerWidth;
    all = false;
    menu = { x: x ?? (beside ? box.right + 16 : box.left), y: y ?? (beside ? box.top - 8 : Math.min(box.bottom + 8, innerHeight - 80)), ...await r.json() };
  }
  async function become(kind: Kind) {
    const block = at!, same = menu!.kind === kind;
    menu = null;
    if (same) { choose(find(block)); return; }
    await land(await change({ block, kind, all }), block);
  }
  export async function undo() { const was = at; await land(await change(null), was); }
  /** Stays with the paragraph, which may now be somewhere else. */
  async function land(to: string | null, block: string | null) {
    const [section, b] = to?.split("/") ?? [];
    if (section && section !== app.route[1]) go(`${id}/${to}`);
    await tick();
    const next = b ?? section ?? block;
    if (next) choose(find(next));
  }

  const typing = (e: Event) => !!(e.target as HTMLElement).closest("input, textarea, select, dialog, .menu-pop, .pop");
  function keys(e: KeyboardEvent) {
    if (typing(e)) return;
    if (e.key === "z" && (e.metaKey || e.ctrlKey) && !e.shiftKey && undoable) { e.preventDefault(); if (!busy) void undo(); return; }
    if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
    if (e.key === "c") { e.preventDefault(); if (at === null) begin(); else stop(); return; }
    if (at === null) return;
    if (e.key === "Escape") { e.preventDefault(); stop(); }
    else if (e.key === "Enter" && !(e.target as HTMLElement).closest("a, button")) { e.preventDefault(); void open(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const list = blocks(), i = list.findIndex((el) => el.dataset.id === at);
      choose(i < 0 ? undefined : list[i + (e.key === "ArrowDown" ? 1 : -1)]);
      if (i < 0) begin();
    }
  }
  function ask(e: MouseEvent) {
    const el = (e.target as HTMLElement).closest<HTMLElement>("article :is(p, h1, h2, h3)[data-id]");
    if (!el || !blocks().includes(el) || e.shiftKey || (e.target as HTMLElement).closest(".pop")) return;
    e.preventDefault();
    choose(el);
    void open(e.clientX, e.clientY);
  }
  function step(e: KeyboardEvent) {
    const items = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>("button")], i = items.indexOf(document.activeElement as HTMLElement);
    if (e.key === "Escape" || e.key === "Tab") { menu = null; choose(find(at!)); }
    else if (e.key === "ArrowDown") items[(i + 1) % items.length]!.focus();
    else if (e.key === "ArrowUp") items[(i - 1 + items.length) % items.length]!.focus();
    else if (e.key === "Home") items[0]!.focus();
    else if (e.key === "End") items.at(-1)!.focus();
    else return;
    e.preventDefault(); e.stopPropagation();
  }
  /** Within the window, with the keyboard on what the paragraph is now. It moves up when the list of others opens. */
  function place(el: HTMLElement) {
    const fit = () => { el.style.left = `${Math.max(8, Math.min(menu?.x ?? 0, innerWidth - el.offsetWidth - 8))}px`; el.style.top = `${Math.max(8, Math.min(menu?.y ?? 0, innerHeight - el.offsetHeight - 8))}px`; };
    const watch = new ResizeObserver(fit);
    watch.observe(el); fit();
    (el.querySelector<HTMLElement>("[role=menuitemradio][aria-checked=true]") ?? el.querySelector("button"))?.focus();
    return () => watch.disconnect();
  }
</script>

<svelte:window onkeydown={keys} onpointerdown={(e) => { if (menu && !(e.target as HTMLElement).closest(".menu-pop")) menu = null; else if (at !== null && !(e.target as HTMLElement).closest(".menu-pop, .chosen, .adding") && e.button === 0) at = null; }} onresize={() => (menu = null)} />
<svelte:document oncontextmenu={ask} />

{#if menu}
  <div class="menu-pop kinds" role="menu" aria-label={tr`What this is`} tabindex="-1" onkeydown={step} {@attach place}>
    {#each KINDS as [kind, name] (kind)}<button role="menuitemradio" aria-checked={menu.kind === kind} onclick={() => become(kind)}>{name}</button>{/each}
    {#if menu.others.length}
      <hr />
      <button role="menuitemcheckbox" aria-checked={all} onclick={() => (all = !all)}>{menu.others.length === 1 ? tr`And 1 other like it` : tr`And ${menu.others.length} others like it`}</button>
      {#if all}<ul>{#each menu.others.slice(0, SHOWN) as o (o.at)}<li>{o.text}</li>{/each}{#if menu.others.length > SHOWN}<li>…</li>{/if}</ul>{/if}
    {/if}
  </div>
{/if}
