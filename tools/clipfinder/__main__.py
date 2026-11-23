"""Clip finder commands. Run from the project folder:

  tools/.venv/Scripts/python -m clipfinder find --subject "golden retriever" --run golden-test
  tools/.venv/Scripts/python -m clipfinder report --run golden-test
  tools/.venv/Scripts/python -m clipfinder import-links
  tools/.venv/Scripts/python -m clipfinder credits --sources tiktok-123 youtube-abc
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

    r = sub.add_parser("report", help="rebuild contact sheets, picks and credits for a run")
    r.add_argument("--run", required=True)

    rc = sub.add_parser("recheck", help="re-run the current checks on saved downloads (after rules change)")
    rc.add_argument("--lanes", nargs="*", default=[], help="e.g. pixabay coverr serper (default: all)")
    rc.add_argument("--run", default="recheck")

    sub.add_parser("import-links", help="import the URLs in clips-inbox/links.txt")

    c = sub.add_parser("credits", help="credits.txt for given source ids")
    c.add_argument("--sources", nargs="+", required=True)
    c.add_argument("--title", default="")

    rm = sub.add_parser("remove-source", help="takedown: never use this URL or creator again")
    rm.add_argument("target", help="post URL or creator @handle")
    rm.add_argument("--note", default="")

    sub.add_parser("sfx", help="build library/sfx with the fixed sound names")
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
    elif a.cmd == "report":
        from .report import build_report

        print("Report:", build_report(a.run, a.pack, Settings()))
    elif a.cmd == "recheck":
        from .report import build_report
        from .run import recheck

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
    elif a.cmd == "sfx":
        from .sound import build_sfx

        build_sfx(a.pack)
    elif a.cmd == "music":
        from .sound import import_music

        import_music(a.pack)


if __name__ == "__main__":
    sys.exit(main())
