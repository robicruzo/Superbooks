<script lang="ts">
  import { untrack } from "svelte";
  import { VOICES, type Said } from "../../../server/listen";
  import { tr } from "./lang";
  import { listener } from "./listen.svelte";

  const FROM = { b: tr`British`, a: tr`American` };
  const voice = $derived(listener.voice!);
  let trouble = $state("");
  const FAILED = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`, MUTE = tr`The voice couldn’t say this.`;
  async function hear(what: string | { text: string }) { trouble = ""; if (!await listener.hear(what)) trouble = MUTE; }

  /** The last row is empty, for the next name. */
  let rows = $state<{ id: number; name: string; sounds: string }[]>([]), last = 0;
  const row = (name = "", sounds = "") => ({ id: ++last, name, sounds });
  untrack(() => { rows = [...voice.said.map(([n, s]) => row(n, s)), row()]; });
  const whole = $derived(rows.filter((r) => r.name.trim() && r.sounds.trim()).map((r): Said => [r.name.trim(), r.sounds.trim()]));
  function typed() { const end = rows.at(-1)!; if (end.name || end.sounds) rows.push(row()); }
  async function keep() {
    if (JSON.stringify(whole) === JSON.stringify(voice.said)) return;
    trouble = await listener.choose({ said: whole }) ? "" : FAILED;
  }
  async function remove(id: number) { rows = rows.filter((r) => r.id !== id); await keep(); }

  let bytes = $state<number | null>(null);
  const measure = (method: "GET" | "DELETE") => fetch("/api/voice/kept", { method }).then((r) => r.json()).then((r) => (bytes = r.bytes), () => { if (method === "DELETE") trouble = FAILED; });
  void measure("GET");
  const size = $derived(bytes === null ? "" : bytes < 1e6 ? tr`under 1 MB` : bytes < 1e9 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e9).toFixed(1)} GB`);
</script>

<fieldset class="choice">
  <legend>{tr`Voice`}</legend>
  {#each VOICES as [is, name] (is)}
    <label class="voice"><input type="radio" name="voice" value={is} checked={voice.voice === is} onchange={async () => { trouble = await listener.choose({ voice: is }) ? "" : FAILED; if (!trouble) void hear(is); }} />{name}<small>{FROM[is[0] as "a" | "b"]}</small></label>
  {/each}
  <button class="quiet" onclick={() => hear(voice.voice)}>{tr`Play a sample`}</button>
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
        {#if i < rows.length - 1}<button class="quiet" aria-label={tr`Remove ${r.name}`} onclick={() => remove(r.id)}>{tr`Remove`}</button>{/if}
      </li>
    {/each}
  </ul>
</fieldset>
{#if trouble}<p class="trouble" role="alert">{trouble}</p>{/if}
{#if bytes !== null}<p class="kept">{bytes ? tr`What’s been read is kept, so it plays at once the next time: ${size} so far.` : tr`What’s been read is kept, so it plays at once the next time. There’s nothing yet.`}
  {#if bytes}<button class="quiet" onclick={() => measure("DELETE")}>{tr`Clear it`}</button>{/if}</p>{/if}
