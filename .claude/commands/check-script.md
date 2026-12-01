---
description: Check a breed-doc script before voicing it (tags, hook, cliffhangers, twist, sources, length). Free, takes seconds.
argument-hint: <path to the script PDF, .txt or .md>
---

Script check for: $ARGUMENTS

1. Run `tools/.venv/Scripts/python -I src/packs/breed-doc/plan/script_check.py "<script path>"`.
2. Read `out/script-checks/<script name>.md` and tell the owner the result in plain words, shortest first:
   - **Must fix before voicing** (unknown or malformed tags, tags the planner can't use yet): list each with the exact
     line to change.
   - **Would make it more addictive** (hook length, cliffhangers, twist, finale, sources, visual gaps, words the
     voice may misread): for each, quote the line it is about and say what kind of change would fix it.
   - The estimated length per chapter and whether it clears 8:00 (mid-roll ads).
3. Never rewrite the script and never suggest replacement sentences in the owner's voice: the owner writes every
   word. Point at the line and name the problem; the owner decides.
4. Don't voice anything and don't start a run. This command only reads.
