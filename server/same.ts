/** Whether two books seem to be the same, by their titles and authors. When in doubt they aren't, since that hides nothing from you. */
const plain = (s: string) => s.normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const names = (author: string) => author.split(/,|&|;| and /).map((n) => plain(n).split(" ").filter((w) => w.length > 2)).filter((n) => n.length);

/** The same word, or a long one that's spelled a little differently, such as Dostoevsky and Dostoyevsky. */
function near(a: string, b: string): boolean {
  if (a === b) return true;
  if (Math.min(a.length, b.length) < 6 || Math.abs(a.length - b.length) > 2) return false;
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j]! + 1, next[j - 1]! + 1, row[j - 1]! + Number(a[i - 1] !== b[j - 1]));
    row = next;
  }
  return row[b.length]! <= 2;
}
/** One has all the names of the other, or they have the same last name. */
const person = (a: string[], b: string[]) => near(a.at(-1)!, b.at(-1)!) || [[a, b], [b, a]].some(([x, y]) => x!.length > 1 && x!.every((w) => y!.some((v) => near(w, v))));

export function sameBook(a: { title: string; author: string }, b: { title: string; author: string }): boolean {
  const [x, y] = [a, b].map(({ title, author }) => {
    const [main, ...rest] = title.split(":");
    return { main: plain(main!).replace(/^(the|a|an) /, ""), sub: plain(rest.join(" ")), by: names(author) };
  });
  if (!x!.main || x!.main !== y!.main) return false;
  // A subtitle is often left out, or has the edition after it. Two that differ are two books.
  if (x!.sub && y!.sub && !x!.sub.startsWith(y!.sub) && !y!.sub.startsWith(x!.sub)) return false;
  if (!x!.by.length || !y!.by.length) return x!.sub === y!.sub;
  return x!.by.some((p) => y!.by.some((q) => person(p, q)));
}
