<script module lang="ts">
  /** "was": what's saved of it. */
  interface Row { id: number; was: Said | null; name: string; sounds: string }
  /** What was written here and isn't saved, for when you come back. */
  let left: Row[] = [], last = 0;
</script>
<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { alike, VOICES, type Said } from "../../../server/listen";
  import { tr } from "./lang";
  import { listener } from "./listen.svelte";
  import { app } from "./state.svelte";

  const FROM = { b: tr`British`, a: tr`American` };
  const voice = $derived(listener.voice!);
  let trouble = $state("");
  const FAILED = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`, MUTE = tr`The voice couldn’t say this.`;
  async function hear(what: string | { text: string }) { trouble = ""; if (!await listener.hear(what)) trouble = MUTE; }

  /** The last row is empty, for the next name. */
  let rows = $state<Row[]>([]);
  const row = (was: Said | null = null): Row => ({ id: ++last, was, name: was?.[0] ?? "", sounds: was?.[1] ?? "" });
  const changed = (r: Row) => r.name.trim() !== (r.was?.[0] ?? "") || r.sounds.trim() !== (r.was?.[1] ?? "");
  untrack(() => {
    const said = voice.said.map((s) => left.find((r) => r.was && alike(r.was[0]) === alike(s[0])) ?? row(s));
    rows = [...said, ...left.filter((r) => !said.includes(r)), row()];
    left = [];
  });
  function typed() { const end = rows.at(-1)!; if (end.name || end.sounds) rows.push(row()); }
  /** Saves the rows that have changed, and only those. One that's half filled in waits. */
  async function keep() {
    const now = rows.filter((r) => changed(r) && !r.name.trim() === !r.sounds.trim()).map((r) => ({ r, was: r.was, to: r.name.trim() ? [r.name.trim(), r.sounds.trim()] as Said : null }));
    if (!now.length) return;
    for (const { r, to } of now) r.was = to;
    const say = now.flatMap(({ was, to }): Said[] => [...was && (!to || alike(was[0]) !== alike(to[0])) ? [[was[0], ""] as Said] : [], ...to ? [to] : []]);
    if (await listener.choose({ say })) { trouble = ""; return; }
    for (const { r, was } of now) r.was = was;
    trouble = FAILED;
  }
  async function remove(r: Row) {
    if (r.was && !await listener.choose({ say: [[r.was[0], ""]] })) { trouble = FAILED; return; }
    trouble = "";
    rows = rows.filter((x) => x.id !== r.id);
  }
  // Going back with the keys, or closing the page, doesn't end the typing first.
  onMount(() => {
    void keep();
    return () => { const mine = rows; void keep().then(() => { left = mine.filter(changed).map((r) => ({ ...r })); }); left = mine.filter(changed).map((r) => ({ ...r })); };
  });

  let bytes = $state<number | null>(null);
  const measure = (method: "GET" | "DELETE") => fetch("/api/voice/kept", { method }).then((r) => r.json()).then((r) => (bytes = r.bytes), () => { if (method === "DELETE") trouble = FAILED; });
  void measure("GET");
  const size = $derived(bytes === null ? "" : bytes < 1e6 ? tr`under 1 MB` : bytes < 1e9 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e9).toFixed(1)} GB`);
</script>

<svelte:window onpagehide={() => void keep()} />
<fieldset class="choice">
  <legend>{tr`Voice`}</legend>
  {#each VOICES as [is, name] (is)}
    <label class="voice"><input type="radio" name="voice" value={is} checked={voice.voice === is} onchange={async () => { trouble = await listener.choose({ voice: is }) ? "" : FAILED; if (!trouble) void hear(is); }} />{name}<small>{FROM[is[0] as "a" | "b"]}</small></label>
  {/each}
  <button class="quiet" onclick={() => hear(voice.voice)}>{tr`Play a sample`}</button>
</fieldset>
<fieldset class="choice">
  <legend>{tr`Color on the line being read`} <kbd>H</kbd></legend>
  {#each [[false, tr`Off`], [true, tr`On`]] as const as [is, name] (is)}<label><input type="radio" name="tint" value={is} checked={app.tint === is} onchange={() => app.setTint(is)} />{name}</label>{/each}
  <p>{tr`By sentence, on slides and full screen, it moves down line by line with the voice. The rest of the sentence stays lit.`}</p>
</fieldset>
<fieldset class="choice said">
  <legend>{tr`How words are said`}</legend>
  <p>{tr`Write a name or a word as your books do, then the way it sounds, in plain letters. It counts in every book. Accents and capitals make no difference.`}</p>
  <ul>
    {#each rows as r, i (r.id)}
      <li>
        <input type="text" aria-label={tr`Name or word`} placeholder={i ? "" : tr`Argobba`} maxlength="80" bind:value={r.name} oninput={typed} onchange={keep} />
        <input type="text" aria-label={tr`How it sounds`} placeholder={i ? "" : tr`Argo bah`} maxlength="120" bind:value={r.sounds} oninput={typed} onchange={keep} onkeydown={(e) => { if (e.key === "Enter" && r.sounds.trim()) void hear({ text: r.sounds }); }} />
        <button class="quiet" disabled={!r.sounds.trim() && !r.name.trim()} onclick={() => hear({ text: r.sounds.trim() || r.name })}>{tr`Hear it`}</button>
        {#if i < rows.length - 1}<button class="quiet" aria-label={tr`Remove ${r.name}`} onclick={() => remove(r)}>{tr`Remove`}</button>{/if}
      </li>
    {/each}
  </ul>
</fieldset>
{#if trouble}<p class="trouble" role="alert">{trouble}</p>{/if}
{#if bytes !== null}<p class="kept">{bytes ? tr`What’s been read is kept, so it plays at once the next time: ${size} so far.` : tr`What’s been read is kept, so it plays at once the next time. There’s nothing yet.`}
  {#if bytes}<button class="quiet" onclick={() => measure("DELETE")}>{tr`Clear it`}</button>{/if}</p>{/if}
