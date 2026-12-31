/** What a half of a window tells the window around it, and does for it. */
import { half, shared } from "./half";
import { listener } from "./listen.svelte";
import { app } from "./state.svelte";
import { tabs } from "./tabs.svelte";

if (half) {
  const me = half;
  shared[me] = {
    path: () => tabs.path(), go: (path) => tabs.arrive(path), settle: () => app.settle(), leave: () => tabs.leave(),
    heard: () => listener.now(), hear: (what) => void listener.take(what), look: () => { setTimeout(() => dispatchEvent(new Event("stale"))); },
  };
  const tell = () => shared.split?.moved(me, location.hash || "#/");
  addEventListener("hashchange", tell);
  tell();
  for (const e of ["pointerdown", "focus"]) addEventListener(e, () => shared.split?.activate(me), true);
  addEventListener("pagehide", () => { listener.pause(); if (shared.voice === listener) shared.voice = undefined; });
}
