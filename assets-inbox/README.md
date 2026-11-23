# Asset inbox

Drop files here by hand. They are copied into library/ by the import commands. Media files here are not committed.

## music/
Download tracks from the YouTube Audio Library or Pixabay Music, put the file in `music/`, and add one line per track to `music/tracks.txt`:

    filename.mp3 | track page URL | mood | artist | license

mood is one of: sneaky, dramatic, happy, sad. Then run `tools/.venv/Scripts/python -m clipfinder music`.

## sfx/
To replace a built-in sound with a licensed one, put `<name>.wav` or `<name>.mp3` here (names: pop_tick, whoosh_soft, bass_drop, record_scratch, vine_boom, ding, cartoon_boing, heartbeat) and add a line to `sfx/sounds.txt`:

    name | source page URL | creator | license

Then run `tools/.venv/Scripts/python -m clipfinder sfx`.
