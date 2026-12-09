from .errors import Capacity, Corrupt
from .layout import CAPTURE_CELLS, SUPPLEMENT_CELLS
from .record import Recording


class Journal:
    def __init__(self, control, supplement):
        self.control = control
        self.cells = SUPPLEMENT_CELLS if supplement else CAPTURE_CELLS
        self.magic = b'TAIL' if supplement else b'FEED'

    def replay(self):
        groups = []
        for number, cell in enumerate(self.cells, 1):
            record = self.control.read(cell, self.magic)
            if record is None:
                break
            sequence, values = record
            if sequence != number:
                raise Corrupt('journal batch sequence is out of order')
            if not isinstance(values, list) or not values or len(values) > 16:
                raise Corrupt('journal batch has no readable entries')
            try:
                groups.append(tuple(Recording.parse(item) for item in values))
            except ValueError as exc:
                raise Corrupt('invalid journal entry') from exc
        return groups

    def ensure_room(self, used):
        if used >= len(self.cells):
            raise Capacity('confirmation journal is full')

    def confirm(self, used, records):
        self.ensure_room(used)
        self.control.publish(self.cells[used], self.magic, used + 1,
                             [entry.serialize() for entry in records])
        return used + 1

    def retire(self):
        self.control.clear(self.cells)
