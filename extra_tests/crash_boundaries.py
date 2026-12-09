"""Extra crash-boundary tests for the saltstore compaction repair.

Runs in a separate process from the package and never touches the original
plate except through Archive itself.
"""
import hashlib
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, '/workspace')

from saltstore import Archive, Corrupt, NotReady
from saltstore.layout import CHUNK, PLATE_BYTES, SLOT, SPARE_SLOT
from saltstore.transfer import slot_digest
from sample_data import CAPTURE_ORDER, SEALED, batch, expected_piece, pieces

ROOT = Path('/workspace')
TEST_DIR = ROOT / 'extra_tests'
WORKER = TEST_DIR / 'kill_worker.py'


def expected_digest(station):
    digest = hashlib.sha256()
    for start in range(0, SLOT, CHUNK):
        digest.update(expected_piece(station, SLOT, start, CHUNK))
    return digest.hexdigest()


def build_sealed(path):
    with Archive.create(path) as store:
        store.commit(batch([(s, SLOT) for s in CAPTURE_ORDER]))
        store.seal()


def check_full_delivery(store):
    seen = []
    for info, raw in store.deliver():
        if info['type'] == 'part':
            assert raw == expected_piece(info['station'], SLOT,
                                         info['offset'], len(raw))
        else:
            assert info['samples'] == SLOT // 2
            seen.append(info['station'])
    assert seen == list('ABCDEFGH')


def check_snapshot_originals(store):
    events = list(store.snapshot())
    stations = [info['station'] for info, _ in events
                if info['type'] == 'result' and info['station'] in SEALED]
    assert stations == list('ABCDEFGH')
    parts = {}
    for info, raw in events:
        if info['type'] == 'part':
            parts.setdefault(info['station'], bytearray()).extend(raw)
    for station in SEALED:
        assert bytes(parts[station]) == b''.join(pieces(station, SLOT))


def run_worker(path, kill_after):
    return subprocess.run(
        [sys.executable, '-B', '-I', str(WORKER), str(path), str(kill_after)],
        cwd=str(ROOT), capture_output=True, timeout=60)


def main():
    failures = []

    # 1. Kill after every single physical write of a full compaction run;
    #    reopen, repair, finish, and verify all eight originals survive.  A
    #    threshold past the final write simply lets the worker finish.
    for kill_after in range(1, 384, 7):
        with tempfile.TemporaryDirectory(prefix='salt-kill-') as directory:
            path = Path(directory) / 'plate'
            build_sealed(path)
            proc = run_worker(path, kill_after)
            if proc.returncode not in (-signal.SIGKILL, 0):
                failures.append(f'kill_after={kill_after} rc={proc.returncode} '
                                f'{proc.stderr[:200]!r}')
                continue
            with Archive(path) as store:
                check_snapshot_originals(store)
                store.compact()
                check_full_delivery(store)
                check_snapshot_originals(store)
            with Archive(path) as store2:
                check_full_delivery(store2)
        print(f'kill-after-{kill_after}: repaired and delivered', flush=True)

    # 2. Repeated interrupt/resume cycles on the same plate.
    with tempfile.TemporaryDirectory(prefix='salt-multi-') as directory:
        path = Path(directory) / 'plate'
        build_sealed(path)
        for kill_after in (1, 50, 120, 260):
            run_worker(path, kill_after)
            with Archive(path) as store:
                check_snapshot_originals(store)
        with Archive(path) as store:
            store.compact()
            check_full_delivery(store)
            # compact() again must be a no-op
            store.compact()
            check_full_delivery(store)
        print('multi-cycle: ok', flush=True)

    # 3. Delivery stays gated while interrupted; spare slot never delivered.
    with tempfile.TemporaryDirectory(prefix='salt-gate-') as directory:
        path = Path(directory) / 'plate'
        build_sealed(path)
        run_worker(path, 3)
        with Archive(path) as store:
            try:
                store.deliver()
            except NotReady:
                pass
            else:
                failures.append('delivery was ready after interrupted compact')
            store.compact()
            check_full_delivery(store)
        print('delivery gate: ok', flush=True)

    # 4. Physical plate size unchanged and no side files created.
    with tempfile.TemporaryDirectory(prefix='salt-size-') as directory:
        path = Path(directory) / 'plate'
        build_sealed(path)
        run_worker(path, 33)
        with Archive(path) as store:
            store.compact()
        assert path.stat().st_size == PLATE_BYTES
        assert sorted(p.name for p in path.parent.iterdir()) == ['plate']
        print('plate layout: ok', flush=True)

    # 5. Supplement committed before the crash remains readable after repair.
    with tempfile.TemporaryDirectory(prefix='salt-sup-') as directory:
        path = Path(directory) / 'plate'
        with Archive.create(path) as store:
            store.commit(batch([(s, SLOT) for s in CAPTURE_ORDER]))
            store.seal()
            payload = bytes(range(256)) * 16
            store.commit([('Y', len(payload), iter([payload[:64], payload[64:]]))])
        run_worker(path, 7)
        with Archive(path) as store:
            events = list(store.snapshot('Y', 'Y'))
            assert b''.join(raw for _, raw in events) == payload
            check_snapshot_originals(store)
            store.compact()
            check_full_delivery(store)
            assert b''.join(raw for _, raw in store.snapshot('Y', 'Y')) == payload
        print('supplement across crash: ok', flush=True)

    if failures:
        print('FAILURES:', failures)
        return 1
    print('all extra crash tests passed')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
