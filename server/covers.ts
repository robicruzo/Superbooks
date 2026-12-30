/** The covers that importer/covers.py can draw, for whoever chooses one. A cover's look is "design-color". */
export const DESIGNS = ["label", "band", "block", "lamp", "hills", "arch"] as const;
export const COLORS = ["red", "brown", "ochre", "moss", "green", "teal", "blue", "indigo", "plum", "wine", "umber", "night"] as const;
/** The same colors as there. */
export const SHADES: Record<(typeof COLORS)[number], string> = { red: "#853d42", brown: "#6b523d", ochre: "#9e7a3d", moss: "#5c6e52", green: "#335c54", teal: "#457080", blue: "#3d5475", indigo: "#3d4a6e", plum: "#614d66", wine: "#4a1a28", umber: "#4a4038", night: "#1f2630" };
