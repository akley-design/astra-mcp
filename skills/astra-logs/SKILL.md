---
name: astra-logs
description: Triage long repetitive build, test or runtime logs.
---

Keep the command exit status. For a large UTF-8 log inside the project use astra.diagnose, then excerpt the first failure and causal stack. Check the tail for further failures. Follow next or use native search for missing evidence. Counts are exact line repetitions, matches are heuristic. Never infer success from empty matches. Preserve the original failure and verify fixes. Avoid storing sensitive logs.
