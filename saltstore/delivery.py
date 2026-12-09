from .errors import NotReady
from .layout import CHUNK, SLOT, slot_offset
from .samples import Samples


def delivery(plate, run, missing):
    if not run.ready or missing:
        raise NotReady('sealed run is not ready for the delivery device')
    stations = tuple(entry.station for entry in sorted(run.entries, key=lambda entry: entry.station))
    return _read_in_disk_order(plate, stations)


def _read_in_disk_order(plate, stations):
    for slot, station in enumerate(stations):
        base = slot_offset(slot)
        samples = Samples()
        for start in range(0, SLOT, CHUNK):
            raw = plate.read(base + start, CHUNK)
            samples.add(raw)
            yield {'type': 'part', 'station': station, 'offset': start}, raw
        yield samples.result(station), b''
