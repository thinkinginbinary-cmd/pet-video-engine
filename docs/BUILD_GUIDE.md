# Script-to-Video Engine: Build Guide for Claude Code (Talking Dog Pack)

Nov 21, 2026 · @Raheel

## 1. Read this first (instructions for Claude Code)

You are building a tool that turns a human-written script and a human voiceover into a finished 15-minute talking-dog YouTube video (1920x1080, 30 fps), edited in a fast, comic, high-retention style. It is adapted from the Military Documentary build guide: the engine and workflow are the same, but the pack, the footage sources and the edit rules are new. The owner is not a developer. He will paste prompts from section 12 one at a time and send you screenshots. Your job:

- Save this document as docs/BUILD\_GUIDE.md in the project and create CLAUDE.md from section 3 before building anything.
- Build only what the current prompt asks. Do not jump ahead to later steps.
- Commit to git after every working step, with a clear message.
- Explain results in plain language: what works, what failed, what you decided, and what the owner must decide.
- When you need a decision, give your recommendation first, then the options.
- Never work around a website's bot check, Cloudflare challenge or "sign in to confirm you're not a bot" message. Log it, stop that source, and report it.

The single biggest difference from the military build: the channel is faceless, so the footage is other creators' dog clips found online (YouTube, Instagram, TikTok, Pinterest), plus archives and stock. Every clip is credited to its creator in the description and can be removed on request. The engine's job is to find clips, keep credits straight, and turn them into one story through cuts, punch-ins, captions, overlays and sound.

## 2. What the tool does

Input: a script (txt, md or PDF) written in the format in section 4, a voiceover (mp3, wav, m4a), and a project name. Output: a rendered MP4, a beat report (every line and the clip, effect, caption and sound used for it), a credits list for the YouTube description, and a "Judgement calls" list.

The pipeline, in order:

