from .errors import Unavailable
from .layout import CHUNK
from .samples import Samples


class Cursor:
    def __init__(self, plate, entries):
        self.plate = plate
        self.entries = iter(entries)
        self.current = None
        self.position = 0
        self.samples = Samples()

    def __iter__(self):
        return self

    def __next__(self):
        if self.current is None:
            self.current, unavailable = next(self.entries)
            if unavailable:
                station = self.current.station
                self.current = None
                raise Unavailable(station)
            self.position = 0
            self.samples = Samples()
        entry = self.current
        if self.position == entry.nbytes:
            self.current = None
            return self.samples.result(entry.station), b''
        start = self.position
        raw = self.plate.read(entry.offset + start, min(CHUNK, entry.nbytes - start))
        self.samples.add(raw)
        self.position += len(raw)
        return {'type': 'part', 'station': entry.station, 'offset': start}, raw
