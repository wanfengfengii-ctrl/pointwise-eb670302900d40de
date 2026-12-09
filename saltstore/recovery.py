from dataclasses import dataclass

from .catalog import publish_run, read_run
from .errors import Corrupt
from .layout import SPARE_SLOT
from .payload import matches
from .placement import check_replay
from .transfer import restore_copy, slot_digest


@dataclass
class Reopened:
    run: object
    missing: frozenset
    capture: list
    supplement: list


def _read_batches(plate, journal, supplement):
    groups = journal.replay()
    entries = [entry for group in groups for entry in group]
    check_replay(entries, supplement)
    if any(not matches(plate, entry) for entry in entries):
        raise Corrupt('confirmed journal payload does not match')
    return groups


def _scan(run, plate):
    """Map every station to the slots currently holding an intact copy."""
    found = {}
    for slot in range(SPARE_SLOT + 1):
        digest = slot_digest(plate, slot)
        for entry in run.entries:
            if digest == entry.digest:
                found.setdefault(entry.station, []).append(slot)
    return found


def repair_sealed(plate, control, run):
    """Rebuild a run interrupted while slots were being swapped.

    Compaction always leaves each station with at least one complete,
    digest-verified copy in a sealed slot or the spare slot.  Intact copies
    are located purely by content digest, so an outdated catalog cannot
    misdirect recovery.  A slot whose digest matches nothing (a torn write)
    is free space.  Damaged homes are restored greedily: a home is overwritten
    only when its occupant still has another intact copy.  If the surviving
    copies form a closed cycle, the dependency chain is walked to the spare
    slot and the cycle is rotated through it.  Every step keeps at least one
    intact copy of each station and the routine is safe to re-enter after
    another strong stop.
    """
    catalog = {entry.station: entry for entry in run.entries}
    home = {entry.station: entry.slot for entry in run.entries}
    damaged = sorted(entry.slot for entry in run.entries
                     if not matches(plate, entry))
    if not damaged:
        return run, frozenset()
    wanted = {station for station, slot in home.items() if slot in damaged}

    if wanted - set(_scan(run, plate)):
        return run, frozenset(wanted - set(_scan(run, plate)))

    remaining = set(damaged)
    while remaining:
        holder = _scan(run, plate)
        # Stations whose only intact copy sits in a specific slot.
        sole_holder = {slots[0]: station
                       for station, slots in holder.items() if len(slots) == 1}

        target = next((slot for slot in damaged
                       if slot in remaining and slot not in sole_holder), None)
        if target is None:
            # Every remaining damaged home holds some station's only intact
            # copy: a closed cycle of single-copy stations.  Break it by
            # parking the lowest home's occupant in the spare slot, which
            # gives that station a second intact copy and frees the home.
            start = min(remaining)
            parked = sole_holder[start]
            restore_copy(plate, start, SPARE_SLOT, catalog[parked].digest)
            # Fill start with the station whose home it is; that station's
            # old slot becomes free, so follow home() pointers around the
            # cycle until the parked station lands back in its own home.
            free_slot = start
            while True:
                wanted = next(name for name, slot in home.items()
                              if slot == free_slot)
                holder = _scan(run, plate)
                source = next(slot for slot in holder[wanted]
                              if slot != free_slot)
                restore_copy(plate, source, free_slot,
                             catalog[wanted].digest)
                remaining.discard(free_slot)
                if wanted == parked:
                    break
                free_slot = source
            continue

        station = next(name for name, slot in home.items() if slot == target)
        if station not in holder:
            raise Corrupt(
                f'surviving copy of {station} vanished during repair')
        source = next((slot for slot in holder[station] if slot != target),
                      holder[station][0])
        if source != target:
            restore_copy(plate, source, target, catalog[station].digest)
        remaining.discard(target)

    rebuilt = tuple(catalog[entry.station].in_slot(entry.slot)
                    for entry in sorted(run.entries, key=lambda item: item.slot))
    for entry in rebuilt:
        if slot_digest(plate, entry.slot) != entry.digest:
            raise Corrupt('sealed repair left a damaged slot')
    return publish_run(control, run, rebuilt, ready=False), frozenset()


def reopen(plate, control, capture, supplement):
    run = read_run(control)
    if not run.sealed:
        return Reopened(run, frozenset(), _read_batches(plate, capture, False), [])
    run, missing = repair_sealed(plate, control, run)
    return Reopened(run, missing, [], _read_batches(plate, supplement, True))