1. **Ingest:** copy script and voiceover into projects/\<name>/. Parse speaker tags (DOG:, HUMAN:), emphasis marks and bracketed cues. Bracketed cues are visual or sound instructions and are never spoken.
2. **Align:** faster-whisper (local, free) produces word-level timings. A matcher maps them onto the script's own words, so captions use the script's spelling and every word knows its speaker and emphasis.
3. **Plan:** Claude splits the script into beats and picks, for each beat, a component, a clip (by tag), effects, overlays and SFX. Output is JSON only, validated by Zod. A 15-minute script is planned one chapter at a time (about 250 to 350 beats in total), then joined.
4. **Match clips:** the planner asks for tags ("yawn", "head\_tilt", "side\_eye", "pov\_empty\_bowl"); the clip matcher picks real clips from the library, avoids repeats, and prefers mouth-movement clips at the start of each spoken line.
5. **Fetch b-roll and sound:** POV cutaways come from the clip library or stock (Pexels, Pixabay). SFX and music come from licensed libraries. A source and creator credit is recorded for every file.
6. **Validate:** the pacing, caption and SFX rules in section 5 are checked automatically. A plan that breaks them is fixed by the planner before rendering.
7. **Render:** Remotion draws everything. Drafts render at 960x540 using proxy copies; finals at 1920x1080. An optional 9:16 Shorts export reuses the same project.
8. **Report:** beat report, credits, judgement calls, and "Suggested changes" (missing clip tags, components that don't exist yet).

## 3. Hard rules (put these in CLAUDE.md)

- **The model plans, code draws.** The planner outputs JSON that matches Zod schemas. It never writes rendering code. The same project file always renders the same video.
- **Words come from the script.** Every caption, thought bubble and on-screen word must appear in the script. The planner may choose which words get emphasis only if the script marks none in that line. Test content is labelled "Test fixture" on screen.
- **A clip shows what its tags say.** In single-dog mode every clip of the main dog must be the same dog (checked by appearance clustering); never mix look-alike dogs as one character. POV cutaways must match the line (no full bowl when the dog complains it is empty).
- **The engine knows nothing about dogs.** Niche look, components, prompts, tags and rules live in src/packs/talking-dog/. Engine folders (core, render, lib, planner, align) never mention a niche.
- **Components are props-only.** No network or file reads during render. Tracking data, masks and clip metadata are precomputed into JSON and image files before rendering. Each beat animates from its own duration and frame.
- **Every file has a source record:** platform, URL, creator handle, date found and license if any. Export is blocked if any clip lacks a creator credit.
- **Never contact creators.** No DMs, emails or comments to creators, and no drafting of such messages. There are no permission steps in the pipeline; credit plus takedown-on-request is the policy.
- **Clip segments are 5 seconds or less.** Every downloaded clip segment used in a video is at most 5 s.
- **Takedown on request.** A creator or URL in takedowns.json is never used again, and "remove source" re-renders affected projects without it.
- **Watermarks are never removed, blurred or cropped out.** A clip with a watermark or burned-in text is skipped, not cleaned.
- **Never log in to any platform and never use cookies** (no owner's account, no throwaway account, no browser cookies, no cookie files). Public posts only; a post that needs a login is skipped and listed in the report.
- **Never bypass bot checks.** Honest user agent, paced requests. If a platform blocks, stop that platform for the run and use the manual inbox.
- **Animal welfare and safety:** never use or plan anything that shows a dog hurt, scared, sick, in danger or eating something toxic, even as a joke. "Villain arc" jokes are fine; real harm is not.
- **No likenesses of real people** drawn by code, no third-party logos or brand names added on screen, no copyrighted characters in overlays.
- **Build only what the current prompt asks.** Use the installed Remotion skills whenever they apply.
- **Commit after every working step.**

## 4. Script format

The owner writes scripts in a light markup so comic timing is his, not the planner's. Everything is optional except speaker tags; a line with no tag belongs to the dog.

| Markup | Meaning | Example |
| --- | --- | --- |
| `# CHAPTER: title` | Chapter break; gets a 1-second chapter card and a re-hook | `# CHAPTER: The Great Treat Heist` |
| `DOG:` | Dog's monologue: white captions, yellow or green emphasis | `DOG: Excuse me?!` |
| `HUMAN:` (or a name, e.g. `MOM:`) | Off-camera human: light blue or soft pink captions | `MOM: You already ate, buddy.` |
| `THINK:` | Silent thought: thought bubble, dog holds still | `THINK: She thinks I forgot.` |
| `*word*` | Emphasis word: yellow highlight, pop tick | `Where is my *dinner*?` |
| `**word**` | Big emphasis: neon green, punch-in | `**EXCUSE ME?!**` |
| `[PUNCH]` | Hard cut to 130% close-up on the next word | `[PUNCH] Seriously?` |
| `[FREEZE]` | 0.5 s reaction freeze-frame after the line | `...I deserve this. [FREEZE]` |
| `[POV: thing]` | Cutaway to what the dog sees | `[POV: empty food bowl]` |
| `[CIRCLE]` | Red circling graphic on the POV object | `[POV: treat jar] [CIRCLE]` |
| `[ANGRY]` `[CONFUSED]` `[SHOCK]` | Emotion accent: vein pop, rotating ?, burst ! | `[CONFUSED] A bath? Why?` |
| `[VILLAIN] ... [/VILLAIN]` | Villain-arc look for the lines between | `[VILLAIN] The counter is unguarded.` |
| `[TILT]` | Sarcastic line: caption tilted -3 to +3 degrees | `[TILT] Oh, great. Another walk.` |
| `[SFX: name]` | Force a specific sound at that point | `[SFX: record_scratch]` |
| `[HOLD 2s]` | Owner overrides beat length | `[HOLD 2s]` |

The parser warns, it does not fail, on unknown brackets, and lists them under "Suggested changes". If the owner's voiceover is one file containing both voices, speaker tags in the script decide who is speaking; no voice detection is needed.

## 5. The edit style as validator rules

The owner's style guide becomes numbers the validator checks on every plan. These live in src/packs/talking-dog/rules.ts and in pack settings, so the owner can tune them without touching code.

**Pacing and camera**

- No frame is ever fully static: every dog clip gets handheld drift (about 0.5 to 1.5% scale wobble and 2 to 6 px drift, smooth noise, never random per render).
- Maximum 5 seconds on the dog before a cut to a POV cutaway, a different dog clip or a punch-in. Hard fail above 6 seconds.
- Punch-in = hard cut to 130% on the eyes or mouth (focus point from tracking), never a smooth zoom. Lands on the exact frame of the `**big emphasis**` word or `[PUNCH]` cue.
- Reaction freeze-frame = 0.5 s hold, background desaturated to black and white while the dog stays in color (mask from section 7), 5 to 8% zoom into the face, bass drop SFX.
- POV cutaways: 1 to 2.5 s, then back to the dog's stare.
- Average beat length 2 to 4 s for a 15-minute video (owner can change).

**Captions**

- Captions ON by default (the opposite of the military pack). 1 to 3 words at a time, timed to word starts from alignment.
- Pop animation: 80% to 105% to 100% scale over 3 frames.
- Font: Montserrat ExtraBold or Poppins Black, white with a 6 px black outline and a heavy drop shadow.
- Colors: dog = white, emphasis yellow #FFD60A, big emphasis neon green #39FF14; humans = light blue #8FD3FF or soft pink #FFB3D1 (one color per named human, fixed for the channel).
- Placement for 16:9: beside the dog's head or in the upper-middle third, never over the dog's eyes or mouth (checked against the tracking box). The Shorts export keeps the bottom 25% clear.
- `[TILT]` lines tilt -3 to +3 degrees, alternating sign.

**Audio sync**

- Every voice line starts on a mouth-movement clip (lick, yawn, chew, pant, head tilt) when the library has one; the beat report lists lines that didn't get one.
- SFX levels: caption pop tick -20 dB, whoosh on each punch-in about -14 dB, bass drop on freeze, record scratch or vine boom at most once every 90 seconds and at most 6 per video.
- Music bed ducks about 12 dB under the voice and never covers a punchline.

**The 3-second hook (first 4 seconds, always)**

- 0:00 to 0:02: punch-in on the dog's face, bold 2-word yellow caption from the script's first line, whoosh.
- 0:02 to 0:04: hard cut to the problem (POV) with the red circle graphic.
- 0:04 onward: back to the dog, fast word-by-word captions.

**Long-form additions (needed for 15 minutes, not in the short-form guide)**

- Chapters every 2 to 4 minutes, each opening with a 1-second comic chapter card and a mini-hook (punch-in plus a question from the script).
- A pattern change at least every 60 to 90 seconds: villain arc, freeze-frame, thought bubble sequence or human interruption. The validator flags any 90-second stretch without one.
- The same clip segment is not reused within 3 minutes; the same overlay type is not used on consecutive beats.
- Caption pop ticks on every pop can tire the ear over 15 minutes. Setting `popSfx: "all" | "emphasis" | "hook_only"`; default "all" as the style guide says, with "emphasis" as the fallback if drafts feel noisy.

## 6. Tech stack

| Job | Tool | Notes |
| --- | --- | --- |
| Renderer | Remotion, TypeScript, pnpm | Install the official Remotion agent skills with `npx remotion skills add`, choose Claude Code |
| Schemas | Zod | Each component's schema is its prop schema and the planner's output contract |
| Alignment | Python 3.10+, faster-whisper | small.en for timing; medium.en if captions drift. Captions depend on this, so check sync carefully |
| YouTube search | Official YouTube Data API v3 (free key) | Supports a Creative Commons filter |
| Downloads | yt-dlp | Public YouTube, Instagram, TikTok and Pinterest posts; segment-only where possible; never logs in, never uses cookies; posts that need a login are skipped |
| Clip tagging | OpenCLIP or SigLIP on CPU | Tags each shot by action (yawn, head tilt, side-eye, lying down, running) and filters thumbnails |
| Same-dog matching | CLIP image embeddings, clustered | Groups shots by individual dog for single-dog mode; also removes duplicate clips |
| Dog detection and masks | torchvision Mask R-CNN (BSD license, has a "dog" class) | Dog box per frame for tracking pins and caption avoidance; one mask per freeze-frame. Avoid Ultralytics YOLO models: AGPL license |
| Head and nose point | Estimated from the dog box, with manual override in a review file | Optional upgrade: an animal-keypoint model, only after checking its model license allows commercial use |
| Mouth-movement score | OpenCV optical flow in the lower half of the head box | Marks licks, yawns and chews for lip-sync-style cuts |
| Text and watermark check | EasyOCR | Skips shots with watermarks, handles or burned-in captions |
| Footage tools | ffmpeg, PySceneDetect | Splits clips into shots; makes draft proxies |
| Stock and archives | Pexels API, Pixabay API, Wikimedia Commons, Internet Archive | POV cutaways and filler |
| SFX | Freesound API (filter to CC0), Pixabay sound effects | License recorded per sound |
| Music | YouTube Audio Library (manual download into the inbox), Pixabay music | Never commercial chart music |
| Instagram, TikTok, Pinterest search | Serper API (Google search results) | site: queries per tag and per creator; cached; per-video query budget |

Keys live in .env (SERPER\_API\_KEY, YOUTUBE\_API\_KEY, PEXELS\_API\_KEY, PIXABAY\_API\_KEY, FREESOUND\_API\_KEY). Restrict the YouTube key in Google Cloud to the YouTube Data API only. .env is always gitignored. Python environments live in align/.venv and tools/.venv, rebuilt from requirements files, never committed.

## 7. The Talking Dog pack

The pack lives in src/packs/talking-dog/. The look is bright, clean and comic, the opposite of the military pack's aged-paper archive look. No grain, no sepia.

**Theme**

- Fonts: Montserrat ExtraBold for captions, Poppins Black for chapter cards and big hits. Both SIL Open Font License; license files stored in the repo. (Komika Axis from the style guide is left out: its commercial license is unclear.)
- Palette: caption white, emphasis yellow #FFD60A, big emphasis neon green #39FF14, human blue #8FD3FF, human pink #FFB3D1, alert red #E5262B, villain vignette near-black #0B0B0F with a red edge.
- Motion: caption pops in 3 frames, overlays in about 150 ms with a small overshoot, exits about 100 ms. Comic, snappy, never floaty.

**Components** (each with a Zod schema, purpose paragraph, example payloads and a test render)

| Component | What it does |
| --- | --- |
| `dog_clip` | Plays a library clip with handheld drift; optional punch-in at a given frame to 130% on the focus point; optional color grade (normal, villain) |
| `freeze_frame` | Holds one frame 0.5 s, background black and white from a precomputed mask, dog in color, small zoom to face, bass drop cue |
| `pov_cutaway` | Shows what the dog is looking at (owner clip or stock), slight push-in, optional `red_circle` |
| `red_circle` | Hand-drawn style red ring that draws itself around a point in about 300 ms |
| `pop_caption` | Word-by-word caption track: 1 to 3 words, speaker colors, emphasis colors, tilt, placement beside the head that avoids the face |
| `thought_bubble` | White comic thought cloud or dashed callout pointing at the dog's head (follows the tracking pin), text pops in |
| `emotion_accent` | Anime-style accents pinned to the head: red throbbing vein (angry), floating rotating ? ? (confused), white and yellow burst lines ! (shock) |
| `villain_look` | Heavy black and red vignette plus a cooler or warmer color shift, eased in over 10 frames |
| `hook_title` | The 0:00 to 0:02 hook: punch-in plus giant 2-word yellow caption plus whoosh cue |
| `chapter_card` | 1-second comic card with chapter title and a paw-print wipe |
| `end_screen` | Last 20 s: safe zones for YouTube end-screen elements, dog clip behind |
| `cartoon_dog` | Fallback. The channel's own original flat-vector dog character, drawn in code, coat colors set to match the main dog's breed. Poses: sit, head tilt, stare, side-eye, lie down, sleep, run, beg. Expressions: smug, shocked, angry, sad, plotting. Mouth flaps on the dog's spoken words from alignment. Works with every overlay |
| `icon_scene` | Fallback for POV beats. Bold flat animated icons on a color background: food bowl (full or empty), bone, treat jar, door, leash, couch, squirrel, bath tub, vet bag, mail carrier silhouette. Bounces, shakes and red\_circle work on it |
| `comic_panel` | 2 or 3 panel comic split mixing any clips, photos, cartoon\_dog and icons, with speech bubbles, for back-and-forth dog vs human lines |
| `big_type` | Fallback. Full-screen kinetic typography: words slam in on the voice, emphasis colors, screen shake on big words, background color pops. Good for punchlines, countdowns and lists |

Tracking pins: overlays never use fixed positions on a moving dog. They read a precomputed track (head point and dog box per frame, smoothed) from the clip's metadata JSON, so a vein or bubble moves when the dog tilts its head.

The pack's planner prompt contains the tone (deadpan, dramatic, a dog who thinks he is the head of the household), when to use each component, and three worked examples of a 30-second script section turned into beats.

## 8. Footage, sound and credits

The channel is faceless: all footage comes from online. Preference order: clips with a reuse license (Creative Commons, stock) first, then credited clips from creators not on the never-use list. Every clip is credited and every removal request is honored.

**Lane 1: YouTube (automatic search)**

- Search through the official API with tag queries built from the plan ("dog head tilt", "husky side eye", "dog staring at food bowl"). Option `ccFirst` (on by default): search Creative Commons videos first; these allow reuse with credit.
- CLIP filter on YouTube's public thumbnails: drop animation, AI-looking footage, slideshows, heavy text overlays, talking heads and news broadcasts.
- Preview the top candidates at 144p, split into shots, rank shots against the beat's tag, then download only the chosen segments (max 5 s each) in full quality, paced, with an honest user agent.
- Caps: at most 6 segments per source video and a set number of segments per creator per video (default 15), so no single creator's work carries a whole video.
- If YouTube shows a bot check, stop all YouTube work for that run and report it. Never log in and never use cookies from any account.

**Lane 2: Instagram, TikTok and Pinterest (automatic, through Serper)**

Serper is a Google Search API. Google already indexes public reels, TikToks and pins, so the engine searches Google instead of the platforms, and no manual link hunting is needed.

- For each tag the plan needs, the engine builds queries like `site:instagram.com/reel golden retriever side eye`, `site:tiktok.com husky yawn`, `site:pinterest.com dog head tilt video`, using Serper's search and video endpoints. Results are cached, so the same query is never paid for twice.
- Single-dog mode, automatic: the first round of results is grouped by creator handle. The creator with the most matching posts of one dog becomes the main-dog candidate, and the engine runs a second round of queries on that handle (`site:instagram.com/<handle>`, `site:tiktok.com/@<handle>`) to fill every tag with the same dog. The owner approves the main dog once from a contact sheet, then it runs on its own.
- Each hit is downloaded with yt-dlp, public posts only, and goes through the CLIP check before keeping: a result that isn't actually a dog doing the tagged action is dropped.
- Expect some posts to fail. Instagram often requires a login for downloads; TikTok and Pinterest usually work better. Posts that need a login are skipped and listed in the report, and the engine just takes the next result. There is no login or cookie fallback, not even a throwaway account.
- Budget: a setting `serperQueriesPerVideo` (default 150) so one video can't burn the monthly quota. The report shows queries used.
- Manual backup still works: any URL pasted into clips-inbox/links.txt is imported the same way.

**Lane 3: archives and stock**

- Pexels, Pixabay, Wikimedia Commons and Internet Archive for POV cutaways (bowls, doors, treat jars, squirrels, parks) and filler. License recorded.

**Processing (every lane)**

- Shots split with PySceneDetect, proxies made, metadata JSON per shot: CLIP tags, dog box and head track, mouth-movement score, appearance embedding (which dog), orientation, brightness, and the source record.
- Tag list (extendable): stare, side\_eye, head\_tilt, yawn, lick\_lips, chew, pant, sigh\_lie\_down, ears\_up, walk\_away, run, zoomies, sleep, beg, look\_at\_camera, look\_off\_screen, bark.
- Shots with watermarks, creator handles or burned-in captions are skipped (EasyOCR). Never cleaned.
- Vertical clips sit on a blurred, scaled copy of themselves for 16:9. Duplicates across sources are removed by embedding similarity.

**Character mode (pack setting)**

- `single_dog` (recommended for a talking-dog story): the planner picks one "main dog" cluster with enough shots, about 80 or more for 15 minutes. In practice that is usually one creator's account with lots of posts of one dog. Other dogs appear only as side characters ("the neighbor's dog").
- `many_dogs`: each chapter or segment can star a different dog, for list and compilation-style scripts.

**Never-use list (sources.json)**

- Viral licensing companies and their pages, which file claims: ViralHog, Jukin Media (including FailArmy and The Pet Collective), Newsflare, Storyful, Caters, Rumble viral.
- TV broadcasters and news footage.
- Any clip whose caption or description says it is licensed or to contact for licensing.
- Any creator who has asked for removal (filled automatically from takedowns.json).

**Credits and takedowns**

- credits.txt is generated per video: every creator's handle, platform and link, grouped by creator, ready to paste into the description.
- takedowns.json logs every removal request. "remove source \<url or handle>" adds it to the never-use list, finds every project that used it, and re-renders those sections with replacement clips.

**Lane 4: sound and music**

- SFX library in library/sfx/ with fixed names the planner uses: pop\_tick, whoosh\_soft, bass\_drop, record\_scratch, vine\_boom, ding, cartoon\_boing, heartbeat. Sources: Freesound filtered to CC0, Pixabay.
- Music: YouTube Audio Library tracks downloaded by the owner into assets-inbox/ with the track page URL, or Pixabay music, each tagged by mood (sneaky, dramatic, happy, sad).

**When no video fits: the fallback ladder**

A beat never renders empty and the run never stops for a missing clip. For each beat the planner walks down this ladder and takes the first step that works:

1. **Close clip plus effect:** a main-dog clip with a near tag (a stare for side\_eye, lying down for sigh) made to fit with a punch-in, emotion accent or thought bubble.
2. **Another dog or a stock clip:** a credited clip of a side-character dog (only if the script allows), or a stock video of the POV object.
3. **Still photo, animated:** a Pexels or Pixabay photo with pan and zoom, handheld drift, and overlays on top.
4. **Code-drawn animation:** `cartoon_dog`, `icon_scene` or `comic_panel` (section 7). No footage needed, never gets a copyright claim.
5. **Kinetic typography:** `big_type` full-screen animated words for punchlines and lists.

Rules: fallback beats (steps 3 to 5) are capped at 25% of a video by default (setting `maxFallbackShare`). No more than two fallback beats in a row. Every fallback is listed in the report under "Missing shots" with the tag that was missing, so the next search can fill it.

## 9. Rendering and hardware

A 15-minute talking-dog video has far more cuts and overlays than a documentary, so chunked rendering is required, not optional.

- Profiles in tools/render/profiles.json: draft (960x540, proxies), final-1080p (original clips), shorts-1080x1920 (9:16, picks the best 30 to 60 s section or a chapter the owner names, captions moved into the Shorts safe zone).
- Chunked renderer (tools/render/render\_chunked.py): split on chapter boundaries or about 1 minute, check each chunk, join with ffmpeg, retry only failed chunks. Each chunk runs as a foreground command.
- Heavy work happens once, before rendering: tagging, tracking, masks and proxies are computed when clips are imported and cached forever. Rendering only reads the results.
- 8 GB RAM: concurrency 1, 1-minute chunks, wait if free memory is under 1.5 GB, close browsers. Proxies required for drafts.
- 16 GB RAM or more: raise concurrency and chunk size; drafts can render in one pass.
- Expect on a laptop CPU: first clip import (downloading, tagging and tracking a few hundred clips) 1 to 3 hours, a 15-minute draft 40 to 90 minutes, a final 1080p render 1.5 to 3 hours. Later videos reuse the library and are much faster. These are estimates; the first real run sets the true numbers.

## 10. The /new-dog-video command

Saved in .claude/commands/new-dog-video.md. Usage:

`/new-dog-video "Downloads/script.md" "Downloads/vo.mp3" project-name`

It runs ingest, alignment, planning (chapter by chapter), clip matching, b-roll and SFX fetching, validation, draft render, beat report and credits without stopping to ask. Every decision goes under "Judgement calls" in the report. If the script needs a clip tag the library doesn't have, it uses the closest tag and lists the gap under "Missing shots" so the owner knows what clips to look for next. If it needs a visual no component can show, it uses the closest one and lists it under "Suggested changes" instead of writing new code mid-run.

The report also includes a retention check: the longest stretch on one dog clip, the longest gap between pattern changes, the count of vine booms and record scratches, and any line that missed a mouth-movement clip.

**Review loop:** watch the draft as a viewer, note timestamps that drag or look wrong ("at 3:42 the caption covers his eyes", "at 7:10 too many pops"), send the notes, then ask for the final render with the final-1080p profile. Ask for a Shorts cut with the shorts profile when wanted.

## 11. Channel safety and lessons carried over

An engine that makes every video look the same is itself a monetization risk. In July 2026 YouTube clarified its inauthentic content policy into three categories that can't be monetized, the first being generic, repetitive or template-based content ([TechCrunch](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/), [YouTube policy page](https://support.google.com/youtube/answer/1311392)). So:

- The script and the voice are the owner's and carry the originality. The voiceover, captions and overlays are what make each video a new work rather than a re-upload under YouTube's reused content rule. The engine never writes scripts.
- The pack varies its look between videos: rotate chapter card styles, music, accent placement and hook framing so videos are not interchangeable.
- Credit every creator, honor every removal request quickly with "remove source", and keep the never-use list current.
- AI lip-sync tools are not part of this build. If the owner adds one later, check YouTube's altered or synthetic content disclosure rules first.
- Upload Private first and wait for YouTube's copyright check. If a claim appears, use "remove source" and re-render that section before publishing.

**Lessons from the military build that still apply**

- Windows: after installing pnpm or ffmpeg, open a new terminal so PATH updates. Record "allowBuilds: esbuild: false" in pnpm-workspace.yaml as the Remotion template does. Exit all Claude sessions before an auto-update, then run "claude --continue".
- Always cd into the project folder before running claude.
- After a crash: "claude --continue", then ask it to check git status and finish what was not committed.
- Usage limits: chat and Claude Code share one pool. Use Opus to build new components, Sonnet for routine runs, /clear between big tasks. Let local CLIP do the clip looking; Claude only checks contact sheets.
- Check sync early: captions are the main comic timing tool, so a 100 ms drift is visible. Test alignment on a fast, jokey voiceover before building anything on top of it.

## 12. Build prompts (paste one at a time)

Run /clear between prompts. Wait for each to finish and check its output before the next. Before Prompt 4, get a Serper API key from serper.dev.

**Prompt 1: Setup**

```
Create a new Remotion project called dog-video-engine using npx create-video@latest with the blank template, at 1920x1080, 30 fps. Use pnpm. Set up git. Check Node 20+, pnpm, Python 3.10+ and ffmpeg are installed and install anything missing. Install the official Remotion agent skills with npx remotion skills add (Claude Code only). I will give you a build guide document; save it as docs/BUILD_GUIDE.md. Commit.
```

**Prompt 2: Rules**

```
Read docs/BUILD_GUIDE.md. Create CLAUDE.md with a short project summary, the hard rules in section 3, the script format in section 4, and the stack in section 6. The first pack is talking-dog. Commit.
```

**Prompt 3: Theme and captions**

```
Build the talking-dog theme from section 7 (Montserrat ExtraBold and Poppins Black with OFL license files in the repo, the palette, snappy motion). Then build pop_caption exactly as section 5 describes: 1 to 3 words, 80-105-100% pop over 3 frames, outline and shadow, speaker colors, emphasis colors, tilt. Also build chapter_card. Render a 10-second test with made-up word timings labelled "Test fixture" and tell me the file path.
```

**Prompt 4: Clip import and library**

```
Create .env with SERPER_API_KEY= and ask me for the key (make sure .env is gitignored). Build the clip import from section 8: Lane 2 automatic search through Serper (site: queries per tag, creator grouping, main-dog second round, query cache, per-video budget), yt-dlp downloads of public posts with failures skipped and logged, the manual links.txt backup, PySceneDetect shot splitting, proxies, CLIP tagging and result checking, torchvision Mask R-CNN dog box and smoothed head track, mouth-movement score, same-dog clustering, EasyOCR watermark rejection, source records with creator handles, and the credits generator. Test with the breed [breed]: show me the main-dog candidates as contact sheets, which tags have too few shots, Serper queries used, and the credits list.
```

**Prompt 5: Dog components**

```
Build dog_clip (handheld drift, hard punch-in to 130% on the focus point), freeze_frame (0.5 s, masked black-and-white background, dog in color, face zoom), pov_cutaway, red_circle and hook_title, each with a Zod schema and a short test render using my real clips. Then render the 4-second hook from section 5.
```

**Prompt 6: Overlays**

```
Build thought_bubble, emotion_accent (vein, question marks, shock burst), villain_look and end_screen. Overlays must follow the tracking pin from the clip metadata. Then build the fallback components from section 7: cartoon_dog (original character, breed coat colors, poses, expressions, mouth flaps on spoken words), icon_scene, comic_panel and big_type, and the fallback ladder from section 8 in the planner. Render a 30-second test that uses every overlay on real clips and every fallback component.
```

**Prompt 7: Voice, planner and validator**

```
Script and voiceover are in my Downloads: [names]. Copy them into test-audio/. Build the script parser for section 4, faster-whisper alignment mapped onto the script's words, the planner (chapter by chapter, JSON only), the clip matcher, the SFX cue track with the levels in section 5, and the validator for every rule in section 5. Render a draft of the first 2 minutes and show me the validator report.
```

**Prompt 8: YouTube, stock, sound and takedowns**

```
Add to .env YOUTUBE_API_KEY=, PEXELS_API_KEY=, PIXABAY_API_KEY= and FREESOUND_API_KEY= and ask me for the keys (make sure .env is gitignored). Build the YouTube lane from section 8 exactly (API search with the Creative Commons-first option, CLIP thumbnail filter, 144p previews, shot ranking, segment-only downloads, per-creator caps, never-use list, bot-check stop), the stock lane for POV cutaways, the SFX library with the fixed names, music import from the asset inbox, and the takedown log with the remove-source command. Test on my test script and show me the picks, their credits, and why each was chosen.
```

**Prompt 9: Rendering profiles**

```
This laptop has [X] GB RAM. Build the render profiles (draft, final-1080p, shorts-1080x1920) and the chunked renderer from section 9 with settings for this RAM. Render the full test video as a draft.
```

**Prompt 10: The command**

```
Turn the full workflow into the /new-dog-video slash command described in section 10, including the retention check and the Missing shots list.
```

**Then make videos**

`/new-dog-video "Downloads/[script]" "Downloads/[voiceover]" [project-name]`

Rule: no Shorts cuts, extra dogs or new overlay types until the engine has produced one 15-minute video you would publish.

## 13. Breed Documentary pack (the channel's main format)

The channel's real videos are breed documentaries narrated by the owner: rankings ("I Ranked Every Guard Dog Breed"), versus ("Cane Corso vs Kangal"), lists ("10 Dogs That Would Die Protecting You") and buyer guides ("Best Dog Breeds for Apartments"). This pack, src/packs/breed-doc/, becomes the first pack. The talking-dog pack stays for later; its pop captions, punch-ins, freeze-frames, SFX and fallbacks are reused here as retention tools.

**Tone and look:** confident documentary narrator, cinematic and punchy, not comedy. Dark or neutral grade, bold type, one accent color per breed, fast cuts (2 to 4 s), a hook in the first 4 seconds and a pattern change every 60 to 90 seconds.

**Components**

| Component | What it does |
| --- | --- |
| `breed_card` | Breed name, origin country flag, size, weight, lifespan, temperament words, over a real clip or photo of that breed |
| `stat_bars` | Animated bars for one stat across breeds (bite force, weight, trainability, shedding). Every number from the script with its source |
| `versus_split` | Split screen, breed A vs breed B, round by round, score ticks to the winner of each round |
| `rank_reveal` | Number slams in ("#7"), then the breed's clip; countdown structure |
| `tier_board` | S/A/B/C/D tier list that fills up as the video goes; final board at the end |
| `origin_map` | Code-drawn world map zooming to the breed's country of origin |
| `size_compare` | Silhouettes to scale: breed vs breed vs a human, from verified heights |
| `checklist_card` | Pros and cons or "good for / not for" ticks, for buyer guides |
| `final_board` | All ranked breeds stacked, recap of the winner |
| Reused | pop\_caption, dog\_clip with punch-in, freeze\_frame, pov\_cutaway, chapter\_card, big\_type, icon\_scene, cartoon\_dog |

**Footage rules for this format**

- `many_dogs` mode is the default: every segment needs clips of the breed the narration names. A clip is used only after a breed check (CLIP zero-shot plus Gemini when a key exists) confirms the breed; a Cane Corso is never shown when the line says Kangal.
- Sources in order: Wikimedia Commons breed photos and videos (free license, animated with pan and zoom), stock (Pixabay, Coverr), Creative Commons YouTube, Instagram via Serper. Every downloaded segment is 5 seconds or less.
- Search queries are built per breed ("cane corso guarding", "kangal walking field") with a target of 8 to 15 good shots per breed per video.
- When a breed has too few clips: photo with motion, then breed\_card or size\_compare over a blurred photo, then big\_type. Never a different breed.

**Facts and safety**

- Every number on screen (bite force, weight, lifespan, ranking scores) must appear in the script; the script should cite its source in a bracket note. Bite-force numbers in particular vary widely online, so the report lists each one for the owner to double-check.
- Versus and "who would win" videos are comparisons of traits, never fights. No dog-fight, attack or injury footage, ever, even if the clip is popular. These get demonetized and break the animal-welfare rule.
- Sensitive topics (old age, saying goodbye, health problems) use calm footage and no sad-music manipulation, to stay clear of YouTube's distressing-content category.

**Build prompt for this pack**

```
Read section 13 of docs/BUILD_GUIDE.md. Create the breed-doc pack as the main pack, reusing pop_caption, dog_clip, freeze_frame, chapter_card, big_type and the fallbacks from talking-dog. Build breed_card, stat_bars, versus_split, rank_reveal, tier_board, origin_map, size_compare, checklist_card and final_board. Switch the clip finder to many_dogs mode with per-breed search and a breed check on every shot, and add Wikimedia Commons breed photos and videos as a source. Write a 45-second "Test fixture" script for "Rottweiler vs Cane Corso" with made-up labelled numbers, find clips for both breeds, and give me the render as a .bat file.
```

## 14. The premium standard: what nobody else can copy

Any channel can copy an edit style in a week. What they can't copy is a story engine, a visual world built from archives, and a scoring system that grows with every video. The breed-doc pack is built around those three, and the validator holds every video to them.

**1. Every video is a story, not a list**

The owner writes every script, using this blueprint. Before production, the engine runs a "story check" on the script and reports what is missing, without rewriting it.

| Part | Time | What it does |
| --- | --- | --- |
| Cold open | 0:00 to 0:30 | Drop into the most dramatic moment or question ("In 1950s Turkey, shepherds trusted one dog against wolves..."). No intro, no "in this video" |
| The promise | 0:30 to 0:50 | What the viewer will know by the end, plus one open loop paid off only at the finale |
| Chapters | every 2 to 4 min | Each breed or round is a mini-story: origin, what it was bred for, the surprising truth, the verdict |
| Cliffhanger | end of every chapter | A question or tease that forces the next chapter ("but the next dog was banned in 14 countries") |
| The twist | about 70% in | Something that flips an earlier belief, so the ranking feels earned, not guessed |
| Finale | last 60 to 90 s | The final board, the paid-off open loop, one emotional beat, then end screen |

Story check rules: open loop present and paid off; a cliffhanger before every chapter card; no stretch over 90 seconds without a new fact, reveal or visual mode; no filler phrases ("without further ado", "let's dive in"); every number has a source note.

**2. A visual world built from history, not just pet clips**

Most dog channels show only modern pet clips. These videos also show where each breed came from:

- **Archive layer:** public-domain paintings, engravings, old kennel-club books, historical photos and maps (Wikimedia Commons, Library of Congress, Internet Archive, museum open-access collections). Shown with the military pack's archival look: paper texture, slow push, credit line. Example: a Cane Corso chapter opens on a Roman mosaic, a Kangal chapter on old Anatolian shepherd photos.
- **2.5D cinematic photos:** still photos get depth from Depth Anything V2 (use the Small model, Apache license) and move like a camera dolly with parallax, so photos feel like footage. This also solves breeds with few clips.
  *Replaced 2 Dec 2026 (owner): the depth cut-out left a smeared halo around the dog. Photos are now shown whole and flat with a clean camera move (slow push or pan toward the dog), grade and grain; no depth layers, no focus pulls.*
- **Modern layer:** the breed clips from the clip finder, graded to one consistent cinematic look per video.
- **Maps:** a signature animated world map style for every origin story, the same look across the channel.

**3. The channel's own scoring system (the real moat)**

Every breed gets scored on a fixed set of traits the channel defines once, for example Protection, Loyalty, Trainability, Family Safety and Ownership Difficulty, each 1 to 10. The owner sets each score in the script with a reason. Scores are stored in data/breed-scores.json and reused in every future video, so:

- every new video can reference earlier ones ("in my guard-dog ranking, the Kangal scored 9"), which builds a binge loop across the channel;
- the tier board and stat bars stay consistent from video to video;
- after 20 videos the channel owns a dataset and a branded index nobody else has.

**4. Sound that feels expensive**

- An ambience bed per location (wind on the steppe, a farm, a city street) under the narration.
- Music edited to the story: tension under the cliffhanger, a riser into every rank reveal, half a second of silence before the biggest line.
- Music only from libraries that allow YouTube use (YouTube Audio Library, Pixabay; a paid library later), ducked under the voice.

**5. Quality gates before export**

The report fails the video, and asks for fixes, if any of these fail: story check; a breed shown that the line doesn't name; any number without a source note; any shot under 720p in the final; a visual mode held longer than 90 seconds; captions covering a dog's face; loudness not at YouTube's level.

**Build prompt for the premium layer**

```
Read section 14 of docs/BUILD_GUIDE.md. Add to the breed-doc pack: the story check for scripts (report only, never rewrite), the archive layer (Wikimedia Commons, Library of Congress, Internet Archive, museum open-access; public domain only, credited), 2.5D photo motion with Depth Anything V2 Small, the signature origin map, data/breed-scores.json with the five channel traits, ambience and music cues with ducking, and the quality gates. Run the story check on my test script and show me the report, then render the Rottweiler vs Cane Corso test with archive shots and 2.5D photos as a .bat file.
```
