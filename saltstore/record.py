import re
from dataclasses import dataclass, replace

from .layout import CONTROL, SLOT, slot_offset

_KEY = re.compile(r'[A-Z][A-Z0-9_-]{0,23}\Z')
_DIGEST = re.compile(r'[0-9a-f]{64}\Z')


def valid_key(value):
    return isinstance(value, str) and _KEY.fullmatch(value) is not None


@dataclass(frozen=True)
class Recording:
    station: str
    offset: int
    nbytes: int
    digest: str

    @property
    def slot(self):
        return self.offset // SLOT

    def in_slot(self, slot):
        return replace(self, offset=slot_offset(slot))

    def serialize(self):
        return [self.station, self.offset, self.nbytes, self.digest]

    @classmethod
    def parse(cls, value):
        if not isinstance(value, list) or len(value) != 4:
            raise ValueError('invalid recording record')
        station, offset, nbytes, digest = value
        if not valid_key(station) or not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
            raise ValueError('invalid recording identity')
        if type(offset) is not int or type(nbytes) is not int:
            raise ValueError('invalid recording extent')
        if offset % 2 or nbytes % 2 or not 0 <= nbytes <= SLOT or not 0 <= offset <= CONTROL - nbytes:
            raise ValueError('recording extent outside payload area')
        return cls(station, offset, nbytes, digest)
