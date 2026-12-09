from .errors import Unavailable
from .layout import CHUNK, slot_offset
from .samples import Samples


class Cursor:
    def __init__(self, plate, entries, locations):
        self.plate = plate
        self.entries = iter(entries)
        self.locations = locations
        self.current = None
        self.unavailable = False
        self.position = 0
        self.samples = Samples()

    def __iter__(self):
        return self

    def __next__(self):
        if self.current is None:
            self.current, unavailable, routed = next(self.entries)
            self.unavailable = unavailable
            self.routed = routed
            self.position = 0
            self.samples = Samples()
        entry = self.current
        if self.unavailable:
            station = entry.station
            self.current = None
            raise Unavailable(station)
        if self.position == entry.nbytes:
            self.current = None
            return self.samples.result(entry.station), b''
        start = self.position
        if self.routed and self.locations is not None:
            with self.locations.reader(entry.station) as slot:
                base = slot_offset(slot)
                raw = self.plate.read(base + start,
                                      min(CHUNK, entry.nbytes - start))
        else:
            raw = self.plate.read(entry.offset + start,
                                  min(CHUNK, entry.nbytes - start))
        self.samples.add(raw)
        self.position += len(raw)
        return {'type': 'part', 'station': entry.station, 'offset': start}, raw
