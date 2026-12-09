import hashlib
import json

from sample_data import expected_piece, expected_span
from saltstore.layout import CHUNK, SLOT


class ReadAudit:
    def __init__(self, label, expected):
        self.label = label
        self.expected = expected
        self.finished = []
        self.offset = 0
        self.digest = hashlib.sha256()
        self.errors = []
        self.bad_bytes = False

    def error(self, message):
        if len(self.errors) < 8:
            self.errors.append(message)

    def add(self, header, raw):
        station = header['station']
        order = tuple(self.expected)
        next_station = order[len(self.finished)] if len(self.finished) < len(order) else None
        if station != next_station:
            self.error(f'expected station {next_station}, read {station}')
        if header['type'] == 'part':
            extent = self.expected.get(station, 0)
            start = header['offset']
            if start != self.offset or not 0 < len(raw) <= CHUNK or not 0 <= start <= extent - len(raw):
                self.error(f'{station} sent an invalid extent at {start}')
            elif raw != expected_piece(station, extent, start, len(raw)):
                if not self.bad_bytes:
                    self.error(f'{station} wrong bytes at {start}, got={hashlib.sha256(raw).hexdigest()[:16]}')
                self.bad_bytes = True
            self.digest.update(raw)
            self.offset += len(raw)
            return
        if header['type'] != 'result' or raw:
            raise ValueError('invalid report event')
        length = self.expected.get(station)
        if length is None or self.offset != length or header['samples'] != length // 2:
            self.error(f'{station} wrong sample count or extent')
        if length is not None and header['span'] != (expected_span(station) if length else None):
            self.error(f'{station} wrong peak-to-peak')
        print(json.dumps({'read': self.label, 'station': station, 'bytes': self.offset,
                          'sha256': self.digest.hexdigest()[:16], 'samples': header['samples'],
                          'peak_to_peak': header['span']}), flush=True)
        self.finished.append(station)
        self.offset = 0
        self.digest = hashlib.sha256()

    def ok(self):
        if self.finished != list(self.expected) or self.offset:
            self.error(f'incomplete result, stations={self.finished}')
        for error in self.errors:
            print(f'{self.label}: {error}', flush=True)
        return not self.errors


def audit_physical(plate, expected, label):
    valid = True
    with plate.open('rb') as source:
        for station in expected:
            digest = hashlib.sha256()
            for offset in range(0, SLOT, CHUNK):
                raw = source.read(CHUNK)
                digest.update(raw)
                if raw != expected_piece(station, SLOT, offset, CHUNK):
                    valid = False
            print(json.dumps({'read': label, 'station': station, 'sha256': digest.hexdigest()[:16]}), flush=True)
    return valid
