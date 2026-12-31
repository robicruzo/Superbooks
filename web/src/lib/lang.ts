/** The language of the app itself: its menus, buttons and messages. The books keep their own. */
import { brief as inBrief, lasting as howLong } from "../../../server/pace";
import { AMHARIC } from "./amharic";

export type Lang = "en" | "am";
/** Read once: a change in the settings loads the page again. */
export const lang: Lang = globalThis.localStorage?.getItem("lang") === "am" ? "am" : "en";
/** For dates. Undefined is the Mac's own way of writing them. */
export const locale = lang === "am" ? "am" : undefined;

/** tr`Part ${n} of ${all}` is looked up as "Part {0} of {1}". A phrase with no translation stays in English. */
export function tr(parts: TemplateStringsArray, ...values: unknown[]): string {
  const key = parts.reduce((out, p, i) => `${out}{${i - 1}}${p}`);
  return (lang === "am" && AMHARIC[key] || key).replace(/\{(\d+)\}/g, (_, i) => String(values[Number(i)]));
}
/** A word that's put into a sentence, such as "article" or "blue". */
export const word = (w: string): string => (lang === "am" && AMHARIC[w]) || w;

export const books = (n: number) => (n === 1 ? tr`1 book` : tr`${n} books`);
export const papers = (n: number) => (n === 1 ? tr`1 paper` : tr`${n} papers`);
export const documents = (n: number) => (n === 1 ? tr`1 document` : tr`${n} documents`);
export const highlights = (n: number) => (n === 1 ? tr`1 highlight` : tr`${n} highlights`);
export const words = (n: number) => (n === 1 ? tr`1 word` : tr`${n} words`);

const units = (s: string) => (lang === "am" ? s.replace("under a minute", "ከ1 ደቂቃ በታች").replace(/ h\b/, " ሰዓት").replace(/ min\b/, " ደቂቃ").replace(/ s\b/, " ሰከንድ") : s);
export const lasting = (minutes: number, rough = false) => units(howLong(minutes, rough));
export const brief = (seconds: number) => units(inBrief(seconds));
