---
description: Start a new breed-doc video from a script (voice, archive, clips, plan, checks, draft render)
argument-hint: <project-name> <path to the script PDF or .txt>
---

New breed-doc video. Arguments: $ARGUMENTS (project name, then the script path).

Follow CLAUDE.md. Don't ask the owner for decisions: decide, log each one in `projects/<name>/judgement.md`
(it goes under "Judgement calls" in the report), and keep going. Stop only when the owner must double-click
`D:\YT-Channel\dog-channel\RUN-NEXT.bat`, or when something would break a hard rule. Verify every step before
moving on.

1. **Project.** Create `projects/<name>/`, copy the script in as `script.pdf` (or `script.txt`), and write
   `project.json` (`title`, `pack: "breed-doc"`, `script`). Run `tools/script/parse.py` and write `script.txt`
   (one paragraph per block). List any unknown cues.
   Then run the script check (`src/packs/breed-doc/plan/script_check.py <script> --project <name>`, report in
   `out/<name>/plan/`). If it lists anything under "Must fix before voicing", stop here and show the owner those
   items in plain words: voicing costs money and a broken tag would be silently lost. Otherwise put its "Would make
   it more addictive" items under "Judgement calls" (the owner decides; never rewrite the script) and continue.
2. **Voice.** Run `tools/voice/voice.py --project <name>` with the locked channel voice
   (`src/packs/breed-doc/voice.json`, never changed per video). Report the length per chapter. Only changed lines
   regenerate.
3. **Quotes.** For every `[NEWSPAPER:]` cue, find the source page, check the headline and the highlighted quote
   word for word (live page, or the Internet Archive copy if the live page refuses), and write
   `projects/<name>/quotes.json` (`status: verified` only when the words match; print the source's own wording).
4. **Archive manifest.** Write `projects/<name>/archive.json`: one `cue` item per `[ARCHIVE:]` (the cue word for
   word, the breed it shows, what Gemini must see, queries per source), plus `extra` items per chapter subject.
5. **Plan settings.** Write `projects/<name>/plan.config.json`: breeds (name as in the script, accent, clipKey for
   living breeds), map places (coordinates), chapter breed and chapter items, mentions (the sentence that names
   each living breed or a specific subject), focus hints. Every breed named in a `[VERSUS:]` or `[ROUND WINNER:]` tag needs a
   `breeds` entry with its `clipKey` (both halves use that breed's own checked clips; the clip targets count each
   versus beat's seconds for both breeds). Add any new living breed to
   `src/packs/breed-doc/clipfinder.json`.
6. **First RUN-NEXT.bat** (heavy work, one run): archive search and downloads (`tools/archive/find.py`), depth layers
   (`tools/depth/depth.py`), WhisperX word timings (`align/align.py` in `align/.venv`), clips for the living breeds
   (`clipfinder find-breeds --targets-file out/<name>/plan/shot_targets.json`, targets from
   `src/packs/breed-doc/plan/shot_targets.py`: script seconds + 50%, only 720p+ shots count), then plan, validate and
   story check. The bat sets `JOB_END` (90-minute budget) and runs every search step with `tee_run.py --search`, so
   searching stops on time and the job moves on with what it has. Replace the contents of RUN-NEXT.bat, with a
   banner naming the job, and tell the owner to double-click it.
7. **Check.** Look at every archive contact sheet (`out/<name>/archive/sheets/`) and the picked images yourself; run
   `src/packs/breed-doc/plan/plan.py`, `validate.py` and `story.py`; render stills of every beat with
   `tools/render/stills.mjs` and look at them. Fix and re-check until the validator passes and the stills are right.
8. **Second RUN-NEXT.bat:** the chunked render (`tools/render/chunked.py`: 30-second pieces, one browser per piece, 3 retries, archive moves pre-rendered once, resumable) and the report
   (`src/packs/breed-doc/plan/report.py`). Tell the owner to double-click it, then check the video and the report.
   **Or render on Google Colab** (faster, the laptop stays free; Google AI Pro includes Colab compute units): put the
   report step alone in RUN-NEXT.bat and tell the owner: double-click `send-to-google.bat` (copies the code, only the
   media this video uses, and the plan into Google Drive), wait until Drive says up to date, open
   `dog-render/render_on_colab.ipynb` from Drive in Colab, choose the L4 runtime, Run all, keep the tab open. Pieces are
   saved in Drive, so a disconnect resumes; Colab disconnects itself when done. The video lands in
   `dog-render/projects/<name>/render/`.
9. Commit after every working step.
