/** The papers that notes cite. Apart from the editor, which loads later. */
import { writable } from "svelte/store";
import { plainCite, richCite, type Paper, type Style } from "../../../server/papers";

/** The catalogue by key, once a note has needed it. */
export const known = writable<Map<string, Paper> | null>(null);
let asking: Promise<void> | null = null;
/** Reads the catalogue again, since papers may have been added or corrected. */
export const refresh = () => asking ??= fetch("/api/papers").then(async (r) => { if (r.ok) known.set(new Map((await r.json() as Paper[]).map((p) => [p.id, p]))); }).catch(() => { /* the keys show instead */ }).finally(() => { asking = null; });

/** Puts citations on the clipboard, with their italics for Word and the like. */
export async function copyCitations(papers: Paper[], style: Style) {
  const text = papers.map((p) => plainCite(p, style)).join("\n"), html = papers.length > 1 ? papers.map((p) => `<p>${richCite(p, style)}</p>`).join("") : richCite(papers[0]!, style);
  try { await navigator.clipboard.write([new ClipboardItem({ "text/plain": new Blob([text], { type: "text/plain" }), "text/html": new Blob([html], { type: "text/html" }) })]); }
  catch { await navigator.clipboard.writeText(text); }
}
