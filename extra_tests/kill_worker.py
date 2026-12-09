"""Worker for crash boundary tests: kill itself on the Nth pwrite."""
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from saltstore import Archive


class KillAt:
    def __init__(self, kill_after):
        self.kill_after = kill_after
        self.count = 0

    def __call__(self, fd, data, offset):
        written = os.pwrite(fd, data, offset)
        self.count += 1
        if self.count == self.kill_after:
            os.fsync(fd)
            os.kill(os.getpid(), signal.SIGKILL)
        return written


def main():
    path, kill_after = sys.argv[1], int(sys.argv[2])
    store = Archive(path, write_at=KillAt(kill_after))
    store.compact()
    store.close()


if __name__ == '__main__':
    main()
