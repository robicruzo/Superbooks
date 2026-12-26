<script lang="ts">
  import { tidy } from "../../../server/entries";
  import { around, blank, type Word } from "../../../server/words";
  import { app } from "./state.svelte";
  import { read, ROLES, type Role, type Table } from "./table";

  const LABELS: Record<Role, string> = { word: "Word", def: "Meaning", sentence: "Sentence", from: "Book" };
  let table = $state.raw<Table | null>(null);
  let pick = $state<Record<Role, number>>({ word: -1, def: -1, sentence: -1, from: -1 });
  let problem = $state(""), sent = $state<number | null>(null);
  let result = $state.raw<Word[] | null>(null);

  async function open(file: File | undefined) {
    table = null; problem = ""; result = null;
    if (!file) return;
    if (/\.(apkg|colpkg)$/i.test(file.name)) { problem = "That’s an Anki package. In Anki, choose File, Export, then “Notes in Plain Text (.txt)”, and import that file."; return; }
    const text = await file.text();
    if (text.includes("\0")) { problem = "This isn’t a text file. Export your list as CSV, or from Anki as “Notes in Plain Text (.txt)”."; return; }
    const t = read(text);
    if (!t.rows.length) { problem = "There are no rows in this file."; return; }
    pick = { word: t.guess.word ?? 0, def: t.guess.def ?? -1, sentence: t.guess.sentence ?? -1, from: t.guess.from ?? -1 };
    table = t;
  }

  const key = (w: string) => w.trim().toLowerCase().replace(/’/g, "'");
  const plan = $derived.by(() => {
    if (!table) return null;
    const mine = new Set(app.words!.map((w) => key(w.word)));
    const add = new Map<string, Word>();
    let had = 0, twice = 0, start = Date.now() - table.rows.length;
    for (const row of table.rows) {
      const cell = (r: Role) => row[pick[r]]?.replace(/\s+/g, " ").trim() ?? "";
      const word = cell("word");
      if (!word || word.length > 200 || /^vocab(ulary)?$/i.test(word) && /^(definition|meaning)$/i.test(cell("def"))) continue;
      if (mine.has(key(word))) { had++; continue; }
      const before = add.get(key(word)), m = tidy(word, pick.def < 0 ? "" : row[pick.def] ?? "");
      if (before) { twice++; if (before.def || !m.def) continue; }
      const own = cell("sentence");
      add.set(key(word), { ...blank(word), def: m.def, pos: m.pos, say: m.say, sentence: own || (m.eg && around(m.eg, word) ? m.eg : ""), from: cell("from"), created: start++ });
    }
    const list = [...add.values()];
    return { list, had, twice, bare: list.filter((w) => !w.def).length };
  });

  async function send() {
    const list = plan!.list, out: Word[] = [];
    sent = 0; problem = "";
    try {
      for (let i = 0; i < list.length; i += 50) {
        const r = await fetch("/api/words", { method: "PUT", body: JSON.stringify(list.slice(i, i + 50)) });
        if (!r.ok) throw new Error();
        out.push(...await r.json());
        sent = out.length;
      }
      result = out;
    } catch { problem = `Superbooks stopped answering after ${out.length} words. Import the file again to add the rest.`; }
    table = null; sent = null;
    await app.loadWords().catch(() => {});
  }
  const count = (n: number) => `${n} ${n === 1 ? "word" : "words"}`;
  const without = $derived(result?.filter((w) => !w.def.trim()) ?? []);
</script>

{#if problem}<p role="alert">{problem}</p>{/if}
{#if result}
  <p role="status">Added {count(result.length)}. They come in five a day.</p>
  {#if without.length}<p>{without.length === 1 ? "This one has" : `These ${without.length} have`} no meaning in your list or your Mac’s dictionary: {without.slice(0, 30).map((w) => w.word).join(", ")}{without.length > 30 ? "…" : ""}. Until you write one, {without.length === 1 ? "it stays" : "they stay"} out of the flashcards.</p>{/if}
  <a class="button" href="#/vocab">See your words</a>
{:else if sent !== null}
  <p role="status">Adding words: {sent} of {plan?.list.length}</p>
{:else}
  <p>Choose a CSV file, or notes exported from Anki as <strong>Notes in Plain Text (.txt)</strong>. Your Anki deck stays as it is.</p>
  <input type="file" aria-label="File to import" accept=".txt,.csv,.tsv,.apkg,.colpkg,text/plain,text/csv" onchange={(e) => open(e.currentTarget.files?.[0])} />
  {#if table && plan}
    <div class="match">
      {#each ROLES as r}
        <label>{LABELS[r]} <select bind:value={pick[r]}>{#if r !== "word"}<option value={-1}>None</option>{/if}{#each table.names as n, i}<option value={i}>{n}</option>{/each}</select></label>
      {/each}
    </div>
    <ul class="words">
      {#each plan.list.slice(0, 5) as w (w.id)}
        <li><div class="head"><strong>{w.word}</strong> <span>{w.say}</span></div><p>{#if w.pos}<em>{w.pos}</em>{" "}{/if}{w.def || "No meaning in the file"}</p>{#if w.sentence}<blockquote>{w.sentence}{#if w.from}<cite>{w.from}</cite>{/if}</blockquote>{/if}</li>
      {/each}
    </ul>
    <p>{[plan.list.length > 5 && `The first 5 of ${count(plan.list.length)}.`, plan.had && `${count(plan.had)} already in your vocab, left as ${plan.had === 1 ? "it is" : "they are"}.`, plan.twice && `${plan.twice} repeated in the file, added once.`, plan.bare && `${plan.bare} without a meaning, to look up in your Mac’s dictionary.`].filter(Boolean).join(" ")}</p>
    <button class="button" disabled={!plan.list.length} onclick={send}>{plan.list.length ? `Add ${count(plan.list.length)}` : "Nothing new to add"}</button>
  {/if}
{/if}
