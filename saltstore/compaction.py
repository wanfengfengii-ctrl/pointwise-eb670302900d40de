from .errors import Corrupt, NotReady, Unavailable
from .layout import SPARE_SLOT
from .transfer import slot_digest, verified_copy


def arrange(plate, run, missing, locations):
    if not run.sealed:
        raise NotReady('capture is not sealed')
    if missing:
        raise Unavailable(','.join(sorted(missing)))
    physical = {entry.slot: entry for entry in run.entries}
    slots = {entry.station: entry.slot for entry in run.entries}
    for target, station in enumerate(sorted(slots)):
        source = slots[station]
        if target == source:
            continue
        displaced = physical[target]
        incoming = physical[source]
        _exchange(plate, locations, target, source, SPARE_SLOT,
                  displaced, incoming)
        physical[target] = incoming.in_slot(target)
        physical[source] = displaced.in_slot(source)
        slots[station] = target
        slots[displaced.station] = source
    entries = tuple(physical[slot] for slot in range(len(physical)))
    for entry in entries:
        if slot_digest(plate, entry.slot) != entry.digest:
            raise Corrupt(f'compaction damaged station {entry.station}')
    return entries


def _exchange(plate, locations, target, source, scratch, displaced, incoming):
    # Phase A: the displaced station gains a complete spare copy before any
    # sealed slot is overwritten.
    verified_copy(plate, target, scratch, displaced.digest)
    locations.relocate(displaced.station, scratch)
    # Phase B: overwrite the target slot with the incoming station, after
    # draining chunk readers; the displaced content stays readable on scratch.
    locations.begin(target)
    try:
        verified_copy(plate, source, target, incoming.digest)
    finally:
        locations.end(target)
    locations.relocate(incoming.station, target)
    # Phase C: move the displaced station from scratch onto the source slot;
    # until the source is drained its old incoming content remains readable.
    locations.begin(source)
    try:
        verified_copy(plate, scratch, source, displaced.digest)
    finally:
        locations.end(source)
    locations.relocate(displaced.station, source)
