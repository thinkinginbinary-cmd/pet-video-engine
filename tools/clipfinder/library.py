"""Library-wide steps: catalog, duplicate removal, same-subject clustering, picks.

Same-subject clustering: shots are first grouped by creator account, then split by
appearance (CLIP embeddings of the subject crop). A main-subject candidate is one
creator's largest appearance cluster, so look-alikes from different accounts are
never merged into one character. Clusters from different creators that look very
alike are reported as a warning.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from .config import CLIPS, LIBRARY, read_json, write_json
from .records import all_sources, load_rejects

LICENSE_RANK = {"CC0": 0, "Pixabay Content License": 0, "Coverr License": 0, "CC BY": 1, "CC BY 3.0": 1, "CC BY-SA": 2}


def load_catalog() -> list[dict]:
    """Every kept shot of every not-removed source, joined with its source record."""
    shots = []
    rejected = load_rejects()
    for rec in all_sources():
        if rec.get("removed"):
            continue
        for p in sorted((CLIPS / rec["source_id"] / "shots").glob("*.json")):
            m = read_json(p)
            if m["shot_id"] in rejected:
                continue
            m["source"] = rec
            shots.append(m)
    return shots


def mark_duplicates(shots: list[dict], threshold: float = 0.965) -> int:
    """Same footage found twice (reposts across accounts/platforms): keep the better-licensed one."""
    def rank(m):
        return (LICENSE_RANK.get(m["source"].get("license"), 5), m["source"]["date_found"], m["shot_id"])

    shots_sorted = sorted(shots, key=rank)
    emb = np.array([m["frame_embedding"] for m in shots_sorted])
    dup = 0
    kept_idx: list[int] = []
    for i, m in enumerate(shots_sorted):
        m["duplicate_of"] = None
        for j in kept_idx:
            o = shots_sorted[j]
            if o["source_id"] != m["source_id"] and float(emb[i] @ emb[j]) >= threshold:
                m["duplicate_of"] = o["shot_id"]
                dup += 1
                break
        if not m["duplicate_of"]:
            kept_idx.append(i)
    return dup


def cluster_subjects(shots: list[dict], threshold: float = 0.12) -> list[dict]:
    """Returns clusters: {cluster_id, creator, platform, shot_ids, tightness}. Largest first."""
    from sklearn.cluster import AgglomerativeClustering

    by_creator = defaultdict(list)
    for m in shots:
        if m["kind"] == "subject" and not m.get("duplicate_of") and m.get("appearance_embedding"):
            by_creator[(m["source"]["platform"], (m["source"]["creator_handle"] or "").lower())].append(m)
    clusters = []
    for (platform, creator), ms in by_creator.items():
        X = np.array([m["appearance_embedding"] for m in ms])
        if len(ms) == 1:
            labels = [0]
        else:
            labels = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                             distance_threshold=threshold).fit_predict(X)
        for lab in sorted(set(labels)):
            members = [m for m, l in zip(ms, labels) if l == lab]
            E = np.array([m["appearance_embedding"] for m in members])
            c = E.mean(axis=0)
            c /= np.linalg.norm(c)
            tight = float(np.mean(E @ c))
            clusters.append({"creator": creator, "platform": platform, "shot_ids": [m["shot_id"] for m in members],
                             "sources": sorted({m["source_id"] for m in members}), "tightness": round(tight, 3),
                             "centroid": c})
    clusters.sort(key=lambda c: (-len(c["shot_ids"]), -c["tightness"]))
    for i, c in enumerate(clusters):
        c["cluster_id"] = f"dog{i + 1:02d}"
    # look-alike warnings across different creators
    for i, a in enumerate(clusters):
        a["lookalikes"] = [b["cluster_id"] for b in clusters if b is not a and b["creator"] != a["creator"]
                           and float(a["centroid"] @ b["centroid"]) > 0.93]
    for m in shots:
        m["cluster_id"] = next((c["cluster_id"] for c in clusters if m["shot_id"] in c["shot_ids"]), None)
    return clusters


def tag_coverage(shots: list[dict], tags: list[str], min_score: float = 0.12) -> dict[str, list[str]]:
    """Shots per tag: a shot counts for a tag if it is in its top 3 and scores at least min_score."""
    cov = {t: [] for t in tags}
    for m in shots:
        if m["kind"] != "subject" or m.get("duplicate_of"):
            continue
        for t in m.get("top_tags", []):
            if m["tags"].get(t, 0) >= min_score:
                cov[t].append(m["shot_id"])
    return cov


def pick(shots: list[dict], tags: list[str], pov_keys: list[str], main_cluster: str | None, *,
         per_tag: int = 3, per_source: int = 6, per_creator: int = 15) -> list[dict]:
    """Example picks per tag and per POV object, with the caps and a plain reason for each."""
    used_source, used_creator, picks, taken = Counter(), Counter(), [], set()

    def ok(m):
        return (m["shot_id"] not in taken and not m.get("duplicate_of") and used_source[m["source_id"]] < per_source
                and used_creator[m["source"]["creator_handle"]] < per_creator)

    def take(m, slot, reason):
        taken.add(m["shot_id"])
        used_source[m["source_id"]] += 1
        used_creator[m["source"]["creator_handle"]] += 1
        picks.append({"slot": slot, "shot_id": m["shot_id"], "reason": reason, "shot": m})

    subj = [m for m in shots if m["kind"] == "subject"]
    for t in tags:
        def score(m):
            bonus = 0.15 if main_cluster and m.get("cluster_id") == main_cluster else 0
            lic = 0.05 if m["source"].get("license") else 0
            return m["tags"].get(t, 0) + bonus + lic

        n = 0
        for m in sorted(subj, key=score, reverse=True):
            if n >= per_tag:
                break
            if not ok(m) or t not in m.get("top_tags", []):
                continue
            bits = [f"CLIP says '{t}' (score {m['tags'][t]:.2f}, rank {m['top_tags'].index(t) + 1} of its tags)"]
            if main_cluster and m.get("cluster_id") == main_cluster:
                bits.append("same dog as the main-dog candidate")
            if m["source"].get("license"):
                bits.append(f"reuse license: {m['source']['license']}")
            if m.get("tag_hint") == t:
                bits.append("found by a search for this tag")
            bits.append(f"{m['duration']:.1f}s {m['orientation']}")
            take(m, t, "; ".join(bits))
            n += 1
    pov = [m for m in shots if m["kind"] == "pov"]
    for k in pov_keys:
        cands = sorted([m for m in pov if m.get("pov_key") == k], key=lambda m: m["pov_scores"].get(k, 0), reverse=True)
        for m in cands[:2]:
            if ok(m):
                take(m, f"POV: {k}", f"stock search for '{k}', CLIP match {m['pov_scores'].get(k, 0):.2f}; "
                                     f"{m['source']['license']}")
    return picks


def save_catalog(shots: list[dict], clusters: list[dict]) -> None:
    write_json(LIBRARY / "catalog.json", {
        "shots": [{k: v for k, v in m.items() if k not in ("appearance_embedding", "frame_embedding", "track", "source")}
                  | {"creator_handle": m["source"]["creator_handle"], "platform": m["source"]["platform"],
                     "license": m["source"].get("license")} for m in shots],
        "clusters": [{k: v for k, v in c.items() if k != "centroid"} for c in clusters],
    })


def score_quality(redo: bool = False, log=print) -> int:
    """Adds a sharpness score (quality.py) to every kept shot that has none. Returns how many were scored."""
    from .quality import shot_quality

    n = 0
    for rec in all_sources():
        if rec.get("removed"):
            continue
        for p in sorted((CLIPS / rec["source_id"] / "shots").glob("*.json")):
            m = read_json(p)
            if m.get("quality") and not redo:
                continue
            f = p.parent / (m["files"].get("clip") or m["files"].get("image"))
            m["quality"] = shot_quality(f, m.get("duration"), m.get("media") == "photo")
            write_json(p, m)
            n += 1
            log(f"  {m['shot_id']}: sharpness {m['quality']['sharpness']:.0f} at {m['quality']['width']}x{m['quality']['height']}")
    log(f"Scored {n} shots")
    return n
