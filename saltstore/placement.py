from .errors import Capacity, Corrupt, InvalidBatch
from .layout import SEALED_SLOTS, SLOT, SUPPLEMENT


def capture_offsets(existing, inputs):
    if len(existing) + len(inputs) > SEALED_SLOTS:
        raise Capacity('capture area is full')
    previous = {entry.station for entry in existing}
    for item in inputs:
        if item.nbytes != SLOT or item.station in previous:
            raise InvalidBatch('initial capture needs a full slot and a new station')
    return [(len(existing) + index) * SLOT for index in range(len(inputs))]


def supplement_offsets(existing, inputs):
    offset = SUPPLEMENT if not existing else existing[-1].offset + existing[-1].nbytes
    offsets = []
    for item in inputs:
        offsets.append(offset)
        offset += item.nbytes
    if offset > SUPPLEMENT + SLOT:
        raise Capacity('supplement area is full')
    return offsets


def check_replay(records, supplement):
    if not supplement and len(records) > SEALED_SLOTS:
        raise Corrupt('capture journal has too many slots')
    offset = SUPPLEMENT if supplement else 0
    limit = SUPPLEMENT + SLOT if supplement else SUPPLEMENT
    seen = set()
    for entry in records:
        if entry.offset != offset or offset + entry.nbytes > limit:
            raise Corrupt('journal extents are not contiguous')
        if not supplement and (entry.nbytes != SLOT or entry.station in seen):
            raise Corrupt('invalid capture extent')
        offset += entry.nbytes
        seen.add(entry.station)
