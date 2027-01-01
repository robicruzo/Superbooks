import { untrack } from "svelte";

/** The page a list is at. Another search, choice or order, which "listed" names, starts again from the first. On the way back in the browser it's the page you left. */
export function paged(listed: () => string) {
  const kept = (list: string): number => (history.state?.page && history.state.listed === list ? history.state.page : 1);
  let before = untrack(listed), page = $state(kept(before));
  $effect.pre(() => { const now = listed(); if (now !== before) { before = now; page = kept(now); } });
  $effect(() => {
    const list = listed(), was = history.state;
    if ((page > 1 || was?.page) && (page !== was?.page || list !== was?.listed)) history.replaceState({ ...was, page, listed: list }, "");
  });
  return { get page() { return page; }, set page(to: number) { page = to; } };
}
