"""Clip finder commands. Run from the project folder:

  tools/.venv/Scripts/python -m clipfinder find --subject "golden retriever" --run golden-test
  tools/.venv/Scripts/python -m clipfinder report --run golden-test
  tools/.venv/Scripts/python -m clipfinder --pack breed-doc find-breeds rottweiler cane_corso --run rvc-1
  tools/.venv/Scripts/python -m clipfinder compare-creators tiktok:@one tiktok:@two --run compare-1
  tools/.venv/Scripts/python -m clipfinder find-creator tiktok:@one --run one-1 --target 80
  tools/.venv/Scripts/python -m clipfinder import-links
  tools/.venv/Scripts/python -m clipfinder --pack breed-doc recheck --rejected-for safety --from-run cc-1 --run cc-1-safety
  tools/.venv/Scripts/python -m clipfinder credits --sources tiktok-123 youtube-abc
  tools/.venv/Scripts/python -m clipfinder reject pinterest-123_01 --reason "text on screen"
  tools/.venv/Scripts/python -m clipfinder remove-source "@somecreator" --note "asked by email"
  tools/.venv/Scripts/python -m clipfinder sfx
  tools/.venv/Scripts/python -m clipfinder music
"""
from __future__ import annotations

import argparse
import json
import sys

from .config import Settings

ALL_LANES = ["links", "serper", "youtube", "vimeo", "stock"]


