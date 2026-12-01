"""credits.txt: every creator's handle, platform and link, grouped by creator,
ready to paste into the YouTube description. Refuses (blocks export) if any
used clip has no creator credit."""
from __future__ import annotations

from collections import defaultdict

PLATFORM_NAME = {"wikimedia": "Wikimedia Commons", "tiktok": "TikTok", "instagram": "Instagram", "pinterest": "Pinterest", "youtube": "YouTube",
                 "vimeo": "Vimeo", "pexels": "Pexels", "pixabay": "Pixabay", "coverr": "Coverr", "reddit": "Reddit", "dailymotion": "Dailymotion",
                 "facebook": "Facebook", "other": "Web"}


class MissingCredit(Exception):
    pass


def build_credits(sources: list[dict], title: str = "") -> str:
    missing = [s["source_id"] for s in sources if not s.get("creator_handle")]
    if missing:
        raise MissingCredit("Export blocked: no creator credit for " + ", ".join(missing))
    by_creator = defaultdict(list)
    for s in sources:
        by_creator[(s["platform"], s["creator_handle"])].append(s)
    lines = [f"CREDITS{(' - ' + title) if title else ''}", "",
             "Clips in this video belong to their creators. Thank you! If you are a creator and want a clip removed,",
             "message the channel and it will be taken out.", ""]
    free = ("pexels", "pixabay", "coverr", "wikimedia")
    footage = [(k, v) for k, v in by_creator.items() if k[0] not in free]
    stock = [(k, v) for k, v in by_creator.items() if k[0] in free]
    if footage:
        lines.append("Dog clips:")
        for (platform, handle), recs in sorted(footage, key=lambda kv: (-len(kv[1]), kv[0][1].lower())):
            name = recs[0].get("creator_name")
            who = (f"@{handle.lstrip('@')}" if platform in ("tiktok", "instagram", "pinterest")
                   else f"u/{handle.removeprefix('u/')}" if platform == "reddit" else handle)
            if name and name.lower() != handle.lower().lstrip("@"):
                who += f" ({name})"
            lic = {r.get("license") for r in recs if r.get("license")}
            lic_s = f" - license: {', '.join(sorted(lic))}" if lic else ""
            lines.append(f"- {who} on {PLATFORM_NAME.get(platform, platform)}{lic_s}")
            for r in recs:
                lines.append(f"    {r['url']}")
        lines.append("")
    if stock:
        lines.append("Stock and free-license footage and photos:")
        for (platform, handle), recs in sorted(stock, key=lambda kv: kv[0]):
            who = recs[0].get("creator_name") or handle
            lines.append(f"- {who} on {PLATFORM_NAME.get(platform, platform)} ({recs[0].get('license')})")
            for r in recs:
                lines.append(f"    {r['url']}")
        lines.append("")
    return "\n".join(lines)
