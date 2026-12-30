import { expect, test } from "bun:test";
import { markdown, markdownLanguage } from "@codemirror/lang-markdown";
import { EditorState } from "@codemirror/state";
import { enter } from "../web/src/lib/markdown";

/** What Enter makes of a note, with | for the cursor. */
function press(note: string) {
  const at = note.indexOf("|");
  let state = EditorState.create({ doc: note.replace("|", ""), selection: { anchor: at }, extensions: [markdown({ base: markdownLanguage })] });
  if (!enter({ state, dispatch: (next) => { state = next.state; } })) return "left to the editor";
  const text = state.doc.toString(), head = state.selection.main.head;
  return `${text.slice(0, head)}|${text.slice(head)}`;
}

test("Enter keeps an empty first item, and begins the next", () => {
  expect(press("1.|")).toBe("1. \n2. |");
  expect(press("1. |")).toBe("1. \n2. |");
  expect(press("4) |")).toBe("4) \n5) |");
  expect(press("- |")).toBe("- \n- |");
  expect(press("- [ ] |")).toBe("- [ ] \n- [ ] |");
  expect(press("Some words\n\n1. |\n\nMore")).toBe("Some words\n\n1. \n2. |\n\nMore");
  expect(press("> 1. |")).toBe("> 1. \n> 2. |");
  expect(press("> - |")).toBe("> - \n> - |");
  expect(press("1. |\n2. b")).toBe("1. \n2. |\n3. b");
});

test("Enter goes on with a list, and ends it on an empty item", () => {
  expect(press("1. a|")).toBe("1. a\n2. |");
  expect(press("1. a\n2. |")).toBe("1. a\n|");
  expect(press("1. \n2. |")).toBe("1. \n|");
  expect(press("- a\n  - |")).toBe("- a\n- |");
});

test("a year alone on a line isn't a list", () => {
  expect(press("2025.|")).toBe("2025.\n|");
});
