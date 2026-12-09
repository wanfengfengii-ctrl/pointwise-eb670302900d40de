from .catalog import publish_run
from .errors import NotReady
from .layout import SEALED_SLOTS


def seal_run(control, previous, groups):
    entries = tuple(entry for group in groups for entry in group)
    if len(entries) != SEALED_SLOTS:
        raise NotReady('capture needs eight confirmed stations')
    return publish_run(control, previous, entries, ready=False)
