---
name: astra-code
description: Navigate large source files or unfamiliar project trees economically.
---

Batch multiple known ranges with bundle. Only after reading all pages, reuse snapshot as base for the same ranges. Apply delta by line number, remove past-EOF rows and replace on full. Keep base fixed across pages.

Use astra.survey on a narrow folder with a literal symbol or suffix. For large files use outline then excerpt around relevant lines. For small known ranges read directly. Use known only for the identical query whose text is still available. Follow next with offset and known if necessary. Check neighboring code, callers and tests before edits. A filtered search, heuristic outline or unchanged slice cannot prove absence. Fall back to rg for exhaustive searches, unavailable tools or incorrect workspace.
