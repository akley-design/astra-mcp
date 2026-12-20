---
name: astra-review
description: Review large changes without sending full unrelated diffs.
---

Start with git diff --stat and git status --short. Include staged and untracked work when relevant. Read focused hunks and inspect callers via astra.survey and excerpt. Keep a coverage list for large reviews. Expand surrounding context for semantics. Check every in-scope file before claiming full coverage. Use normal verification and disclose gaps. Avoid repeating unchanged diffs.
