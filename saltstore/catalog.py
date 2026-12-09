from dataclasses import dataclass

from .errors import Corrupt
from .layout import CATALOG_CELLS, SEALED_SLOTS, SLOT
from .record import Recording

_MAGIC = b'RUN1'


@dataclass(frozen=True)
class Run:
    number: int
    entries: tuple
    ready: bool

    @property
    def sealed(self):
        return bool(self.entries)


def _parse(number, body):
    ready = body['ready']
    entries = tuple(Recording.parse(item) for item in body['entries'])
    if type(ready) is not bool or len(entries) not in (0, SEALED_SLOTS):
        raise ValueError('invalid sealed run')
    if entries:
        if {entry.slot for entry in entries} != set(range(SEALED_SLOTS)):
            raise ValueError('invalid sealed slot coverage')
        if len({entry.station for entry in entries}) != SEALED_SLOTS:
            raise ValueError('duplicate sealed station')
        if any(entry.nbytes != SLOT or entry.offset % SLOT for entry in entries):
            raise ValueError('invalid sealed slot extent')
    if ready:
        physical = [entry.station for entry in sorted(entries, key=lambda entry: entry.offset)]
        if not entries or physical != sorted(physical):
            raise ValueError('invalid delivery order')
    return Run(number, entries, ready)


def read_run(control):
    candidates = []
    for index in CATALOG_CELLS:
        item = control.read(index, _MAGIC)
        if item is not None:
            try:
                candidates.append(_parse(*item))
            except (TypeError, KeyError, ValueError):
                continue
    if not candidates:
        raise Corrupt('no readable run catalog')
    return max(candidates, key=lambda entry: entry.number)


def publish_run(control, previous, entries, ready):
    number = 1 if previous is None else previous.number + 1
    body = {'ready': ready, 'entries': [entry.serialize() for entry in entries]}
    run = _parse(number, body)
    control.publish(CATALOG_CELLS[number % len(CATALOG_CELLS)], _MAGIC, number, body)
    return run
