"""Runs a command, showing its output in the window AND saving it to a log file; exits with the command's code.

  tools\\.venv\\Scripts\\python.exe -I tools\\tee_run.py <logfile> <command> [args...]

Used by RUN-NEXT.bat so the owner sees progress (and knows the job is still working) while Claude gets the log.
"""
import subprocess
import sys
import time

log, cmd = sys.argv[1], sys.argv[2:]
with open(log, "w", encoding="utf-8", errors="replace") as f:
    f.write(time.strftime("started %Y-%m-%d %H:%M:%S\n"))
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**__import__("os").environ, "PYTHONUNBUFFERED": "1"})
    for raw in p.stdout:
        line = raw.decode("utf-8", errors="replace")
        sys.stdout.write(line)
        sys.stdout.flush()
        f.write(line)
        f.flush()
    code = p.wait()
    f.write(time.strftime(f"finished %Y-%m-%d %H:%M:%S with code {code}\n"))
sys.exit(code)
