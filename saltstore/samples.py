import sys
from array import array


class Samples:
    def __init__(self):
        self.count = 0
        self.low = None
        self.high = None

    def add(self, raw):
        if not raw:
            return
        values = array('h')
        values.frombytes(raw)
        if sys.byteorder != 'little':
            values.byteswap()
        low, high = min(values), max(values)
        self.low = low if self.low is None else min(self.low, low)
        self.high = high if self.high is None else max(self.high, high)
        self.count += len(values)

    def result(self, station):
        span = None if self.count == 0 else self.high - self.low
        return {'type': 'result', 'station': station, 'samples': self.count, 'span': span}
