import { expect, test } from "bun:test";
import { match } from "../web/src/lib/alike";

const slides = [
  { title: "Supply and demand", text: "Buyers want more when the price falls" },
  { title: "Elasticity", text: "How strongly buyers respond to a change in price" },
  { title: "Taxes", text: "Who carries the burden depends on elasticity" },
  { title: "", text: "" },
];
const pages = slides.map((s) => `${s.title}\n${s.text}\n12`);

test("a PDF of the deck is known by its words", () => {
  expect(match(pages, slides)).toEqual({ is: "yes", doubts: [] });
});
test("another deck of the same length isn't taken", () => {
  expect(match(["The Congress of Vienna met in 1814", "Metternich wanted a balance of powers", "Revolutions followed across Europe", "x"], slides).is).toBe("no");
});
test("when the words can't tell, you're asked", () => {
  expect(match(["", "", "", ""], slides)).toEqual({ is: "unsure", doubts: [0, 1, 2] });      // a scan
  expect(match([pages[0]!, pages[1]!, "The Congress of Vienna met in 1814", ""], slides)).toEqual({ is: "unsure", doubts: [2, 3] });
});
