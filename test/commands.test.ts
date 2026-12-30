import { expect, test } from "bun:test";
import { CompletionContext } from "@codemirror/autocomplete";
import { EditorState } from "@codemirror/state";
import { relink } from "../server/notes";
import { CALLOUT, commands, tone, turn } from "../web/src/lib/commands";

/** What a note becomes when "/x" is chosen in it, with | for the cursor. */
function choose(note: string, mark: string) {
  const from = note.indexOf("/x"), state = EditorState.create({ doc: note }), next = state.update(turn(state, from, from + 2, mark)).state;
  const text = next.doc.toString(), head = next.selection.main.head;
  return `${text.slice(0, head)}|${text.slice(head)}`;
}

test("a command changes the kind of line it's on", () => {
  expect(choose("/x", "# ")).toBe("# |");
  expect(choose("Some words /x", "> ")).toBe("> Some words |");
  expect(choose("Some /x words", "- ")).toBe("- Some | words");
  expect(choose("- old /x", "- [ ] ")).toBe("- [ ] old |");
  expect(choose("- [x] old /x", "# ")).toBe("# old |");
  expect(choose("    - /x", "1. ")).toBe("    1. |");
  expect(choose("> /x", "- ")).toBe("> - |");
  expect(choose("2025 was /x", "- ")).toBe("- 2025 was |");
});

test("a numbered list goes on from the line above", () => {
  expect(choose("1. a\n/x", "1. ")).toBe("1. a\n2. |");
  expect(choose("2025. A year\n/x", "1. ")).toBe("2025. A year\n1. |");
});

test("quotes and callouts keep apart from what's around them", () => {
  expect(choose("/x\nafter", "> ")).toBe("> |\n\nafter");
  expect(choose("> before\n/x", "> [!note]\n> ")).toBe("> before\n\n> [!note]\n> |");
  expect(choose("Mind this /x", "> [!note]\n> ")).toBe("> [!note]\n> Mind this |");
});

test("the menu is narrowed by what's typed", () => {
  const list = (note: string, make = true) => commands(() => false, make ? async () => null : undefined)(new CompletionContext(EditorState.create({ doc: note }), note.length, false))?.options.map((o) => o.label);
  expect(list("/")).toHaveLength(13);
  expect(list("/to-d")).toEqual(["To-do list"]);
  expect(list("/list")).toEqual(["To-do list", "Bulleted list", "Numbered list"]);
  expect(list("/callout")).toEqual(["Note", "Important", "Question"]);
  expect(list("/page")).toEqual(["New note"]);
  expect(list("/page", false)).toBeUndefined();
  expect(list("> /quo")).toBeUndefined();
  expect(list("and/or")).toBeUndefined();
});

test("callouts are read as Obsidian and GitHub write them", () => {
  expect(CALLOUT.exec("> [!WARNING] Careful")?.slice(0, 2)).toEqual(["> [!WARNING] ", "WARNING"]);
  expect(CALLOUT.exec("> [!faq]- Folded")?.[1]).toBe("faq");
  expect(CALLOUT.exec("> [link](x)")).toBeNull();
  expect(["WARNING", "faq", "tip"].map(tone)).toEqual(["important", "question", "note"]);
});

test("a link that has a note's name for its words follows its new name", () => {
  expect(relink("[Untitled](#/notes/a/Untitled) and [that](#/notes/a/Untitled)", "note", "a/Untitled", "a/On [x] $&")).toBe("[On \\[x\\] $&](#/notes/a/On%20%5Bx%5D%20%24%26) and [that](#/notes/a/On%20%5Bx%5D%20%24%26)");
});
