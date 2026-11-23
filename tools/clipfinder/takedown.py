"""remove source <url or @handle>: log it, never use it again, delete its files,
and list every project that used it so those sections get replacement clips."""
from __future__ import annotations

import shutil

from .config import PROJECTS, PROXIES, write_json
from .records import add_takedown, all_sources, norm_handle, norm_url, save_source, source_dir, today


def remove_source(target: str, note: str = "") -> dict:
    entry = add_takedown(target, note)
    hits = []
    for rec in all_sources():
        match = ("url" in entry and norm_url(rec["url"]) == norm_url(entry["url"])) or \
                ("handle" in entry and norm_handle(rec.get("creator_handle")) == entry["handle"])
        if not match or rec.get("removed"):
            continue
        shot_ids = list(rec.get("shots", []))
        d = source_dir(rec["source_id"])
        for sub in ("shots", "segments"):
            shutil.rmtree(d / sub, ignore_errors=True)
        for f in d.glob("raw.*"):
            f.unlink()
        for sid in shot_ids:
            (PROXIES / f"{sid}.mp4").unlink(missing_ok=True)
        rec.update({"removed": True, "removed_date": today(), "removed_reason": note or "takedown request"})
        save_source(rec)  # the record stays, so it is never downloaded again
        hits.append({"source_id": rec["source_id"], "shots": shot_ids})

    affected = []
    removed_ids = [h["source_id"] for h in hits] + [s for h in hits for s in h["shots"]]
    if PROJECTS.exists() and removed_ids:
        for p in PROJECTS.glob("*/**/*.json"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            used = sorted({i for i in removed_ids if i in text})
            if used:
                project = p.relative_to(PROJECTS).parts[0]
                affected.append({"project": project, "file": str(p), "uses": used})
                write_json(PROJECTS / project / "needs_rerender.json",
                           {"date": today(), "reason": f"takedown of {target}", "remove": used})
    return {"entry": entry, "removed_sources": hits, "affected_projects": affected}
