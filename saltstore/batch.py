from dataclasses import dataclass

from .errors import InvalidBatch
from .layout import SLOT
from .record import valid_key


@dataclass(frozen=True)
class Input:
    station: str
    nbytes: int
    pieces: object


def describe(batch):
    inputs = []
    seen = set()
    for station, nbytes, pieces in batch:
        if len(inputs) == 16:
            raise InvalidBatch('too many recordings in one batch')
        if not valid_key(station) or station in seen:
            raise InvalidBatch('invalid or repeated station in batch')
        if type(nbytes) is not int or not 0 <= nbytes <= SLOT or nbytes % 2:
            raise InvalidBatch('invalid recording size')
        inputs.append(Input(station, nbytes, iter(pieces)))
        seen.add(station)
    if not inputs:
        raise InvalidBatch('batch has no recordings')
    return inputs
