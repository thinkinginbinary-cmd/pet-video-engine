# Setting up dog-video-engine on a new Windows laptop

This guide starts from an empty Windows laptop and ends with a working copy of the
engine. Big files stay on the D: drive. If the new laptop has no D: drive, use another
drive letter and replace `D:` everywhere below.

What lives where:

| What | Where it is kept | How you get it back |
|---|---|---|
| Code, scripts, plans, docs | GitHub (private repo `dog-video-engine`) | `git clone` (step 3) |
| API keys | Your key PDF only (never GitHub, never the backup) | Retype into `.env` (step 6) |
| Clips, archive images, B-roll, music, SFX, voice cache, Gemini answers | Backup folder (Google Drive), made by `backup-media.bat` | Copy back (step 7) |
| node_modules, Python venvs | Nowhere (rebuilt) | Install (steps 4-5) |

---

## 1. Install the tools (one time)

Open **PowerShell** and run these one at a time. Accept every prompt.

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Python.Python.3.12 -e
winget install --id Gyan.FFmpeg.Essentials -e
winget install --id GitHub.cli -e
```

Close PowerShell and open a new one so the new tools are found. Then:

```powershell
corepack enable
corepack prepare pnpm@latest --activate
```

Check that everything answers with a version number:

```powershell
git --version; node --version; pnpm --version; py -3.12 --version; ffmpeg -version; gh --version
```

## 2. Keep download caches off C:

These make Python, npm, pnpm and the AI models download into `D:\dev-cache`
instead of filling up C:. Run once:

```powershell
New-Item -ItemType Directory -Force D:\dev-cache, D:\YT-Channel\dog-channel | Out-Null
[Environment]::SetEnvironmentVariable('HF_HOME',           'D:\dev-cache\huggingface', 'User')
[Environment]::SetEnvironmentVariable('TORCH_HOME',        'D:\dev-cache\torch',       'User')
[Environment]::SetEnvironmentVariable('PIP_CACHE_DIR',     'D:\dev-cache\pip',         'User')
[Environment]::SetEnvironmentVariable('npm_config_cache',  'D:\dev-cache\npm',         'User')
pnpm config set store-dir D:\dev-cache\pnpm-store
```

Close PowerShell and open a new one again.

## 3. Sign in to GitHub and download the code

```powershell
gh auth login
```

Choose **GitHub.com**, then **HTTPS**, then **Yes** (authenticate Git), then
**Login with a web browser**. Copy the code it shows, press Enter, and sign in.

```powershell
cd D:\YT-Channel\dog-channel
gh repo clone dog-video-engine
cd dog-video-engine
```

The project must end up at `D:\YT-Channel\dog-channel\dog-video-engine`.

## 4. Install the video renderer (Node)

```powershell
pnpm install
```

## 5. Build the two Python environments

Both use the CPU version of PyTorch. This takes a while (a few GB of downloads, all on D:).

```powershell
py -3.12 -m venv tools\.venv
tools\.venv\Scripts\python -m pip install --upgrade pip
tools\.venv\Scripts\python -m pip install -r tools\requirements.txt

py -3.12 -m venv align\.venv
align\.venv\Scripts\python -m pip install --upgrade pip
align\.venv\Scripts\python -m pip install -r align\requirements.txt -c align\constraints.txt
```

If a later step complains that a DLL is missing (`vcruntime140...`), install the latest
**Microsoft Visual C++ Redistributable (x64)**:
`winget install --id Microsoft.VCRedist.2015+.x64 -e`

## 6. Recreate `.env` from your key PDF

```powershell
copy .env.example .env
notepad .env
```

Open your key PDF and paste each key after its `=` sign, for example
`GEMINI_API_KEY=AIza...`. No spaces, no quotes. Save and close.
`.env` is ignored by git, so it never goes to GitHub.

## 7. Restore the media library from the backup

Install **Google Drive for desktop** and sign in, then wait until your backup folder
(the one `backup-media.bat` copies to, for example `G:\My Drive\dog-backup`) shows up
in File Explorer. Then copy it back onto D: (change the first path to your backup folder):

```powershell
robocopy "G:\My Drive\dog-backup\YT-Channel" "D:\YT-Channel" /E /FFT /R:2 /W:5 /MT:8 /XC /XN /XO
```

The `/XC /XN /XO` part means "don't overwrite files that are already here", so the fresh
code from GitHub is kept and only the media, caches and other local files are added.
If Google Drive is set to "stream" files, the first copy downloads everything, which can
take a long time on a slow connection.

After this, `library\` (clips, archive, B-roll, music, SFX) and `cache\` (voice,
Gemini answers, search results, footage notes) are back in place.

## 8. Check that it works

```powershell
pnpm run lint
pnpm run dev
```

`pnpm run dev` opens Remotion Studio in the browser. If it opens and shows the
compositions, the setup is done.

---

## Day-to-day use on more than one laptop

- **Before you start working:** `git pull` (gets the latest code).
- **When you finish:** Claude commits after every step; then run `git push` (or ask
  Claude to push).
- **Media:** run `backup-media.bat` on the laptop that downloaded new clips, then restore
  (step 7) on the other laptop. Media never goes through GitHub.

## Claude Code on the web

Claude Code on the web (claude.ai/code) works from the GitHub repo. It can read and
change code, scripts, plans and docs, and push them back. It does **not** have your
clips, voice files or keys, so downloading clips and rendering videos must still be done
on a laptop that has the media library and `.env`.

## Making a backup

Double-click `backup-media.bat`. The first time it asks for a folder (for example
`G:\My Drive\dog-backup`) and remembers it. Each later run copies only new or changed
files. It backs up everything in `D:\YT-Channel` except things that can be rebuilt
(node_modules, venvs, temporary render files) and `.env`. Finished renders in `out\` are
skipped to save Drive space; open the .bat in Notepad and set `INCLUDE_RENDERS=yes` to
include them.
