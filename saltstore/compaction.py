from .errors import NotReady, Unavailable
from .layout import SPARE_SLOT
from .transfer import exchange


def arrange(plate, run, missing):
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
        exchange(plate, target, source, SPARE_SLOT)
        physical[target] = incoming.in_slot(target)
        physical[source] = displaced.in_slot(source)
        slots[station] = target
        slots[displaced.station] = source
    return tuple(physical[slot] for slot in range(len(physical)))
