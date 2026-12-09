from contextlib import contextmanager
from threading import Condition


class Locations:
    """Tracks which physical slot currently holds each sealed station.

    Compaction swaps slots through the spare slot.  Read points resolve the
    station through this director instead of holding a bare offset, so they
    always reach a slot whose contents are a complete, verified copy while a
    swap is in progress.  ``begin``/``end`` mark the slot that is being
    overwritten and wait for chunk readers already using it to drain.
    """

    def __init__(self, run=None):
        self._cond = Condition()
        self._primary = {}
        self._holder = {}
        self._busy = set()
        self._readers = 0
        if run is not None and run.sealed:
            self._load(run)

    def _load(self, run):
        self._primary = {entry.station: entry.slot for entry in run.entries}
        self._holder = {entry.slot: entry.station for entry in run.entries}
        self._busy.clear()

    def install(self, run):
        with self._cond:
            self._load(run)
            self._cond.notify_all()

    @contextmanager
    def reader(self, station):
        with self._cond:
            slot = None
            while slot is None:
                primary = self._primary.get(station)
                if primary is not None and primary not in self._busy:
                    slot = primary
                    break
                for candidate, holder in self._holder.items():
                    if holder == station and candidate not in self._busy:
                        slot = candidate
                        break
                if slot is None:
                    # The only mapped copy is being overwritten; the swap
                    # phase finishes without waiting on readers, so this ends.
                    self._cond.wait()
            self._readers += 1
        try:
            yield slot
        finally:
            with self._cond:
                self._readers -= 1
                if self._readers == 0:
                    self._cond.notify_all()

    def begin(self, slot):
        """Drain chunk readers off ``slot`` before it is overwritten."""
        with self._cond:
            while self._readers:
                self._cond.wait()
            self._busy.add(slot)

    def end(self, slot):
        with self._cond:
            self._busy.discard(slot)
            self._cond.notify_all()

    def relocate(self, station, new_slot):
        with self._cond:
            old = self._primary.get(station)
            self._primary[station] = new_slot
            if old is not None and self._holder.get(old) == station:
                del self._holder[old]
            self._holder[new_slot] = station
            self._cond.notify_all()
