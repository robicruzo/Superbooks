/** Tells whether a PDF is of a deck, by the words on its pages. */

const words = (s: string) => new Set(s.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}]{3,}/gu) ?? []);

/** "pages" and "slides" are side by side. Slides with hardly a word say nothing either way. "doubts" are the places to look at, when only you can tell. */
export function match(pages: string[], slides: { title: string; text: string }[]): { is: "yes" | "no" | "unsure"; doubts: number[] } {
  const differ: number[] = [], mute: number[] = [];
  let same = 0;
  slides.forEach((s, i) => {
    const said = words(`${s.title} ${s.text}`), there = words(pages[i] ?? "");
    if (said.size < 4 || there.size < 4) { mute.push(i); return; }
    if ([...said].filter((w) => there.has(w)).length >= said.size / 2) same++; else differ.push(i);
  });
  const all = same + differ.length;
  if (all && same >= all * 0.9) return { is: "yes", doubts: [] };
  return { is: all && same < all * 0.3 ? "no" : "unsure", doubts: [...differ, ...mute].slice(0, 3) };
}