def main(argv=None):
    # Titles and handles can hold emoji or other scripts; a cp1252 console or pipe must not crash the run.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="clipfinder")
    ap.add_argument("--pack", default="talking-dog")
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("find", help="search all lanes, download, check and tag clips, then report")
    f.add_argument("--subject", required=True, help='what to search for, e.g. "golden retriever"')
    f.add_argument("--run", required=True, help="a name for this run (report goes to out/clipfinder/<run>)")
    f.add_argument("--lanes", nargs="+", default=ALL_LANES, choices=ALL_LANES)
    f.add_argument("--serper-budget", type=int, default=Settings.serper_queries_per_video)
    f.add_argument("--no-cc-first", action="store_true")
    f.add_argument("--posts-per-tag", type=int, default=Settings.posts_per_tag_per_platform)
    f.add_argument("--main-dog-posts", type=int, default=Settings.main_dog_posts)
    f.add_argument("--youtube-tags", nargs="*", default=[])
    f.add_argument("--youtube-per-tag", type=int, default=Settings.youtube_videos_per_tag)
    f.add_argument("--vimeo-videos", type=int, default=Settings.vimeo_videos)
    f.add_argument("--povs", nargs="*", default=[], help="only these POV cutaways (default: all)")
    f.add_argument("--stock-per-pov", type=int, default=Settings.stock_per_pov)
    f.add_argument("--stock-tries", type=int, default=Settings.stock_tries_per_query)

    cc = sub.add_parser("compare-creators", help="sample each creator's public posts and compare them")
    cc.add_argument("creators", nargs="+", help="platform:@handle, e.g. tiktok:@goldenbearollie")
    cc.add_argument("--run", required=True)
    cc.add_argument("--sample", type=int, default=10, help="posts per creator, spread across the profile")

    fc = sub.add_parser("find-creator", help="single-dog mode: search one creator's public posts only")
    fc.add_argument("creator", help="platform:@handle")
    fc.add_argument("--run", required=True)
    fc.add_argument("--target", type=int, default=80, help="main-dog shots wanted")
    fc.add_argument("--focus", nargs="*", default=None, help="tags to fill first (default: the pack's creatorTitleWords)")
    fc.add_argument("--per-tag", type=int, default=Settings.target_shots_per_tag)
    fc.add_argument("--max-posts", type=int, default=60)
    fc.add_argument("--pages", type=int, default=3, help="Google result pages per search (Instagram and others)")
    fc.add_argument("--links", default=None, help="text file of the creator's post links (one per line), used first")

    fb = sub.add_parser("find-breeds", help="many_dogs mode: find clips per breed, each checked as that breed")
    fb.add_argument("breeds", nargs="+", help="breed keys from the pack, e.g. rottweiler cane_corso")
    fb.add_argument("--run", required=True)
    fb.add_argument("--target", type=int, default=12, help="good shots wanted per breed (guide: 8 to 15)")
    fb.add_argument("--targets-file", default=None,
                    help="JSON {breed_key: shots} from src/packs/breed-doc/plan/shot_targets.py (script seconds + 50%%)")
    fb.add_argument("--budget-min", type=float, default=float(__import__("os").environ.get("JOB_MINUTES_LEFT") or 90),
                    help="time budget for the whole run (default: what the RUN-NEXT job has left, else 90 min)")
    fb.add_argument("--lanes", nargs="+", default=["stock", "wikimedia", "serper", "youtube"],
                    choices=["wikimedia", "stock", "serper", "youtube"],
                    help="serper = Instagram, Pinterest, Reddit, Dailymotion, Facebook via Google results; "
                         "youtube = official API search, paced (1 a minute, max 60 a run)")
    fb.add_argument("--max-downloads", type=int, default=30, help="per breed, all sources except YouTube (YouTube: max 60 a run)")

    r = sub.add_parser("report", help="rebuild contact sheets, picks and credits for a run")
    r.add_argument("--run", required=True)

    rc = sub.add_parser("recheck", help="re-run the current checks on saved downloads (after rules change)")
    rc.add_argument("--lanes", nargs="*", default=[], help="e.g. pixabay coverr serper (default: all)")
    rc.add_argument("--run", default="recheck")
    rc.add_argument("--rejected-for", default=None,
                    help="only shots an earlier run rejected for this reason, e.g. safety (kept shots stay)")
    rc.add_argument("--from-run", nargs="+", default=[], help="the earlier runs to take those shots from")

    sub.add_parser("import-links", help="import the URLs in clips-inbox/links.txt")

    c = sub.add_parser("credits", help="credits.txt for given source ids")
    c.add_argument("--sources", nargs="+", required=True)
    c.add_argument("--title", default="")

    rm = sub.add_parser("remove-source", help="takedown: never use this URL or creator again")
    rm.add_argument("target", help="post URL or creator @handle")
    rm.add_argument("--note", default="")

    rj = sub.add_parser("reject", help="reject shots by hand after review (never kept or picked again)")
    rj.add_argument("shots", nargs="+", help="shot ids, e.g. pinterest-960181583046579092_01")
    rj.add_argument("--reason", default="rejected on review")

    sub.add_parser("sfx", help="build library/sfx with the fixed sound names")
    qa = sub.add_parser("quality", help="sharpness score for every kept shot (adds what is missing)")
    qa.add_argument("--all", action="store_true", help="score every shot again, not just the ones without a score")
    sub.add_parser("music", help="import music from assets-inbox/music")

    a = ap.parse_args(argv)
    if a.cmd == "find":
        from .report import build_report
        from .run import find

        s = Settings(serper_queries_per_video=a.serper_budget, youtube_cc_first=not a.no_cc_first,
                     posts_per_tag_per_platform=a.posts_per_tag, main_dog_posts=a.main_dog_posts,
                     youtube_tags=a.youtube_tags, youtube_videos_per_tag=a.youtube_per_tag, vimeo_videos=a.vimeo_videos,
                     povs=a.povs, stock_per_pov=a.stock_per_pov, stock_tries_per_query=a.stock_tries)
        find(a.pack, a.subject, a.run, s, a.lanes)
        print("Report:", build_report(a.run, a.pack, s))
    elif a.cmd == "compare-creators":
        from .creators import compare

        res = compare(a.pack, a.creators, a.run, a.sample, Settings())
        print(json.dumps(res, indent=2))
    elif a.cmd == "find-creator":
        from .config import load_pack
        from .creators import find_creator
        from .report import build_report

        words = load_pack(a.pack).get("creatorTitleWords", {})
        focus = a.focus if a.focus is not None else [k for k in words if not k.startswith("_")]
        s = Settings()
        find_creator(a.pack, a.creator, a.run, s, target_shots=a.target, focus=focus, per_tag=a.per_tag,
                     max_posts=a.max_posts, pages=a.pages, links=a.links)
        print("Report:", build_report(a.run, a.pack, s))
    elif a.cmd == "find-breeds":
        from .breeds import breed_report, find_breeds

        targets = None
        if a.targets_file:
            import json as _json
            from pathlib import Path as _P
            targets = _json.loads(_P(a.targets_file).read_text(encoding="utf-8"))["targets"]
        find_breeds(a.pack, a.breeds, a.run, Settings(), target=a.target, lane_names=a.lanes,
                    max_downloads=a.max_downloads, targets=targets, budget_min=a.budget_min)
        print("Report:", breed_report(a.run, a.pack))
    elif a.cmd == "report":
        from .report import build_report

        print("Report:", build_report(a.run, a.pack, Settings()))
    elif a.cmd == "recheck":
        from .report import build_report
        from .run import recheck

        if a.rejected_for:
            from .run import recheck_rejected

            recheck_rejected(a.pack, a.from_run, a.rejected_for, a.run, a.lanes)
        else:
            recheck(a.pack, a.lanes, a.run)
        print("Report:", build_report(a.run, a.pack, Settings()))
    elif a.cmd == "import-links":
        from .report import build_report
        from .run import find

        find(a.pack, "", "links-inbox", Settings(), ["links"])
        print("Report:", build_report("links-inbox", a.pack, Settings()))
    elif a.cmd == "credits":
        from .credits import build_credits
        from .records import load_source

        print(build_credits([load_source(s) for s in a.sources], a.title))
    elif a.cmd == "remove-source":
        from .takedown import remove_source

        res = remove_source(a.target, a.note)
        print(json.dumps(res, indent=2))
        if res["affected_projects"]:
            print("These projects used it and are marked needs_rerender.json. Re-rendering arrives with the renderer (Prompt 9).")
    elif a.cmd == "reject":
        from .records import add_rejects

        added = add_rejects(a.shots, a.reason)
        print(f"Rejected {len(added)} shot(s): {', '.join(added) or '(all were already rejected)'}")
        print("Run 'clipfinder report --run <name>' to rebuild a report without them.")
    elif a.cmd == "quality":
        from .library import score_quality

        score_quality(redo=a.all)
    elif a.cmd == "sfx":
        from .sound import build_sfx

        build_sfx(a.pack)
    elif a.cmd == "music":
        from .sound import import_music

        import_music(a.pack)


if __name__ == "__main__":
    sys.exit(main())
