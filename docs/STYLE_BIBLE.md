# Style Bible: the "Field Archive" look

The channel's one look, for every breed documentary. We don't copy dog channels. We take the best
techniques from top documentary channels in other niches and bend them into breed documentaries.

Research: Gemini watched the first 8 minutes of six reference videos by URL (no download) on
2026-11-25. Its full notes are in `docs/style-research/`; the script is `tools/styleref/analyze.py`.

| # | Channel | What we studied | Notes |
|---|---|---|---|
| 1 | MagnatesMedia | Storytelling, moving archive photos | `style-research/1-magnatesmedia.md` |
| 2 | Dodford | Cinematic pacing, sound design | `style-research/2-dodford.md` |
| 3 | LEMMiNO | Premium typography, restraint | `style-research/3-lemmino.md` |
| 4 | Johnny Harris | Animated maps | `style-research/4-johnny-harris.md` |
| 5 | Dodford (breakdown) | His own editing techniques | `style-research/5-dodford-breakdown.md` |
| 6 | Johnny Harris (workflow) | His own map workflow | `style-research/6-johnny-harris-maps.md` |

---

## 1. The look in one paragraph

Every breed is treated like a **case file in an archive**. Footage is real, graded like one warm,
slightly faded film stock, and kept quiet. Small type sits on its dark side and lets the dog lead
(LEMMiNO). Data is **printed in ink on paper**: charts on a sheet lying on a dark table, maps on old
paper stock, rank numbers like an index entry. This takes Johnny Harris's tactile maps and Magnates'
evidence pages without their loudness. There is one signal colour, **archive red**, used for ticks,
underlines, the map ring and the leading breed. Type is an **editorial serif** for names, titles and
numbers, and a **typewriter-style mono** for labels, units and sources.

What we never do: neon, glow, bold condensed "YouTube" type, glitch transitions, flying cash,
comic-book art, fake 3D, emoji graphics, or Magnates' orange-on-black glowing captions.

## 2. The system

| Part | Rule |
|---|---|
| Title / name font | **Newsreader** (serif, OFL), sentence case exactly as the script writes it, display optical size, tight tracking |
| Number font | Newsreader Light, lining tabular figures (digits never jitter) |
| Label / unit / source font | **IBM Plex Mono** Medium (OFL), spaced capitals |
| Dark side | warm black `#0F0D0A`, paper-white text `#EDE6D8`, muted `#A69D8D` |
| Paper side | paper `#E4DAC6` with the generated paper texture, ink `#1A1612` |
| Signal colour | archive red `#B23A28`, the only bright colour |
| Breed inks (comparisons) | red, slate blue `#3F6275`, olive, umber, plum, teal: printing inks, never neon |
| Highlighter | warm marker, multiplied so the paper shows through |
| Footage grade | one warm faded stock: lower saturation, warm highlights, blacks lifted to warm black, no teal |
| Finish | film grain on every frame, soft vignette, light leak only as a faint edge burn on chapter cards |
| Index rule | a short red tick followed by a hairline: the channel's recurring mark under names |
| Motion | every element type keeps its own move (`shared/motion.tsx`): lines rise from a mask, labels wipe, figures drop and lock (units ride with them), rules draw, cards come forward, highlights sweep, ink marks draw along their path |

## 3. Each technique and how we bend it

### MagnatesMedia

| Their technique | Our breed-doc version |
|---|---|
| Rise-and-fall biography arc with chapter cards ("A sickly start", "The railroad magnate") | **A breed's history arc**: origin, rise (the job it was bred for), near-extinction or fall, comeback, the breed today. Chapters are named like story beats, set on our chapter card. |
| Hook = montage of keywords, then the title and a quote (0:00–0:38) | Hook = 15–30 s of the breed's most striking real moments, with one script question set in serif, then the title. **No** fire particles, cash or glow. |
| Archive photos cut out and moved in 2.5D | `photo_motion` (Photo25D): old breed-club photos, paintings and stud-book plates, split into depth layers with a slow push. |
| Torn-paper "evidence" folders (01:10) | Old kennel-club documents, stud books and breed standards shown on the paper sheet, with the **highlighter sweep** over the exact words the narrator reads. |
| Animated route on an antique map (01:28) | The breed's spread: a red ink route drawn on the paper map (e.g. Roman armies carrying the Rottweiler's ancestors north). |
| Flowchart of a deal (04:01) | Bloodline flow: ancestor breeds → crosses → the modern breed, as ink boxes and lines on paper. |
| Music changes with each act (melancholy strings for tragedy, driving brass for growth) | Score follows the history arc: quiet for origins, building for the rise, sparse for the decline. |
| Deep hits on every chapter reveal | One soft low hit on a chapter card. Not on every text landing. |

### Dodford

| Their technique | Our breed-doc version |
|---|---|
| "Contrast creates focus": cutting between opposite moods (breakdown 03:12, 04:15) | Versus videos cut hard between the two breeds doing the same thing (both sprinting, both guarding, both with children), so the comparison is felt, not just told. |
| Bookending: open on a clip or question, repeat it at the end (breakdown 07:27) | Every video opens on one question ("Which one would you trust with your kids?") over one shot, and the last scene answers it over the **same shot**. |
| "It's not about speed, it's how effective the cuts are" | Hook cuts run at 0.5–1.2 s. The body slows to 2.5–4 s per shot so facts can land. We cut to the narration's stresses, not a fixed rhythm. |
| Match cuts between archive and film (02:48) | Match cuts between eras: a 1900s breed photo to modern footage in the same pose. |
| Serif chapter titles with an underline that wipes on (01:00) | Our chapter card: mono kicker plus serif title, with a red ink underline drawing left to right. |
| Typewriter keys, projector clicks, shutter sounds on reveals | Paper, pen and typewriter foley for paper graphics; a shutter click when an archive photo appears. |
| Grain, halation and edge burns tie mixed sources together | One grade plus grain on everything, so phone clips, stock and archive look like one film. |

