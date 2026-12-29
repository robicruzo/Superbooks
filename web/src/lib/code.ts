/** Colors for the code in notes, in the classes that the programming books use. */
const WORDS: Record<string, string> = {
  go: "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var nil true false iota",
  python: "and as assert async await break case class continue def del elif else except finally for from global if import in is lambda match nonlocal not or pass raise return try while with yield None True False self",
  js: "as async await break case catch class const continue debugger default delete do else enum export extends finally for from function get if implements import in instanceof interface keyof let new null of private protected public readonly return satisfies set static super switch this throw true false try type typeof undefined var void while yield",
  rust: "as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while",
  c: "abstract auto bool boolean break byte case catch char class const constexpr continue default delete do double else enum explicit export extends extern false final finally float for friend goto if implements import inline int interface long namespace new nullptr null operator override package private protected public return short signed sizeof static struct super switch template this throw throws true try typedef typename union unsigned using var virtual void volatile while",
  ocaml: "and as assert begin class constraint do done downto else end exception external false for fun function functor if in include inherit initializer lazy let match method module mutable new nonrec object of open or private rec sig struct then to true try type val virtual when while with",
  gleam: "as assert auto case const echo else fn if import let opaque panic pub test todo type use",
  nim: "addr and as asm bind block break case cast concept const continue converter defer discard distinct div do elif else end enum except export finally for from func if import in include interface is isnot iterator let macro method mixin mod nil not notin object of or out proc ptr raise ref return shl shr static template try tuple type using var when while xor yield true false result",
  elixir: "after alias and case catch cond def defmodule defp defstruct do else end false fn for if import in nil not or quote raise receive require rescue true try unless use when with",
  r: "break else FALSE for function if in Inf NA NaN next NULL repeat return TRUE while library",
  sql: "add all alter and as asc between by case create cross default delete desc distinct drop else end exists foreign from full group having in index inner insert into is join key left like limit not null offset on or order outer primary references right select set table then union unique update using values view when where with",
  sh: "case do done elif else esac export fi for function if in local return set then until while",
  swift: "actor as associatedtype async await break case catch class continue default defer do else enum extension false fileprivate for func guard if import in init inout internal is let nil open override private protocol public return self Self static struct super switch throw throws true try typealias var weak where while",
  json: "true false null", yaml: "true false null", toml: "true false", typst: "and as auto break context continue else false for if import in include let none not or return set show true while",
};
const ALSO: Record<string, string> = {
  golang: "go", py: "python", python3: "python", javascript: "js", typescript: "js", ts: "js", jsx: "js", tsx: "js", svelte: "js", rs: "rust", h: "c", cpp: "c", "c++": "c", cc: "c", java: "c", "c#": "c", cs: "c", kotlin: "c",
  ml: "ocaml", ex: "elixir", exs: "elixir", bash: "sh", zsh: "sh", shell: "sh", console: "sh", fish: "sh", postgres: "sql", postgresql: "sql", sqlite: "sql", yml: "yaml", jsonc: "json", typ: "typst",
};
const HASH = new Set(["python", "nim", "elixir", "r", "sh", "yaml", "toml"]);
const made = new Map<string, RegExp>();

function rules(lang: string): RegExp {
  let re = made.get(lang);
  if (re) return re;
  const comment = HASH.has(lang) ? "(?<![^\\s])#.*" : lang === "ocaml" ? "\\(\\*[\\s\\S]*?(?:\\*\\)|$)" : lang === "sql" ? "--.*|/\\*[\\s\\S]*?(?:\\*/|$)" : "//.*|/\\*[\\s\\S]*?(?:\\*/|$)";
  const quoted = '"(?:\\\\[\\s\\S]|[^"\\\\\\n])*"?';
  // One quote mark starts a lifetime in Rust and a type variable in OCaml, unless it's closed right away.
  const single = lang === "rust" || lang === "ocaml" ? "'(?:\\\\[^']+|[^'\\\\])'" : "'(?:\\\\[\\s\\S]|[^'\\\\\\n])*'?";
  const text = [...(lang === "python" ? ['"""[\\s\\S]*?(?:"""|$)', "'''[\\s\\S]*?(?:'''|$)"] : []), ...(lang === "js" || lang === "go" ? ["`(?:\\\\[\\s\\S]|[^`\\\\])*`?"] : []), quoted, single].join("|");
  re = new RegExp([`(?<co>${comment})`, `(?<st>${text})`, "(?<dv>(?<![\\w.])(?:0[xXbBoO][\\da-fA-F_]+|\\d[\\d_]*(?:\\.\\d+)?(?:[eE][+-]?\\d+)?))",
    `(?<kw>(?<![\\w$])(?:${WORDS[lang]!.split(" ").join("|")})(?![\\w$]))`, "(?<dt>(?<!\\w)[A-Z]\\w*)", "(?<fu>(?<!\\w)[a-z_]\\w*(?=\\())", "(?<x>[\\w$]+)"].join("|"), lang === "sql" ? "gi" : "g");
  made.set(lang, re);
  return re;
}

/** The parts of the code to color: from, to, class. A language it doesn't know stays plain. */
export function colors(code: string, language: string): [number, number, string][] {
  const name = language.toLowerCase(), lang = ALSO[name] ?? name, out: [number, number, string][] = [];
  if (!Object.hasOwn(WORDS, lang)) return out;
  for (const m of code.matchAll(rules(lang))) {
    const kind = Object.keys(m.groups!).find((k) => m.groups![k] !== undefined)!;
    if (kind !== "x" && !(kind === "dt" && lang === "sql")) out.push([m.index, m.index + m[0].length, `k-${kind}`]);
  }
  return out;
}
