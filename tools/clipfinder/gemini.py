"""Gemini second check (many_dogs mode), after the local CLIP checks.

For each shot that passed every local check, Gemini looks at a few frames and answers
in JSON: is it clearly the searched breed (not a mix or look-alike), is any animal
aggressive, fighting, injured, scared or caged, is there any text, watermark, logo or
handle burned in, is it a real photo or footage, and which of the pack's tags fit.

Free-tier safe: requests are paced (requestsPerMinute), counted per day (dailyCap, kept in
cache/gemini/usage.json), and every answer is cached by the exact frames sent, so the same
shot is never paid for twice. When Google says the quota is used up, GeminiQuota is raised:
the run stops sending, and the waiting shots are checked on the next run.

The API key is read from .env (GEMINI_API_KEY) and is never logged.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import re
import time

import cv2
import numpy as np
import requests

from .config import CACHE, USER_AGENT, read_json, write_json

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PROMPT_VERSION = 2  # 2: precise aggression rule; start, middle and end frames
BUSY_SKIP_SECONDS = 600
CACHE_DIR = CACHE / "gemini"
USAGE_FILE = CACHE_DIR / "usage.json"


def google_day() -> dt.date:
    """The day Google counts the free quota in: it resets at midnight Pacific time (1 PM in Pakistan in winter),
    not at local midnight. Pacific = UTC-8, or UTC-7 in US summer time (second Sunday of March to first Sunday
    of November, 2 AM). Computed by hand: Windows Python has no time zone database here."""
    now = dt.datetime.now(dt.timezone.utc)
    y = now.year
    march = dt.datetime(y, 3, 8, 10, tzinfo=dt.timezone.utc)  # 2 AM PST = 10:00 UTC
    start = march + dt.timedelta(days=(6 - march.weekday()) % 7)
    nov = dt.datetime(y, 11, 1, 9, tzinfo=dt.timezone.utc)  # 2 AM PDT = 09:00 UTC
    end = nov + dt.timedelta(days=(6 - nov.weekday()) % 7)
    return (now - dt.timedelta(hours=7 if start <= now < end else 8)).date()


class GeminiQuota(Exception):
    """The daily (or per-minute, after retries) quota is used up: stop for this run."""


class GeminiError(Exception):
    pass


def _jpeg(rgb: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise GeminiError("could not encode frame")
    return buf.tobytes()


def _schema(tags: list[str]) -> dict:
    return {
        "type": "OBJECT",
        "properties": {
            "is_breed": {"type": "BOOLEAN"},
            "breed_seen": {"type": "STRING"},
            "breed_confidence": {"type": "NUMBER"},
            "aggression_or_injury": {"type": "BOOLEAN"},
            "welfare_notes": {"type": "STRING"},
            "on_screen_text": {"type": "BOOLEAN"},
            "real_footage": {"type": "BOOLEAN"},
            "tags": {"type": "ARRAY", "items": {"type": "STRING", "enum": tags}},
        },
        "required": ["is_breed", "breed_seen", "breed_confidence", "aggression_or_injury", "on_screen_text",
                     "real_footage", "tags"],
    }


def _prompt(breed: str, others: list[str], tags: dict[str, str], n: int) -> str:
    tag_lines = "\n".join(f"- {k}: {v}" for k, v in tags.items())
    return (
        f"You check footage for a dog breed documentary channel. These are {n} frame(s) (start, middle, end) from ONE short shot "
        f"(or one photo). It was found by searching for the breed: {breed}.\n"
        f"Answer only about the main dog in the frames.\n"
        f"- is_breed: true ONLY if the main dog is clearly a purebred {breed}. False for mixes, puppies too young "
        f"to tell, or look-alikes such as: {', '.join(others)}.\n"
        f"- breed_seen: your best guess of the main dog's breed. breed_confidence: 0 to 1.\n"
        f"- aggression_or_injury: true ONLY for real aggression or harm: a dog biting a person or another animal; "
        f"dogs fighting; a dog snarling or baring its teeth at someone (lips pulled back, wrinkled nose); "
        f"protection-sport bite work (a dog biting a bite sleeve, bite suit or a padded decoy); or any animal that "
        f"is injured, bleeding, sick, scared or in distress. These are NOT aggression, answer false: playing, "
        f"wrestling or play-biting with the owner, dogs playing or chasing each other with loose bouncy bodies, tug "
        f"of war with a toy, obedience training, walking or running on a leash or beside a bike, jumping up happily "
        f"on a person, barking, an open mouth while panting or yawning, a serious or alert stare, calm guarding, "
        f"standing behind a fence or gate, eating. A person and a dog in the same frame is not an attack. Only if "
        f"you truly cannot tell rough play from a fight, answer true. welfare_notes: one short sentence on what "
        f"the dog is doing.\n"
        f"- on_screen_text: true if any text, caption, subtitle, watermark, logo or social media handle is burned "
        f"into the image (ignore text that is naturally part of the scene far in the background, like a street sign).\n"
        f"- real_footage: true for a real camera photo or video frame (old photographs count); false for drawings, "
        f"paintings, 3D renders or AI-generated images.\n"
        f"- tags: every tag below that describes what the main dog is doing or how it is shown:\n{tag_lines}"
    )


class Gemini:
    def __init__(self, key: str, models: list[str], requests_per_minute: float = 8, daily_cap: int = 200, log=print):
        self.key = key
        self.models = models
        self._skip_until: dict[str, float] = {}  # model -> time it may be tried again after saying 'busy'

        self.gap = 60.0 / max(0.1, requests_per_minute)
        self.daily_cap = daily_cap
        self.log = log
        self._last = 0.0
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------- usage counting
    def _today(self) -> str:
        return google_day().isoformat()

    def used_today(self) -> int:
        return (read_json(USAGE_FILE, {}) or {}).get(self._today(), 0)

    def _count(self) -> None:
        u = read_json(USAGE_FILE, {}) or {}
        u = {k: v for k, v in u.items() if k >= (google_day() - dt.timedelta(days=7)).isoformat()}
        u[self._today()] = u.get(self._today(), 0) + 1
        write_json(USAGE_FILE, u)

    # -------------------------------------------------------- the call
    def check(self, frames: list[np.ndarray], breed: str, others: list[str], tags: dict[str, str]) -> dict:
        """Breed / welfare / text check of one shot (see _prompt)."""
        ans = self.ask([_jpeg(f) for f in frames], _prompt(breed, others, tags, len(frames)), _schema(list(tags)),
                       cache_salt=str(PROMPT_VERSION), hash_schema=False)  # keeps earlier cached answers
        cached = ans.pop("cached")
        model = ans.get("model")
        ans = {k: ans.get(k) for k in ("is_breed", "breed_seen", "breed_confidence", "aggression_or_injury",
                                       "welfare_notes", "on_screen_text", "real_footage", "tags")}
        ans["tags"] = [t for t in (ans.get("tags") or []) if t in tags]
        ans["model"] = model
        return {**ans, "cached": cached}

    def ask(self, jpgs: list[bytes], prompt: str, schema: dict, cache_salt: str = "", hash_schema: bool = True) -> dict:
        """One question about some JPEG images, answered as JSON matching schema. Asks the first model in
        the list; if it is overloaded or rate-limited, the next one. Cached by models, salt, prompt and images.
        The answer records which model gave it."""
        h = hashlib.sha1()
        for part in ("|".join(self.models), cache_salt, prompt) + ((json.dumps(schema, sort_keys=True),) if hash_schema else ()):
            h.update(part.encode())
        for j in jpgs:
            h.update(j)
        cache_file = CACHE_DIR / f"{h.hexdigest()}.json"
        cached = read_json(cache_file)
        if cached:
            return {**cached, "cached": True}
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}] + [
                {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(j).decode()}} for j in jpgs]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "responseSchema": schema},
        }
        busy = []
        for model in self.models:
            if time.time() < self._skip_until.get(model, 0) and model != self.models[-1]:
                continue  # said 'busy' a moment ago: don't spend requests on it for a while
            for attempt in range(2):
                if self.used_today() >= self.daily_cap:
                    raise GeminiQuota(f"daily cap of {self.daily_cap} Gemini requests reached (setting dailyCap)")
                wait = self._last + self.gap - time.time()
                if wait > 0:
                    time.sleep(wait)
                self._last = time.time()
                try:
                    r = requests.post(API.format(model=model), json=body, timeout=90,
                                      headers={"x-goog-api-key": self.key, "User-Agent": USER_AGENT})
                except requests.RequestException as e:
                    if attempt == 1:
                        busy.append(f"{model}: network error {type(e).__name__}")
                        break
                    time.sleep(5)
                    continue
                self._count()
                if r.status_code in (429, 503):
                    msg = r.text[:2000]
                    if r.status_code == 429 and re.search(r"per.?day|PerDay|daily", msg, re.I):
                        busy.append(f"{model}: daily quota used up")
                        break
                    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', msg)
                    delay = min(60.0, float(m.group(1)) + 1) if m else 15.0
                    if attempt == 0:
                        self.log(f"      gemini: {model} busy (HTTP {r.status_code}), retrying in {delay:.0f} s")
                        time.sleep(delay)
                        continue
                    busy.append(f"{model}: busy (HTTP {r.status_code})")
                    self._skip_until[model] = time.time() + BUSY_SKIP_SECONDS
                    self.log(f"      gemini: {model} is busy; using the next model for {BUSY_SKIP_SECONDS // 60} min")
                    break
                if r.status_code >= 500:
                    if attempt == 0:
                        time.sleep(10)
                        continue
                    busy.append(f"{model}: server error {r.status_code}")
                    break
                if r.status_code != 200:
                    raise GeminiError(f"{model}: HTTP {r.status_code}: {r.text[:200]}")
                data = r.json()
                try:
                    ans = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
                except (KeyError, IndexError, json.JSONDecodeError):
                    reason = (data.get("promptFeedback") or {}).get("blockReason") or \
                             ((data.get("candidates") or [{}])[0].get("finishReason"))
                    raise GeminiError(f"{model}: no usable answer ({reason})") from None
                ans["model"] = model
                write_json(cache_file, ans)
                return {**ans, "cached": False}
        raise GeminiQuota("no Gemini model available right now (" + "; ".join(busy) + ")")
