"""Send a planned video to Google Drive so it renders on Google Colab instead of the laptop.

  tools/.venv/Scripts/python -I tools/render/cloud_pack.py [--project NAME] [--drive "G:\\My Drive\\dog-render"]
  (or double-click send-to-google.bat)

The laptop still does everything up to the plan (voice, archive, clips, plan, checks). This copies into one Drive
folder only what the render needs, so nothing is downloaded again in the cloud:
  code.zip                       the engine's code (files tracked by git, as they are on disk now; no keys, no media)
  public/media/...               only the media files this video's props use (clips already cut, photos, voice,
                                 sound effects). Files already in Drive with the same size are skipped, so a second
                                 video uploads only what is new.
  projects/<p>/props.json        the plan to render
  projects/<p>/render/           where Colab writes the pieces and the finished video (a render that disconnects
                                 resumes from the pieces already there)
Then open colab/render_on_colab.ipynb in Colab (it is also copied to the Drive folder) and press Run.

  --kaggle   instead of Drive: one zip with the same layout (out/<p>/kaggle/<p>-render.zip, on D:) to upload as a
             private Kaggle dataset; colab/render_on_kaggle.ipynb renders it (send-to-kaggle.bat does all this)

Drive folder: --drive, else the folder in cloud-target.txt (remembered from the last run), else "dog-render" next to
the backup folder that backup-media.bat uses, else "<drive letter>:\\My Drive\\dog-render" if Google Drive for
desktop is found. CLAUDE.md (C: is nearly full): refuses to copy if Drive for desktop keeps its file cache on C:.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import string
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAVED = ROOT / "cloud-target.txt"


def log(msg: str) -> None:
    print(msg, flush=True)


def drive_cache_on_c() -> str | None:
    """Where Google Drive for desktop keeps its local copies, if that is on C: (Windows registry)."""
    if os.name != "nt":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Google\DriveFS") as k:
            path, _ = winreg.QueryValueEx(k, "ContentCachePath")
    except OSError:
        path = os.path.expandvars(r"%LOCALAPPDATA%\Google\DriveFS")  # the default when never changed
        if not Path(path).exists():
            return None
    return path if str(path).upper().startswith("C:") else None


def find_drive(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    if SAVED.exists() and SAVED.read_text(encoding="utf-8").strip():
        return Path(SAVED.read_text(encoding="utf-8").strip())
    backup = ROOT / "backup-target.txt"
    if backup.exists() and backup.read_text(encoding="utf-8", errors="ignore").strip():
        return Path(backup.read_text(encoding="utf-8", errors="ignore").strip()).parent / "dog-render"
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            p = Path(f"{letter}:\\My Drive")
            if p.exists():
                return p / "dog-render"
    raise SystemExit('Google Drive folder not found. Install Google Drive for desktop, then run again with\n'
                     '  --drive "G:\\My Drive\\dog-render"   (your Drive letter may differ)')


def newest_project() -> str:
    props = sorted((ROOT / "out").glob("*/plan/props.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not props:
        raise SystemExit("No planned video found (out/<project>/plan/props.json). Plan the video first.")
    return props[0].parent.parent.name


def media_files(props: dict) -> set[str]:
    """Every path under public/media that the props point at."""
    found: set[str] = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str) and v.startswith("media/") and (ROOT / "public" / v).is_file():
            found.add(v)

    walk(props)
    return found


def code_zip(dst: Path) -> int:
    """The engine's tracked files as they are on disk now (local changes included), without media or secrets."""
    r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True)
    if r.returncode:
        raise SystemExit("git ls-files failed: is this the engine folder?")
    files = [f for f in r.stdout.decode("utf-8").split("\0") if f]
    tmp = dst.with_suffix(".part")
    n = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            p = ROOT / f
            if p.is_file() and not f.startswith("public/media/") and Path(f).name != ".env":
                z.write(p, f)
                n += 1
    tmp.replace(dst)
    return n


