import { expect, test } from "bun:test";
import { withAnswer } from "../web/src/lib/recall";

test("puts an answer under its section, without disturbing other notes", () => {
  expect(withAnswer("", "### One", " It was about x. ")).toBe("### One\nIt was about x.");
  expect(withAnswer("My note\n", "", "Whole chapter")).toBe("My note\n\nWhole chapter");
  expect(withAnswer("My note", "### One", "x")).toBe("My note\n\n### One\nx");
  expect(withAnswer("### One\nx\n\n### Two\ny", "### One", "again")).toBe("### One\nx\n\nagain\n\n### Two\ny");
  expect(withAnswer("### One\n\n## Mine\ny", "### One", "x")).toBe("### One\nx\n\n## Mine\ny");
});
