import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_read import ReadAudit, audit_physical
from sample_data import CAPTURE_ORDER, SEALED, SUPPLEMENT
from saltstore.layout import CHUNK, PLATE_BYTES, SLOT
from workload_client import Client, RemoteError

MARKER = 'SALT_ARCHIVE_CYCLE_BROKEN'


def prepare(client):
    print('capture confirmed:', client.put([(station, SLOT) for station in CAPTURE_ORDER]), flush=True)
    client.request('seal')


def check_resources(path, peak, failures):
    plate_bytes = path.stat().st_size
    files = sorted(file.name for file in path.parent.iterdir())
    print(f'plate_bytes={plate_bytes} python_peak_bytes={peak} files={files}', flush=True)
    if plate_bytes != PLATE_BYTES or files != [path.name] or peak > 2 * 1024 * 1024:
        failures.add('RESOURCE_BOUND')


def read(client, expected, label, first=None, last=None, deliver=False):
    audit = ReadAudit(label, expected)
    try:
        if deliver:
            opened = client.request('delivery')
        else:
            opened = client.request('snapshot', first=first, last=last)
        client.consume(opened['cursor'], audit)
    except RemoteError as exc:
        audit.error(str(exc))
    return audit.ok()


def supplement(client):
    receipt = client.put(list(SUPPLEMENT.items()))
    print('supplement confirmed:', receipt, flush=True)
    return receipt.get('area') == 'supplement' and receipt.get('number') == 1


def check_delivery(client, path, failures):
    if not read(client, SEALED, 'device', deliver=True):
        failures.add('DELIVERY')
    if not audit_physical(path, SEALED, 'physical slots'):
        failures.add('PHYSICAL_ORDER')


def paused(path):
    failures = set()
    with Client(path, create=True) as client:
        prepare(client)
        old = ReadAudit('old snapshot', {key: SEALED[key] for key in 'BCDEFGH'})
        cursor = client.request('snapshot', first='B')['cursor']
        client.consume(cursor, old, count=SLOT // (2 * CHUNK))
        if old.offset != SLOT // 2 or old.errors:
            failures.add('OLD_SNAPSHOT_PREFIX')
        client.request('start', mode='full')
        print('paused physical write:', client.request('wait'), flush=True)
        try:
            client.request('delivery')
        except RemoteError as exc:
            if exc.name != 'NotReady':
                failures.add('DELIVERY_GATE')
        else:
            failures.add('DELIVERY_GATE')
        if not supplement(client):
            failures.add('SUPPLEMENT_RECEIPT')
        if not read(client, SUPPLEMENT, 'paused new snapshot', first='Y'):
            failures.add('LIVE_SUPPLEMENT')
        try:
            client.consume(cursor, old)
        except RemoteError as exc:
            old.error(str(exc))
        if not old.ok():
            failures.add('LIVE_SNAPSHOT_BYTES' if old.bad_bytes else 'LIVE_SNAPSHOT_RESULT')
        try:
            client.request('finish')
        except RemoteError as exc:
            print('finish:', exc, flush=True)
            failures.add('LIVE_FINISH')
        check_delivery(client, path, failures)
        check_resources(path, client.request('peak')['peak'], failures)
    check_resources(path, client.exit_peak, failures)
    return failures


def interrupted(path, mode):
    failures = set()
    with Client(path, create=True) as client:
        prepare(client)
        client.request('start', mode=mode)
        write = client.request('wait')
        print(f'{mode} physical write:', write, flush=True)
        requested, written = write['requested'], write['written']
        valid_cut = 0 < written < requested if mode == 'torn' else 0 < written == requested
        if not valid_cut:
            raise RuntimeError('fixture observed the wrong I/O boundary')
        if not supplement(client):
            failures.add('SUPPLEMENT_RECEIPT')
        check_resources(path, client.request('peak')['peak'], failures)
        print('strong stop returncode:', client.kill(), 'plate:', path.name, flush=True)
    with Client(path, create=False) as reopened:
        if not read(reopened, SEALED, 'cold sealed', last='H'):
            failures.add('COLD_SEALED_BYTES')
        if not read(reopened, SUPPLEMENT, 'cold supplement', first='Y'):
            failures.add('COLD_SUPPLEMENT')
        try:
            reopened.request('compact')
        except RemoteError as exc:
            print('cold compaction:', exc, flush=True)
            failures.add('COLD_CONTINUE')
        else:
            check_delivery(reopened, path, failures)
        check_resources(path, reopened.request('peak')['peak'], failures)
    check_resources(path, reopened.exit_peak, failures)
    return failures


def run(case):
    scenarios = {
        'paused-cycle': paused,
        'torn-cycle': lambda path: interrupted(path, 'torn'),
        'written-cycle': lambda path: interrupted(path, 'full'),
    }
    selected = {
        'reproduce': ('paused-cycle', 'torn-cycle'),
        'all': tuple(scenarios),
    }.get(case, (case,))
    results = {}
    for label in selected:
        with TemporaryDirectory(prefix='salt-shift-') as directory:
            results[label] = scenarios[label](Path(directory) / 'plate')
        print(label, 'observed deviations:', sorted(results[label]), flush=True)
    if ('LIVE_SNAPSHOT_BYTES' in results.get('paused-cycle', ()) and
            'COLD_SEALED_BYTES' in results.get('torn-cycle', ())):
        print(MARKER, flush=True)
    return int(any(results.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', default='all', choices=('paused-cycle', 'torn-cycle', 'written-cycle', 'reproduce', 'all'))
    return run(parser.parse_args().case)


if __name__ == '__main__':
    raise SystemExit(main())
