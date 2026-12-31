import { expect, test } from "bun:test";
import { CompletionContext } from "@codemirror/autocomplete";
import { history, undo } from "@codemirror/commands";
import { markdown, markdownLanguage } from "@codemirror/lang-markdown";
import { EditorState } from "@codemirror/state";
import { relink } from "../server/notes";
import { CALLOUT, commands, making, type NewNote, tone, turn } from "../web/src/lib/commands";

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
  expect(choose("> - one\n>   - two /x", "1. ")).toBe("> - one\n>   1. two |");
  expect(choose("- > abc /x", "1. ")).toBe("- > 1. abc |");
  expect(choose("- > - abc /x", "# ")).toBe("- > # abc |");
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
  const list = (note: string, make = true) => commands(() => false, make ? async () => null : undefined)(new CompletionContext(EditorState.create({ doc: note, extensions: [markdown({ base: markdownLanguage })] }), note.length, false))?.options.map((o) => o.label);
  expect(list("/")).toHaveLength(13);
  expect(list("/to-d")).toEqual(["To-do list"]);
  expect(list("/list")).toEqual(["To-do list", "Bulleted list", "Numbered list"]);
  expect(list("/callout")).toEqual(["Note", "Important", "Question"]);
  expect(list("/page")).toEqual(["New note"]);
  expect(list("/page", false)).toBeUndefined();
  expect(list("> /quo")).toBeUndefined();
  for (const quoted of ["- > abc /quo", "> - /quo", "> first\nmore /quo"]) expect(list(quoted)).toBeUndefined();
  expect(list("> over\n\n/quo")).toEqual(["Quote"]);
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

/** Chooses New note, and lets something happen before it's made. */
async function newNote(note: string, meanwhile: (view: any) => void, made = true) {
  let answer!: (ok: boolean) => void, opened = false;
  const make: NewNote = (wanted) => new Promise((done) => { answer = (ok) => done(ok && wanted() ? { name: "Untitled", to: "#/notes/Untitled", open: () => { opened = true; } } : null); });
  const view: any = { dom: { isConnected: true }, state: EditorState.create({ doc: note, selection: { anchor: note.length }, extensions: [making, history()] }) };
  view.dispatch = (t: any) => { view.state = (t.startState ? t : view.state.update(t)).state; };
  const { from, options } = commands(() => false, make)(new CompletionContext(view.state, note.length, false))!;
  (options[0]!.apply as any)(view, options[0], from, note.length);
  meanwhile(view);
  answer(made);
  await Bun.sleep(1);
  return { view, opened, text: () => view.state.doc.toString() };
}
const LINKED = "[Untitled](#/notes/Untitled)";

test("a new note's link goes where it was asked for, whatever was typed meanwhile", async () => {
  const before = await newNote("first\nlast /new", (v) => v.dispatch({ changes: { from: 0, insert: "More. " } }));
  expect([before.text(), before.opened]).toEqual([`More. first\nlast ${LINKED}`, true]);
  expect((await newNote("last /new", (v) => v.dispatch({ changes: { from: 9, insert: " and on" } }))).text()).toBe(`last ${LINKED} and on`);
  const once = await newNote("last /new", () => {});
  undo(once.view);
  expect(once.text()).toBe("last /new");
});

test("a new note that's undone, left or can't be made changes nothing", async () => {
  const undone = await newNote("last /new", (v) => v.dispatch({ changes: { from: 5, to: 9 } }));
  expect([undone.text(), undone.opened]).toEqual(["last ", false]);
  const left = await newNote("last /new", (v) => { v.dom.isConnected = false; });
  expect([left.text(), left.opened]).toEqual(["last /new", false]);
  const failed = await newNote("last /new", (v) => v.dispatch({ changes: { from: 0, insert: "At " } }), false);
  expect([failed.text(), failed.opened]).toEqual(["At last /new", false]);
});

test("renaming leaves code as it's written", () => {
  const old = "[Old](#/notes/Old)", now = "[New](#/notes/New)";
  expect(relink(`${old} \`${old}\` ${old}\n> ~~~\n> ${old}\n> ~~~\n- ~~~\n  ${old}\n- ${old}`, "note", "Old", "New")).toBe(`${now} \`${old}\` ${now}\n> ~~~\n> ${old}\n> ~~~\n- ~~~\n  ${old}\n- ${now}`);
  expect(relink("[a [b]](#/notes/Old) [`Old`](#/notes/Old)", "note", "Old", "New")).toBe("[a [b]](#/notes/New) [`Old`](#/notes/New)");
});

test("two new notes at once each get their own link", async () => {
  const answers: (() => void)[] = [];
  const make: NewNote = (wanted) => new Promise((done) => { const name = `N${answers.length + 1}`; answers.push(() => done(wanted() ? { name, to: `#/notes/${name}`, open: () => {} } : null)); });
  for (const first of [0, 1]) {
    answers.length = 0;
    const view: any = { dom: { isConnected: true }, state: EditorState.create({ doc: "/new", selection: { anchor: 4 }, extensions: [making, history()] }) };
    view.dispatch = (t: any) => { view.state = view.state.update(t).state; };
    const choose = () => { const end = view.state.doc.length, { from, options } = commands(() => false, make)(new CompletionContext(view.state, end, false))!; (options[0]!.apply as any)(view, options[0], from, end); };
    choose(); view.dispatch({ changes: { from: 4, insert: " then /new" } }); choose();
    for (const n of [first, 1 - first]) { answers[n]!(); await Bun.sleep(1); }
    expect(view.state.doc.toString()).toBe("[N1](#/notes/N1) then [N2](#/notes/N2)");
  }
});

test("code ends with as many backticks as it began with", () => {
  const old = "[Old](#/notes/Old)", now = "[New](#/notes/New)";
  for (const code of [`\`\`a \` ${old}\`\``, `\`${old} \`\` b\``, `\`\`\` \`\`${old}\`\` \`\`\``]) expect(relink(`${old} ${code} ${old}`, "note", "Old", "New")).toBe(`${now} ${code} ${now}`);
  expect(relink(`\\\`${old}\\\` and \`\`open ${old}`, "note", "Old", "New")).toBe(`\\\`${now}\\\` and \`\`open ${now}`);
});
