from dataclasses import dataclass

from .catalog import read_run
from .errors import Corrupt
from .payload import matches
from .placement import check_replay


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


def reopen(plate, control, capture, supplement):
    run = read_run(control)
    if not run.sealed:
        return Reopened(run, frozenset(), _read_batches(plate, capture, False), [])
    missing = frozenset(entry.station for entry in run.entries if not matches(plate, entry))
    return Reopened(run, missing, [], _read_batches(plate, supplement, True))
