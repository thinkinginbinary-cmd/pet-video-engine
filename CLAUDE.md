# dog-video-engine

## Project summary

A Script-to-Video Engine that turns a human-written script and a human voiceover into a finished 15-minute YouTube video (1920x1080, 30 fps), edited in a fast, high-retention style. The channel's main format is **breed documentaries** (rankings, versus, lists, buyer guides) narrated by the owner. The channel is faceless: footage is other creators' dog clips found online (YouTube, Instagram, TikTok, Pinterest), plus archives and stock, each credited to its creator and removable on request.

Pipeline: ingest → align (faster-whisper) → plan (Claude, JSON validated by Zod) → match clips → fetch b-roll and sound → validate → render (Remotion) → report (beat report, credits, judgement calls, suggested changes).

The main pack is **breed-doc** (`src/packs/breed-doc/`, BUILD_GUIDE section 13). The **talking-dog** pack (`src/packs/talking-dog/`) stays for later; breed-doc reuses its captions, punch-ins, freeze-frames, SFX and fallbacks. The full spec is in `docs/BUILD_GUIDE.md`. Read the relevant section before building anything.

The owner is not a developer. Build only what the current prompt asks, explain results in plain language, give a recommendation first when a decision is needed, and commit after every working step.

## Hard rules

- **The model plans, code draws.** The planner outputs JSON that matches Zod schemas. It never writes rendering code. The same project file always renders the same video.
- **Words come from the script.** Every caption, thought bubble and on-screen word must appear in the script. The planner may choose which words get emphasis only if the script marks none in that line. Test content is labelled "Test fixture" on screen. Exception: printed place names on maps (neighbouring countries, from the bundled map data) don't need to be in the script.
- **A clip shows what its tags say.** In single-dog mode every clip of the main dog must be the same dog (checked by appearance clustering); never mix look-alike dogs as one character. POV cutaways must match the line (no full bowl when the dog complains it is empty).
- **The engine knows nothing about dogs.** Niche look, components, prompts, tags and rules live in the packs (`src/packs/breed-doc/`, `src/packs/talking-dog/`). Engine folders (core, render, lib, planner, align) never mention a niche.
- **Components are props-only.** No network or file reads during render. Tracking data, masks and clip metadata are precomputed into JSON and image files before rendering. Each beat animates from its own duration and frame.
- **Every file has a source record:** platform, URL, creator handle, date found and license if any. Export is blocked if any clip lacks a creator credit.
- **Never contact creators.** No DMs, emails or comments to creators, and no drafting of such messages. There are no permission steps in the pipeline; credit plus takedown-on-request is the policy.
- **Clip segments are 5 seconds or less.** Every downloaded clip segment used in a video is at most 5 s (downloads, shot splitting, the planner, the validator and dog_clip all enforce it).
- **Search only what the script needs, within a time budget.** Shot targets come from the script: the seconds each breed is on screen, turned into shots, plus 50% (`src/packs/breed-doc/plan/shot_targets.py`); use what is already downloaded first. Every RUN-NEXT job has a time budget (default 90 minutes): when it runs out, searching stops and the job moves on with what it has. Never wait on one breed; a breed short of shots uses the fallback ladder (archive photo of the same breed with a clean camera move, else a breed card). Facebook pages whose videos are mostly text-overlay compilations are skipped (`cache/text_overlay_pages.json`).
- **Pacing: never a slideshow.** Something changes on screen every 3-5 s on average; no single shot over 6 s (8 s only for a slow moment the script asks for); at least 12 distinct shots in every minute; an archive image appears at most twice per chapter, each time a different crop. Archive images are broken into shots (wide, details) from their regions (`tools/archive/regions.py`), cut with location/object B-roll (`tools/broll/find.py`), annotations in the script's words, pull lines and diagrams (`src/packs/breed-doc/plan/shots.py`). The validator fails the video otherwise.
- **Takedown on request.** A creator or URL in takedowns.json is never used again, and "remove source" re-renders affected projects without it.
- **Watermarks are never removed, blurred or cropped out.** A clip with a watermark or burned-in text is skipped, not cleaned.
- **Never log in to any platform and never use cookies** (no owner's account, no throwaway account, no browser cookies, no cookie files). Public posts only; a post that needs a login is skipped and listed in the report.
- **Never bypass bot checks.** Honest user agent, paced requests. If a platform blocks, stop that platform for the run and use the manual inbox. Exception, YouTube: a bot check pauses YouTube for 30 minutes (saved in `cache/platform_pauses.json`) while every other source keeps running; YouTube is used again after that (a second bot check in the same run stops it until the next run). Never work around a bot check, Cloudflare challenge or "sign in to confirm you're not a bot" message: log it, pause or stop that source, and report it. Waiting is the only response.
- **Sharp footage for hero moments.** Every shot gets a sharpness score. Hero moments (hook, breed cards, rank reveals, #1, versus winner) use only sharp clips at 1080p or better for the space they fill; softer clips go only in quick cuts or behind blur.
- **The right breed, the right numbers.** In breed videos a clip is used only after the breed check confirms the breed the line names; never show a different breed, even as a fallback. Every number on screen (bite force, weight, lifespan, scores) must appear in the script, and the report lists every bite-force figure for the owner to double-check.
- **Comparisons, never fights.** Versus videos compare traits. No dog-fight, attack or injury footage, ever.
- **Animal welfare and safety:** never use or plan anything that shows a dog hurt, scared, sick, in danger or eating something toxic, even as a joke. "Villain arc" jokes are fine; real harm is not.
- **Cinematic look in breed-doc.** Use the motion skills (`design-motion-principles`, `motion-design`, `motion-graphics`, `cinematic-camera`) for all breed-doc work. No cartoon dogs, icon scenes, emotion accents or emoji-style graphics; no neon, glow or generic scale pops. Fallbacks are `photo_motion` (the whole flat photo with a slow push or pan toward the dog) or `type_plate` (type over blurred footage of the same breed). Photos are never cut out into depth layers and never get a fake focus pull: that left a smeared halo around the dog (owner, 2 Dec 2026). Card titles and figures always fit inside their card. Every frame gets the finishing layer (grain, vignette; grade on footage; light leaks only on chapter cards). Each element type keeps its own move (`shared/motion.tsx`). Overlays and fonts must be free-licensed and listed in `public/overlays/LICENSES.md`. New looks are approved as still style frames before they are animated.
- No likenesses of real people drawn by code, no third-party logos or brand names added on screen, no copyrighted characters in overlays.
- Build only what the current prompt asks. Use the installed Remotion skills whenever they apply.
- **Commit after every working step.**
- **All big files go on D:, never C:.** The C: drive is nearly full. Clips, footage caches, proxies, models, renders and Python virtual environments stay inside `D:\YT-Channel` (in this project: `library/`, `cache/`, `out/`, `align/.venv`, `tools/.venv`, all gitignored). Download caches use `D:\dev-cache` through user environment variables: `HF_HOME`, `TORCH_HOME`, `PIP_CACHE_DIR`, `npm_config_cache`, plus the pnpm store at `D:\dev-cache\pnpm-store`. Remotion temp files go to `cache/tmp` (set in `remotion.config.ts`). Before using any new tool, check where it downloads or caches files and point it at D:. Never default to `%TEMP%`, `%USERPROFILE%` or AppData for large outputs.

## Script format

The owner writes scripts in a light markup so comic timing is his, not the planner's. Everything is optional except speaker tags; a line with no tag belongs to the dog.

| Markup | Meaning | Example |
|---|---|---|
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

Bracketed cues are visual or sound instructions and are never spoken. The parser warns, it does not fail, on unknown brackets, and lists them under "Suggested changes". If the voiceover is one file containing both voices, speaker tags in the script decide who is speaking; no voice detection is needed.

## Stack

| Job | Tool | Notes |
|---|---|---|
| Renderer | Remotion, TypeScript, pnpm | Official Remotion agent skills installed for Claude Code |
| Schemas | Zod | Each component's schema is its prop schema and the planner's output contract |
| Alignment | Python 3.10+, faster-whisper | small.en for timing; medium.en if captions drift. Captions depend on this, so check sync carefully |
| YouTube search | Official YouTube Data API v3 (free key) | A main source: all licenses; Creative Commons wins only when quality is equal. Downloads paced to about 1 a minute, at most 60 a run, preview then segment-only |
| Downloads | yt-dlp (updated before every run) | Public YouTube, Instagram, TikTok, Pinterest, Reddit, Dailymotion and Facebook posts; segment-only where possible; never logs in, never uses cookies; posts that need a login are skipped |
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
| Breed second check | Gemini API (free tier), Flash-Lite models only (the main model is kept for style research) | After the local CLIP checks, in many_dogs mode: confirms the breed, welfare (no aggression, injury, distress), no on-screen text, real footage, and tags. Paced, daily cap, answers cached in cache/gemini; falls back to a lighter model when one is busy |
| Instagram, TikTok, Pinterest, Reddit, Dailymotion, Facebook search | Serper API (Google search results) | site: queries per tag and per creator (Reddit: the breed's subreddits from the pack); cached; per-video query budget |

Keys are never printed or logged. Keys live in `.env` (SERPER_API_KEY, YOUTUBE_API_KEY, PEXELS_API_KEY, PIXABAY_API_KEY, FREESOUND_API_KEY, GEMINI_API_KEY), which is always gitignored. Restrict the YouTube key in Google Cloud to the YouTube Data API only. Python environments live in `align/.venv` and `tools/.venv`, rebuilt from requirements files, never committed.
