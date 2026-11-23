# Clip finder

Finds dog clips online, checks them, cuts them into short shots, tags what the dog is doing, groups shots by individual dog, and writes the credits. BUILD_GUIDE section 8 (Prompts 4 and 8).

Run everything from the project folder with the `clipfinder` launcher.

## Find clips

    clipfinder find --subject "golden retriever" --run golden-test

The report goes to `out/clipfinder/<run>/`:

- `report.html`: open it in a browser. It shows the contact sheets, tag counts, searches used, picks and credits.
- `report.md`: the same report as text.
- `contact_sheets/*.jpg`: thumbnail grids. A green circle marks the estimated head point and a yellow box marks the dog.
- `credits.txt`: credits for the example picks, ready to paste into a description. `credits_all_found.txt` lists every clip found.
- `picks.json`, `run.json`, `run.log`: details.

Useful options: `--lanes serper youtube vimeo stock links` (choose lanes), `--serper-budget 150`, `--no-cc-first`, `--youtube-tags head_tilt yawn`.

## The lanes

| Lane | Where | How |
|---|---|---|
| Serper | Instagram, TikTok, Pinterest | Google search through Serper, e.g. `site:tiktok.com golden retriever head tilt`. Results are grouped by creator. The creators with the most posts become main-dog candidates and get a second round of searches on their own account. Every query is cached and counted against the budget. |
| YouTube | YouTube | Official API, Creative Commons videos first. Thumbnails are checked by CLIP, then a 144p preview is split into shots and ranked against the tag. Only the best segments (8 s max, 3 per video) are downloaded in full quality. |
| Vimeo | Vimeo | Official API, Creative Commons only. Only licenses that allow commercial use and edits are kept (CC BY, CC BY-SA, CC0). Non-commercial (NC) and no-derivatives (ND) licenses are skipped. |
| Stock | Pixabay, Coverr | POV cutaways (empty bowl, door, treat jar...). Premium and AI-generated Coverr clips are skipped. |
| Links | anything | URLs you paste into `clips-inbox/links.txt`, then `clipfinder import-links`. |

## What happens to every download

1. **Never-use check** (`sources.json` and `takedowns.json`): viral licensing companies, TV and news, "contact for licensing" descriptions and removed creators are skipped.
2. **Creator check**: no creator handle means it cannot be credited, so it is dropped.
3. **Shot splitting** (PySceneDetect): cut at scene changes, shots of 1 to 8 seconds, at most 6 per post.
4. **Real-dog check** (CLIP): cartoons, AI images, slideshows, talking heads and news are dropped.
5. **Text and watermark check** (EasyOCR): any shot with a watermark, @handle or burned-in caption is skipped. Nothing is ever blurred, cropped or cleaned.
6. **Dog box and head track** (Mask R-CNN): the dog's box and estimated head point for every frame, smoothed, plus one mask for freeze-frames.
7. **Mouth movement** (optical flow): a score for licks, yawns, chews and barks.
8. **Tags** (CLIP): stare, side_eye, head_tilt, yawn and the rest of the pack's list.
9. **Files**: the shot (`library/clips/<source>/shots/<shot>.mp4`), a draft proxy (`cache/proxies/`), a thumbnail, a mask and a `<shot>.json` with all of the above.

Then the run removes duplicates (the same video reposted elsewhere) and groups shots by individual dog. It groups by creator account first, then by appearance, so two look-alike dogs from different accounts are never treated as the same character.

## Downloads and platforms

No logins, no cookies, an honest user agent, and a pause between requests. If a platform shows a bot check, a captcha or "sign in to confirm you're not a bot", that platform stops for the rest of the run and the report says so. If five downloads in a row fail, the platform also stops. Instagram often needs a login, so expect it to stop. Use `clips-inbox/links.txt` for anything you want that could not be fetched.

## Takedowns

    clipfinder remove-source "@creatorhandle" --note "asked by DM on 2026-11-23"
    clipfinder remove-source "https://www.tiktok.com/@x/video/123"

This logs the request in `takedowns.json`, deletes the files, keeps a "removed" record so the clip is never downloaded again, and marks every project that used it with `needs_rerender.json`. Automatic re-rendering arrives with the renderer (Prompt 9).

## Sounds and music

    clipfinder sfx      # builds library/sfx/ with pop_tick, whoosh_soft, bass_drop, record_scratch, vine_boom, ding, cartoon_boing, heartbeat
    clipfinder music    # imports tracks listed in assets-inbox/music/tracks.txt

Each sound comes from the first source available: your own file in `assets-inbox/sfx/` (listed in `sounds.txt`), then Freesound CC0 (only if `FREESOUND_API_KEY` is in `.env`), then the engine's own synthesized sound. Every sound and track gets a source and license record (`sfx.json`, `music.json`).

## Where things live (all on D:)

- `library/`: kept shots, source records, sfx and music
- `cache/search/`: saved API answers, so a query is never paid for twice
- `cache/footage/previews/`: 144p previews
- `cache/proxies/`: draft proxies
- Models: `D:\dev-cache` (huggingface, torch, easyocr)
