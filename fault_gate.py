import os
from threading import Event, Thread, current_thread

from saltstore.layout import SLOT


class FaultGate:
    def __init__(self):
        self._paused = Event()
        self._release = Event()
        self._finished = Event()
        self.thread = None
        self.observed = None
        self.error = None
        self.mode = None

    def run(self, operation, mode):
        if self.thread is not None and self.thread.is_alive():
            raise RuntimeError('compaction already running')
        self.mode = mode
        self.observed = self.error = None
        self._paused.clear()
        self._release.clear()
        self._finished.clear()
        self.thread = Thread(target=self._execute, args=(operation,), daemon=True)
        self.thread.start()

    def _execute(self, operation):
        try:
            operation()
        except Exception as exc:
            self.error = exc
        finally:
            self._finished.set()
            self._paused.set()

    def write(self, fd, data, offset):
        crossing = offset <= SLOT // 2 < offset + len(data)
        if self.mode is None or current_thread() is not self.thread or not crossing or self.observed is not None:
            return os.pwrite(fd, data, offset)
        count = len(data)
        if self.mode == 'torn':
            if count < 2:
                return os.pwrite(fd, data, offset)
            count //= 2
        written = os.pwrite(fd, data[:count], offset)
        if written != count:
            raise OSError('fixture did not write the selected length')
        os.fsync(fd)
        self.observed = {'offset': offset, 'requested': len(data), 'written': written}
        self._paused.set()
        self._release.wait()
        return written

    def await_write(self):
        if not self._paused.wait(25) or self.observed is None or self._finished.is_set():
            if self.error is not None:
                raise self.error
            raise RuntimeError('fixture did not observe a paused physical write')
        return self.observed

    def finish(self):
        self._release.set()
        if not self._finished.wait(25):
            raise RuntimeError('compaction did not complete')
        if self.error is not None:
            raise self.error
