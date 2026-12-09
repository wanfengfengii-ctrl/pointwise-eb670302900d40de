from threading import Lock

from .catalog import publish_run
from .compaction import arrange
from .control import Control
from .cursor import Cursor
from .delivery import delivery
from .director import Locations
from .ingest import commit_batch
from .journal import Journal
from .plate import Plate
from .recovery import reopen
from .sealing import seal_run
from .view import latest


class Archive:
    def __init__(self, path, *, write_at=None):
        self._open(Plate(path, write_at=write_at), create=False)

    @classmethod
    def create(cls, path, *, write_at=None):
        archive = cls.__new__(cls)
        archive._open(Plate(path, create=True, write_at=write_at), create=True)
        return archive

    def _open(self, plate, create):
        self._plate = plate
        self._meta_lock = Lock()
        self._sort_lock = Lock()
        self._control = Control(plate)
        self._capture_wal = Journal(self._control, supplement=False)
        self._supplement_wal = Journal(self._control, supplement=True)
        try:
            if create:
                publish_run(self._control, None, (), ready=False)
            state = reopen(plate, self._control, self._capture_wal, self._supplement_wal)
        except BaseException:
            self.close()
            raise
        self._run = state.run
        self._missing = state.missing
        self._capture = state.capture
        self._supplement = state.supplement
        self._locations = Locations(self._run)

    def commit(self, batch):
        with self._meta_lock:
            if self._run.sealed:
                return commit_batch(self._plate, self._supplement_wal, self._supplement, batch, True)
            return commit_batch(self._plate, self._capture_wal, self._capture, batch, False)

    def seal(self):
        with self._meta_lock:
            if not self._run.sealed:
                self._run = seal_run(self._control, self._run, self._capture)
                self._capture_wal.retire()
                self._capture.clear()
                self._locations.install(self._run)

    def snapshot(self, first=None, last=None):
        with self._meta_lock:
            entries = latest(self._run, self._missing, self._capture, self._supplement, first, last)
            return Cursor(self._plate, entries, self._locations)

    def compact(self):
        with self._sort_lock:
            with self._meta_lock:
                run, missing = self._run, self._missing
            if run.ready and not missing:
                return
            entries = arrange(self._plate, run, missing, self._locations)
            with self._meta_lock:
                self._run = publish_run(self._control, run, entries, ready=True)
                self._locations.install(self._run)

    def deliver(self):
        with self._meta_lock:
            return delivery(self._plate, self._run, self._missing)

    def close(self):
        self._plate.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
