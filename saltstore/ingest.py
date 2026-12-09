from .batch import describe
from .payload import receive
from .placement import capture_offsets, supplement_offsets


def commit_batch(plate, journal, groups, batch, supplement):
    inputs = describe(batch)
    journal.ensure_room(len(groups))
    existing = [entry for group in groups for entry in group]
    arrange = supplement_offsets if supplement else capture_offsets
    offsets = arrange(existing, inputs)
    additions = tuple(receive(plate, offset, item) for offset, item in zip(offsets, inputs))
    plate.sync()
    number = journal.confirm(len(groups), additions)
    groups.append(additions)
    return {'area': 'supplement' if supplement else 'capture', 'number': number}
