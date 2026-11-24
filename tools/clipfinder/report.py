"""Run report: main-dog candidates (contact sheets), thin tags, queries used, picks with reasons, credits."""
from __future__ import annotations

import html
from collections import Counter
from pathlib import Path

from . import library
from .config import OUT, load_pack, read_json, write_json
from .credits import build_credits
from .records import load_source
from .sheets import contact_sheet


def build_report(run_id: str, pack_name: str, settings) -> Path:
    rdir = OUT / "clipfinder" / run_id
    run = read_json(rdir / "run.json")
    pack = load_pack(pack_name)
    tags = list(pack["tags"])
    pov_keys = [k for k in pack["pov"] if not k.startswith("_")]
    src_ids = set(run["sources"])
    shots = [m for m in library.load_catalog() if m["source_id"] in src_ids]
    n_dup = library.mark_duplicates(shots) if shots else 0
    clusters = library.cluster_subjects(shots) if shots else []
    library.save_catalog(library.load_catalog(), clusters)
    subj = [m for m in shots if m["kind"] == "subject" and not m.get("duplicate_of")]
    pov = [m for m in shots if m["kind"] == "pov" and not m.get("duplicate_of")]
    by_id = {m["shot_id"]: m for m in shots}

    sheets_dir = rdir / "contact_sheets"
    for old in sheets_dir.glob("*.jpg"):
        old.unlink()

    def lab(m):
        h = m["source"]["creator_handle"]
        return f"{m['shot_id'][-14:]} {m['duration']:.1f}s\n{', '.join(m.get('top_tags', [])[:2])} | {h}"[:90]

    sheets = []
    candidates = [c for c in clusters if len(c["shot_ids"]) >= 2][:4]
    for ci, c in enumerate(candidates):
        ids = c["shot_ids"] if ci == 0 else c["shot_ids"][:36]  # the top candidate gets every shot
        for k in range(0, len(ids), 36):
            part = f" (sheet {k // 36 + 1})" if len(ids) > 36 else ""
            p = contact_sheet([by_id[i] for i in ids[k:k + 36]],
                              f"Main-dog candidate {c['cluster_id']}: @{c['creator']} on {c['platform']} - "
                              f"{len(c['shot_ids'])} shots (look-alike check {c['tightness']:.2f}){part}",
                              sheets_dir / f"main_dog_{c['cluster_id']}{'_' + str(k // 36 + 1) if part else ''}.jpg",
                              label=lab)
            sheets.append((f"Main-dog candidate {c['cluster_id']} (@{c['creator']}, {c['platform']}){part}", p))
    others = [m for m in subj if m.get("cluster_id") not in {c["cluster_id"] for c in candidates}]
    for i in range(0, len(others), 36):
        p = contact_sheet(others[i:i + 36], f"Other dogs (side characters / many-dogs mode) {i // 36 + 1}",
                          sheets_dir / f"other_dogs_{i // 36 + 1}.jpg", label=lab)
        sheets.append((f"Other dogs, sheet {i // 36 + 1}", p))
    if pov:
        p = contact_sheet(pov, "Stock POV cutaways (Pixabay / Coverr)", sheets_dir / "pov_stock.jpg",
                          label=lambda m: f"{m['pov_key']}\n{m['source']['platform']} | {m['source']['creator_handle']}"[:90])
        sheets.append(("Stock POV cutaways", p))

    cov = library.tag_coverage(shots, tags)
    main = candidates[0]["cluster_id"] if candidates else None
    main_cov = {t: [i for i in ids if by_id[i].get("cluster_id") == main] for t, ids in cov.items()}
    thin = [t for t in tags if len(cov[t]) < settings.target_shots_per_tag]

    single = run.get("single_creator")  # one creator on purpose: the per-creator cap does not apply
    picks = library.pick(shots, tags, pov_keys, main, per_source=settings.max_segments_per_source,
                         per_creator=10**6 if single else settings.max_segments_per_creator)
    if picks:
        p = contact_sheet([pk["shot"] for pk in picks], "Example picks per tag and POV (with caps applied)",
                          sheets_dir / "picks.jpg",
                          label=lambda m: f"{next(pk['slot'] for pk in picks if pk['shot_id'] == m['shot_id'])}\n"
                                          f"{m['source']['creator_handle']}"[:90])
        sheets.append(("Example picks", p))

    pick_sources = [load_source(s) for s in dict.fromkeys(pk["shot"]["source_id"] for pk in picks)]
    credits_picks = build_credits(pick_sources, "example picks") if pick_sources else "(no picks)"
    lib_sources = [load_source(s) for s in dict.fromkeys(m["source_id"] for m in shots)]
    credits_all = build_credits(lib_sources, f"all clips found in run {run_id}") if lib_sources else "(none)"
    (rdir / "credits.txt").write_text(credits_picks, encoding="utf-8")
    (rdir / "credits_all_found.txt").write_text(credits_all, encoding="utf-8")

    reasons = Counter()
    checked, passed = Counter(), Counter()
    for line in (rdir / "run.log").read_text(encoding="utf-8").splitlines():
        for verdict, ctr in ((": kept (", passed), (": rejected (", checked), (": not kept (", checked)):
            if verdict in line:
                plat = line.split("]", 1)[-1].strip().split("-", 1)[0]
                ctr[plat] += 1
                if verdict == ": kept (":
                    checked[plat] += 1
        if ": rejected (" in line:
            r = line.split(": rejected (", 1)[1]
            reasons[r.split(":")[0].split(",")[0].split(" score")[0].strip(" )")[:60]] += 1
    fail_kinds = Counter()
    for f in run["failures"]:
        r = f["reason"].lower()
        kind = ("needs login / not public" if "login" in r or "not public" in r else
                "bot check" if "bot" in r else "no video (photo post?)" if "no video" in r else "other error")
        fail_kinds[(f["url"].split("/")[2], kind)] += 1

    write_json(rdir / "picks.json", [{"slot": pk["slot"], "shot_id": pk["shot_id"], "reason": pk["reason"],
                                      "source_url": pk["shot"]["source"]["url"],
                                      "creator": pk["shot"]["source"]["creator_handle"]} for pk in picks])

    # ---------- markdown + html
    md = [f"# Clip finder report: {run_id}", "",
          f"Subject: **{run['subject']}**, pack: {pack_name}, took {run['minutes']} min.", "",
          "## Searches used", "",
          "| Lane | Paid calls | Free (cached) |", "|---|---|---|"]
    for lane in sorted(set(run["paid_queries"]) | set(run["cached_queries"])):
        md.append(f"| {lane} | {run['paid_queries'].get(lane, 0)} | {run['cached_queries'].get(lane, 0)} |")
    md += ["", f"Serper budget per video: {run['serper_budget']} queries. YouTube API units used: {run['youtube_units']} of 10,000 per day.", ""]
    if run["stopped_platforms"]:
        md += ["**Platforms stopped this run:**", ""] + [f"- {k}: {v}" for k, v in run["stopped_platforms"].items()] + [""]
    md += ["## What happened to the footage", "",
           f"- Sources downloaded and checked: {len(src_ids)}",
           f"- Shots kept: {len(shots)} ({len(subj)} dog shots, {len(pov)} POV stock shots, {n_dup} duplicates found)",
           f"- Downloads that failed and were skipped: {len(run['failures'])}",
           f"- Sources skipped by the never-use list or a license rule: {len(run['skipped'])}", ""]
    login_skips = [x for x in run["skipped"] if "needs a login" in x["reason"]]
    if login_skips:
        md += [f"- Posts skipped because they need a login (we never log in): {len(login_skips)}", ""]
    if checked:
        src_per = Counter(s.split("-", 1)[0] for s in src_ids)
        md += ["| Platform | Posts downloaded | Shots checked | Shots passed |", "|---|---|---|---|"]
        md += [f"| {p} | {src_per.get(p, 0)} | {checked[p]} | {passed[p]} |" for p in sorted(set(checked) | set(src_per))]
        md += [""]
    if fail_kinds:
        md += ["Failed downloads:", ""] + [f"- {site}: {k} x{n}" for (site, k), n in fail_kinds.most_common()] + [""]
    if reasons:
        md += ["Shots rejected, by reason:", ""] + [f"- {r}: {n}" for r, n in reasons.most_common()] + [""]
    from .records import load_rejects

    by_hand = {k: v for k, v in load_rejects().items() if k.rsplit("_", 1)[0] in src_ids}
    if by_hand:
        md += [f"Shots rejected by hand after review (rejected_shots.json): {len(by_hand)}", ""]
        md += [f"- {k}: {v}" for k, v in by_hand.items()] + [""]
    md += ["## Main-dog candidates", ""]
    if not candidates:
        md += ["No creator had 2 or more usable shots of one dog yet.", ""]
    for c in candidates:
        look = f" Warning: looks like {', '.join(c['lookalikes'])} (different account), never mix them." if c["lookalikes"] else ""
        md.append(f"- **{c['cluster_id']}**: @{c['creator']} on {c['platform']}, {len(c['shot_ids'])} shots from "
                  f"{len(c['sources'])} posts, look-alike check {c['tightness']:.2f} (1.00 = identical).{look}")
    md += ["", "## Tags", "", f"A tag needs at least {settings.target_shots_per_tag} shots. "
           f"'Main dog' counts only {main or 'n/a'}.", "", "| Tag | All shots | Main dog | |", "|---|---|---|---|"]
    for t in tags:
        md.append(f"| {t} | {len(cov[t])} | {len(main_cov[t])} | {'too few' if t in thin else 'ok'} |")
    md += ["", f"**Tags with too few shots:** {', '.join(thin) if thin else 'none'}", "",
           "## Picks and why", "", "| Slot | Shot | Creator | Why |", "|---|---|---|---|"]
    for pk in picks:
        s = pk["shot"]["source"]
        md.append(f"| {pk['slot']} | {pk['shot_id']} | {s['creator_handle']} ({s['platform']}) | {pk['reason']} |")
    md += ["", "## Contact sheets", ""] + [f"- {name}: {p}" for name, p in sheets]
    md += ["", "## Credits for the picks", "", "```", credits_picks, "```", ""]
    (rdir / "report.md").write_text("\n".join(md), encoding="utf-8")

    h = ["<html><head><meta charset='utf-8'><title>Clip finder report</title><style>body{font-family:sans-serif;"
         "background:#18181c;color:#eee;max-width:1900px;margin:auto;padding:20px}img{max-width:100%;border:1px solid #444}"
         "table{border-collapse:collapse}td,th{border:1px solid #444;padding:4px 8px;font-size:14px}h1,h2{color:#FFD60A}"
         "pre{background:#000;padding:12px;white-space:pre-wrap}</style></head><body>"]
    body = "\n".join(md)
    body = body.split("## Contact sheets")[0]
    h.append("<pre>" + html.escape(body) + "</pre>")
    for name, p in sheets:
        h.append(f"<h2>{html.escape(name)}</h2><img src='contact_sheets/{p.name}'>")
    h.append("<h2>Credits for the picks</h2><pre>" + html.escape(credits_picks) + "</pre></body></html>")
    (rdir / "report.html").write_text("\n".join(h), encoding="utf-8")
    return rdir / "report.md"

