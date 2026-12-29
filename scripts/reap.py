"""Run long browser suites on Linux containers whose PID 1 leaves exited
Chromium helpers as zombies. The wrapper only waits for its own descendants.
On other platforms this just runs the requested program.
"""
import ctypes
import os
import sys

if __name__ == '__main__':
    cmd = sys.argv[1:]
    if not cmd:
        raise SystemExit('Usage: python scripts/reap.py command [args...]')
    if sys.platform != 'linux':
        os.execvp(cmd[0], cmd)
    PR_SET_CHILD_SUBREAPER = 36
    if ctypes.CDLL(None).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0):
        raise SystemExit('Cannot set child subreaper')
    main = os.fork()
    if main == 0:
        os.execvp(cmd[0], cmd)
    while True:
        try:
            pid, status = os.wait()
        except ChildProcessError:
            break
        if pid == main:
            result = os.waitstatus_to_exitcode(status)
    sys.exit(result if result >= 0 else 128 - result)
