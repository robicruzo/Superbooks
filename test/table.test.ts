import { expect, test } from "bun:test";
import { addColumn, addRow, blankTable, cellAt, clear, copyColumn, copyRow, dropColumn, dropRow, encode, moveColumn, moveRow, readTable, writeTable } from "../server/table";

const SRC = "| a | b |\n| :-- | --: |\n| 1 | 2 |";
test("a table comes back as it was written", () => {
  expect(writeTable(readTable(SRC))).toBe(SRC);
  for (const text of ["a | b", "two\nlines", "a\\\\|b", "**b** `x|y`", "|", "ሀ|ለ"]) {
    const t = { ...blankTable(2, 2), cells: [["h", ""], [text, "z"]] };
    expect(readTable(writeTable(t)).cells).toEqual(t.cells);
  }
  expect(encode("a\\|b")).toBe("a\\|b");
  expect(writeTable(blankTable(3, 2))).toBe("|  |  |\n| --- | --- |\n|  |  |\n|  |  |");
});
test("tables other editors write are read too", () => {
  expect(readTable("a | b\n--- | ---\n1 | 2 | 3\n4").cells).toEqual([["a", "b", ""], ["1", "2", "3"], ["4", "", ""]]);
  expect(readTable("| a |\n|:-:|\n| x<br/>y |")).toEqual({ cells: [["a"], ["x\ny"]], rules: [":-:"] });
});
test("finds a cell in the source", () => {
  const [a, b] = cellAt(SRC, 1, 1)!;
  expect(SRC.slice(a, b)).toBe(" 2 ");
  expect(cellAt("| a | b |\n|---|---|\n| 1 |", 1, 1)).toBeNull();
  expect(cellAt("a | b\n--- | ---", 0, 1)).toBeNull();
});
test("rows and columns are added, moved, copied, cleared and deleted", () => {
  const t = readTable(SRC), cells = (x: { cells: string[][] } | null) => x?.cells.map((r) => r.join("")).join("/");
  expect(cells(addRow(t, 1))).toBe("ab//12");
  expect(addColumn(t, 1)).toEqual({ cells: [["a", "", "b"], ["1", "", "2"]], rules: [":--", "---", "--:"] });
  expect(cells(moveRow(t, 1, 0))).toBe("12/ab");
  expect(moveColumn(t, 0, 1)).toEqual({ cells: [["b", "a"], ["2", "1"]], rules: ["--:", ":--"] });
  expect(cells(copyRow(t, 1))).toBe("ab/12/12");
  expect(cells(copyColumn(t, 0))).toBe("aab/112");
  expect(cells(clear(t, 1, null))).toBe("ab/");
  expect(cells(clear(t, null, 0))).toBe("b/2");
  expect(cells(dropRow(t, 0))).toBe("12");
  expect(cells(dropColumn(t, 0))).toBe("b/2");
  expect(dropRow(dropRow(t, 0)!, 0)).toBeNull();
  expect(dropColumn(dropColumn(t, 0)!, 0)).toBeNull();
});
