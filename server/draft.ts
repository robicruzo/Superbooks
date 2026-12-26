/** An article before it's kept. Used by the server and the page alike. */
import type { Run, TableBlock, TextBlock } from "./types";

export type Line = Pick<TextBlock, "t" | "r" | "mk" | "in"> | Pick<TableBlock, "t" | "rows">;
export interface Draft { url: string; title: string; author: string; site: string; /** "2026-12-24", or empty. */ date: string; blocks: Line[] }

const isRun = (r: any) => Array.isArray(r) && r.length === 2 && typeof r[0] === "string" && typeof r[1] === "string"
  && r[1].split(" ").every((m: string) => ["", "i", "b", "sup"].includes(m) || /^out:https?:\/\/[^\s"<>]+$/.test(m));
const isRuns = (r: any) => Array.isArray(r) && r.every(isRun);

export function validDraft(d: any): d is Draft {
  return d && ["url", "title", "author", "site", "date"].every((k) => typeof d[k] === "string" && d[k].length < 4000) && !!d.title.trim()
    && (!d.url || /^https?:\/\//.test(d.url)) && (!d.date || /^\d{4}-\d\d-\d\d$/.test(d.date))
    && Array.isArray(d.blocks) && d.blocks.length > 0 && d.blocks.length < 5000
    && d.blocks.every((b: any) => (b?.t === "table" ? Array.isArray(b.rows) && b.rows.every((r: any) => Array.isArray(r) && r.every(isRuns))
      : ["p", "h2", "h3"].includes(b?.t) && isRuns(b.r) && (b.mk === undefined || typeof b.mk === "string" && b.mk.length < 8) && (b.in === undefined || Number.isInteger(b.in) && b.in >= 0 && b.in < 9)));
}

export const lineText = (b: Line) => (b.t === "table" ? b.rows.map((r) => r.map((c) => c.map(([t]) => t).join("")).join(" ")).join(" ") : (b.r as Run[]).map(([t]) => t).join(""));
export const countWords = (blocks: Line[]) => blocks.reduce((n, b) => n + (lineText(b).match(/\S+/g)?.length ?? 0), 0);
