---
name: make-map
description: Turn a floor plan picture into an interactive map (map.json). Use when someone gives a floor plan image, or asks for a map, a floor map or an office map of a plan.
---

Follow `CLAUDE.md` in the repo root, "When someone asks for a map", step by step:

1. `./map new <name> <picture>`, with a short lowercase name taken from the picture or the floor.
2. Read `styles/<style>/RULES.md` for the plan's style.
3. Look at the whole picture, then close-ups from `./map grid`.
4. Count the seats, measure the main desk, then trace in the order CLAUDE.md gives.
5. `./map build <name>` until it passes; read every warning.
6. `./map check <name>`, look at `check.png` and `compare.png`, fix and rebuild until they agree.
7. Report the path to `map.json`, the counts, and anything in `missing` or guessed.