def kaggle_zip(project: str, props_file: Path) -> int:
    """Everything the render needs in one zip, laid out like the Drive folder. Media is stored as is (already
    compressed), so making the zip is quick."""
    out = ROOT / "out" / project / "kaggle"
    out.mkdir(parents=True, exist_ok=True)
    tmp_code = out / "code.zip"
    log(f"Packing '{project}' for Kaggle")
    log("1. code")
    n = code_zip(tmp_code)
    log(f"   {n} files")
    props = json.loads(props_file.read_text(encoding="utf-8"))
    files = sorted(media_files(props))
    size = sum((ROOT / "public" / f).stat().st_size for f in files)
    log(f"2. media this video uses: {len(files)} files, {size / 1e6:.0f} MB")
    dst = out / f"{project}-render.zip"
    part = dst.with_suffix(".part")
    with zipfile.ZipFile(part, "w", zipfile.ZIP_STORED) as z:
        z.write(tmp_code, "code.zip")
        z.write(props_file, f"projects/{project}/props.json")
        z.writestr("NEXT.txt", project + "\n")
        for f in files:
            z.write(ROOT / "public" / f, f"public/{f}")
    part.replace(dst)
    tmp_code.unlink()
    shutil.copy2(ROOT / "colab" / "render_on_kaggle.ipynb", out / "render_on_kaggle.ipynb")
    log("")
    log(f"Done: {dst}  ({dst.stat().st_size / 1e6:.0f} MB)")
    log(f"Notebook: {out / 'render_on_kaggle.ipynb'}")
    if os.name == "nt":
        subprocess.run(["explorer", str(out)])
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", help="default: the most recently planned video")
    ap.add_argument("--drive", help='Drive folder, e.g. "G:\\My Drive\\dog-render"')
    ap.add_argument("--kaggle", action="store_true", help="make one zip to upload to Kaggle instead of using Drive")
    a = ap.parse_args()

    project = a.project or newest_project()
    props_file = ROOT / "out" / project / "plan" / "props.json"
    if not props_file.exists():
        raise SystemExit(f"{props_file.relative_to(ROOT)} not found: plan the video first.")
    if a.kaggle:
        return kaggle_zip(project, props_file)
    cache = drive_cache_on_c()
    if cache:
        raise SystemExit("Google Drive for desktop keeps its file copies on C: (" + cache + "), which is nearly full.\n"
                         "Move it to D: first: Drive icon in the taskbar > gear > Preferences > gear (Settings) >\n"
                         "'Local cached files directory' > choose D:\\dev-cache\\DriveFS > Save, then run this again.")
    dest = find_drive(a.drive)
    dest.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        raise SystemExit(f"Could not create {dest}. Is Google Drive running?")
    SAVED.write_text(str(dest), encoding="utf-8")

    props = json.loads(props_file.read_text(encoding="utf-8"))
    log(f"Sending '{project}' to {dest}")
    log("1. code")
    n = code_zip(dest / "code.zip")
    log(f"   {n} files in code.zip")
    shutil.copy2(ROOT / "colab" / "render_on_colab.ipynb", dest / "render_on_colab.ipynb")

    log("2. media this video uses (already-sent files are skipped)")
    files = sorted(media_files(props))
    sent = skipped = 0
    size = 0
    for rel in files:
        src = ROOT / "public" / rel
        dst = dest / "public" / rel
        if dst.exists() and dst.stat().st_size == src.stat().st_size:
            skipped += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        sent += 1
        size += src.stat().st_size
    log(f"   {len(files)} files: {sent} copied ({size / 1e6:.0f} MB), {skipped} already in Drive")

    log("3. plan")
    pdir = dest / "projects" / project
    (pdir / "render").mkdir(parents=True, exist_ok=True)
    shutil.copy2(props_file, pdir / "props.json")
    (dest / "NEXT.txt").write_text(project + "\n", encoding="utf-8")

    log("")
    log("Done. Google Drive now uploads these files (watch the Drive icon in the taskbar until it says up to date).")
    log("Then open render_on_colab.ipynb from that Drive folder in Google Colab and press Run all.")
    log(f"The finished video appears in: {pdir / 'render'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
