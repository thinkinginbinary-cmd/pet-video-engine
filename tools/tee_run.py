"""Runs a command, showing its output in the window AND saving it to a log file; exits with the command's code.

  tools\\.venv\\Scripts\\python.exe -I tools\\tee_run.py [--search] <logfile> <command> [args...]

Used by RUN-NEXT.bat so the owner sees progress (and knows the job is still working) while Claude gets the log.

Time budget (owner rule, 2026-11-27): every RUN-NEXT job has one (default 90 minutes). The bat sets JOB_END
(seconds since 1970) once at the start. A step marked --search is stopped when JOB_END passes, and the job moves
on to the next step with what it found (exit code 0, "time budget reached" in the log). Searches also get the
minutes left in JOB_MINUTES_LEFT so they can wind down on their own first. Steps without --search (render,
report) are never cut off.

A crash (for example a Windows access violation, code 3221225477) always exits 1, so `if errorlevel 1` catches it.
"""
import os
import subprocess
import sys
import threading
import time

sys.stdout.reconfigure(errors="replace")  # a character the window can't show becomes "?", never a crash
if os.name == "nt":
    # Keep the laptop awake while a step runs (owner, 2026-12-02: a job slept for 5 hours). Windows lets the
    # computer sleep again by itself when this process ends; steps follow each other within a second, so the job
    # stays awake from start to end. The screen may still turn off; closing the lid still sleeps.
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_AWAYMODE_REQUIRED = 0x80000000, 0x00000001, 0x00000040
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
args = sys.argv[1:]
search = args and args[0] == "--search"
if search:
    args = args[1:]
log, cmd = args[0], args[1:]
end = float(os.environ.get("JOB_END") or 0)
env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8:replace"}  # UTF-8 output for children run without -I (clipfinder); -I tools reconfigure stdout themselves
if end:
    env["JOB_MINUTES_LEFT"] = str(max(1, int((end - time.time()) / 60)))

with open(log, "w", encoding="utf-8", errors="replace") as f:
    f.write(time.strftime("started %Y-%m-%d %H:%M:%S\n"))
    if search and end and time.time() >= end:
        msg = "time budget already used up: step skipped, moving on with what we have\n"
        sys.stdout.write(msg)
        f.write(msg)
        sys.exit(0)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    cut = threading.Event()

    def watchdog():
        while p.poll() is None:
            if time.time() >= end:
                cut.set()
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
                return
            time.sleep(5)

    if search and end:
        threading.Thread(target=watchdog, daemon=True).start()
    for raw in p.stdout:
        line = raw.decode("utf-8", errors="replace")
        sys.stdout.write(line)
        sys.stdout.flush()
        f.write(line)
        f.flush()
    code = p.wait()
    if cut.is_set():
        msg = "\ntime budget reached: search stopped, moving on to the next step with what it found\n"
        sys.stdout.write(msg)
        f.write(msg)
        code = 0
    f.write(time.strftime(f"finished %Y-%m-%d %H:%M:%S with code {code}\n"))
sys.exit(0 if code == 0 else 1)