### LEMMiNO

| Their technique | Our breed-doc version |
|---|---|
| Strictly controlled dark palette with one alert colour | Warm black, paper and one archive red. Red marks what matters (the leading value, the origin country). |
| Small, clean labels anchored to what they name; wide-tracked caps; mono for data | Breed card: small mono country line, serif name, facts as figures with mono units. **No boxes or panels** on footage. |
| Monospaced readouts for precise numbers | Units, sources and measurement labels in mono. Big figures in serif. |
| Nouns land exactly on their visual ("Penang Island" at 04:08) | The planner times each label to the word in the voiceover that names it (already part of beat timing). |
| Dip to black with a sub-bass pulse as a chapter mark (03:21) | Chapter card on warm black with a faint edge burn. |
| Silence before the key moment (02:32) | Drop the music for a beat before a rank reveal or the versus verdict. |
| Avoids lens flares, 3D box turns and loud brass hits | Our "never" list (section 1). |

### Johnny Harris

| Their technique | Our breed-doc version |
|---|---|
| Animated maps are the signature (35% of the video) | `origin_map` is our signature scene: a printed paper map, sea as darker paper, borders in ink, the origin country **hatched in red** with a hand-drawn **red pen ring**, and the name in serif italic. |
| Year-to-year map comparison (1800 → 1914 at 00:18) | A breed's spread over time: the countries where it is common, then vs now (only years and figures from the script). |
| Vector maps so zooms stay sharp (workflow 06:10, 07:01) | Our map is code-drawn vector (Natural Earth, public domain), so it zooms from the world to a country without blur. |
| Land, water and border colours set globally (workflow 07:04–07:58) | One map palette in `theme.ts` (`land`, `sea`, `landLine`) for every map on the channel. |
| Paper texture, sepia and grain over the maps | The generated paper texture, multiplied over the whole map, with worn warm edges. |
| Highlighter bars under quote text (02:40) | The highlighter sweep behind key words and the winning figure. |
| Portrait badges pinned on the map (06:26) | Later: a small circular breed photo pinned to its origin. |
| Tactile hands-and-paper studio anchor | We are faceless, so the **sheet lying on a dark table** stands in for the desk: data scenes feel like documents on a table, not screens. |
| Paper rustle, unroll and snap foley | The SFX step maps paper sounds to paper scenes. |

## 4. How the six style frames use it

| Frame | Field Archive treatment |
|---|---|
| Breed card | Graded footage. Mono country line with a small muted flag, big serif name, red index rule, temperament words in mono, facts as serif figures with mono units, no box. |
| Stat bars | A printed sheet on a dark table: serif title, mono source, ink bars on ruled tracks with unlabelled ticks, highlighter on the leading figure. |
| Versus split | Two films split straight down the middle by a thin dark gutter (no slant), "vs" printed on a small paper tag, mono round title, serif names, tally strokes for rounds won. |
| Rank reveal | A catalogue page: huge light serif figure with a red "#"; the footage opens from the right and lies over the paper; the name sits under a red index rule. |
| Origin map | A printed paper map: red hatch, red pen ring, ink leader line, serif italic country name, breed name in red mono. |
| Chapter card | Warm black, mono kicker, serif title, red ink underline, faint edge burn. |

## 5. Power mode (versus rounds, rank reveals, final verdicts)

The channel's titles are aggressive ("who would win", "strongest bite force"), so those moments must
hit. Power mode is the same channel, turned up. It is not a second style.

| Shared with Field Archive | Changes in power mode |
|---|---|
| Palette: warm black, paper white, archive red | Headlines and big figures in **Barlow Condensed ExtraBold** capitals (OFL, already in `public/fonts`) |
| Footage grade, grain, vignette | **Hard cuts**: graphics are on screen from their first frame (no slides, wipes or rises) |
| Mono labels (round titles) | **Punch-in** on the footage at the hit frame: a cut from 1.0 to 1.18, then a slow creep (no bounce) |
| One signal colour | Red used as solid blocks: the "vs" block and the winner's band |
| No neon, no glow, no scale pops on graphics | **Bass hit** (`bass_drop`) on the hit frame, cued automatically |

Where each mode goes:

| Moment | Mode |
|---|---|
| Hook, origins, history, maps, breed cards, stat charts, chapter cards | Field Archive |
| Versus intro (presenting the two breeds) | Field Archive (`versus_split`, default) |
| Versus **round result** | Power (`versus_split` with `mode: "power"`): the winner's half punches in, the loser goes grey, a red band slams in under the winner's name |
| **Rank reveal** | Power (the default for `rank_reveal`): the rank in huge condensed type on black, then a hard cut to punched-in footage |
| **Final verdict** | Power (to build next: `final_board` gets `mode: "power"`) |

Sound: a power round result gets `bass_drop` instead of the archive `ding`. A power rank reveal has
no whoosh (it is a hard cut), just `bass_drop` on the reveal.

## 6. Rules that still apply

- **Words come from the script.** No invented labels; the "#" and units are the script's own.
- Numbers only as the script writes them. The chart's ticks have no numbers.
- Never another breed as a fallback: a breed without footage gets the dark name plate.
- Fonts and overlays are free-licensed and listed in `public/overlays/LICENSES.md`.
- New looks are approved as still style frames before they are animated.
