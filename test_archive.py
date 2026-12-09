import os
import struct
import tempfile
import unittest
from pathlib import Path

from saltstore import Archive, InvalidBatch, NotReady
from saltstore.layout import CHUNK, PLATE_BYTES, SLOT, SUPPLEMENT_CELLS, cell_offset
from sample_data import CAPTURE_ORDER, batch, expected_piece, expected_span


class ArchiveRegression(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='salt-normal-')
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'plate'

    def test_incomplete_batch_does_not_replace_confirmed_capture(self):
        with Archive.create(self.path) as store:
            receipt = store.commit(batch([('B', SLOT)]))
            self.assertEqual(receipt, {'area': 'capture', 'number': 1})
            with self.assertRaises(InvalidBatch):
                store.commit(batch([('C', SLOT)]) + [('D', SLOT, iter([b'\x00\x01']))])
            self.assertEqual(list(store.snapshot('C', 'Z')), [])
            with self.assertRaises(NotReady):
                store.deliver()
        with Archive(self.path) as store:
            entry, raw = next(store.snapshot())
            self.assertEqual((entry['station'], raw), ('B', expected_piece('B', SLOT, 0, CHUNK)))
            self.assertEqual(list(store.snapshot('C')), [])
            self.assertEqual(store.commit(batch([('C', SLOT)]))['number'], 2)

    def test_seal_sort_deliver_and_cold_resume(self):
        with Archive.create(self.path) as store:
            store.commit(batch([(station, SLOT) for station in CAPTURE_ORDER]))
            store.seal()
            old = store.snapshot('A', 'A')
            values = struct.pack('<hhh', -32768, 32767, 2)
            store.commit([('A', len(values), iter([values[:1], values[1:]])), ('Z', 0, iter(()))])
            self.assertEqual(next(old)[1], expected_piece('A', SLOT, 0, CHUNK))
            self.assertEqual(next(store.snapshot('A', 'A'))[1], values)
            with self.assertRaises(NotReady):
                store.deliver()
            store.compact()
            self._check_delivery(store)
        with Archive(self.path) as store:
            self._check_delivery(store)
            self.assertEqual(list(store.snapshot('Z', 'Z')), [
                ({'type': 'result', 'station': 'Z', 'samples': 0, 'span': None}, b'')])
            newer = list(store.snapshot('A', 'A'))
            self.assertEqual(newer[0][1], values)
            self.assertEqual(newer[-1][0]['span'], 65535)
            self.assertEqual(store.commit([('Y', 0, iter(()))])['number'], 2)
        self.assertEqual(os.stat(self.path).st_size, PLATE_BYTES)

    def test_unfinished_tail_confirmation_is_ignored(self):
        with Archive.create(self.path) as store:
            store.commit(batch([(station, SLOT) for station in CAPTURE_ORDER]))
            store.seal()
            store.commit([('X', 2, iter([b'\x02\x01']))])
        fd = os.open(self.path, os.O_RDWR)
        try:
            os.pwrite(fd, b'TAIL\x02\x00\x00', cell_offset(SUPPLEMENT_CELLS[1]))
            os.fsync(fd)
        finally:
            os.close(fd)
        with Archive(self.path) as store:
            self.assertEqual(next(store.snapshot('X', 'X'))[1], b'\x02\x01')
            self.assertEqual(list(store.snapshot('Y', 'Z')), [])
            self.assertEqual(store.commit([('Z', 0, iter(()))])['number'], 2)

    def _check_delivery(self, store):
        delivered = []
        for info, raw in store.deliver():
            station = info['station']
            if info['type'] == 'part':
                self.assertEqual(raw, expected_piece(station, SLOT, info['offset'], len(raw)))
            else:
                self.assertEqual(info['samples'], SLOT // 2)
                self.assertEqual(info['span'], expected_span(station))
                delivered.append(station)
        self.assertEqual(delivered, list('ABCDEFGH'))


if __name__ == '__main__':
    unittest.main()
