/**
 * A window can show two things side by side. Each half is a whole page of its own in a frame, and the window around them has the strip.
 * This is what the three of them share, since only one half can time what you read, or read aloud.
 */
import type { Clock } from "./clock";

export type Side = "left" | "right";
/** What the window can ask of a half. */
export interface Page {
  /** Where it is, to open it again there. */
  path(): string;
  go(path: string): void;
  /** Saves what's waiting. False if it couldn't be. */
  settle(): Promise<boolean>;
  /** Notes where you are for the last time. */
  leave(): void;
  /** What's being read aloud in it, or "". */
  heard(): string;
  /** Goes on reading that aloud. */
  hear(what: string): void;
  /** Something was saved in the other half. */
  look(): void;
}
/** What a half can ask of the window. Only text goes from one to the other: lists made in another frame aren't quite lists here. */
export interface Around {
  readonly on: boolean;
  /** The tab that a half shows. */
  tab(side: Side): string;
  /** Opens something in the other half, or makes the halves. */
  beside(path: string, from: Side | ""): void;
  /** Goes to a tab, in the half that has it. */
  pick(id: string): void;
  moved(side: Side, hash: string): void;
  activate(side: Side): void;
}
export interface Shared { split?: Around; left?: Page; right?: Page; clock?: Clock; voice?: { hush(): void }; /** A paper that's being added by hand, as text. */ paper?: string }

function side(): Side | "" {
  try {
    const s = new URLSearchParams(location.search).get("half");
    return parent !== window && parent.location.origin === location.origin && (s === "left" || s === "right") ? s : "";
  } catch { return ""; }
}
/** Which half this page is, or "" for a window of its own. */
export const half = side();
const around = (half ? parent : globalThis) as { superbooks?: Shared };
export const shared: Shared = around.superbooks ??= {};
export const other = (s: Side): Side => (s === "left" ? "right" : "left");
/** The right half shows a book that the left one has too. The place in it is the left one's. */
export const guest = (tab: string) => half === "right" && !!tab && shared.split?.tab("left") === tab;
