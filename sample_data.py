import hashlib
import struct

from saltstore.layout import CHUNK, SLOT

CAPTURE_ORDER = 'BCADEFGH'
SEALED = dict.fromkeys('ABCDEFGH', SLOT)
SUPPLEMENT = dict.fromkeys('YZ', SLOT // 2)


def wave(station, block, length):
    seed = f'salt-shift-63/{station}/{block}'.encode('ascii')
    raw = bytearray(length)
    raw[::2] = hashlib.shake_256(seed).digest(length // 2)
    if length >= 4:
        code = ord(station[0])
        struct.pack_into('<hh', raw, 0, -100 - code, 500 + code)
    return bytes(raw)


def pieces(station, nbytes):
    for offset in range(0, nbytes, CHUNK):
        yield wave(station, offset // CHUNK, min(CHUNK, nbytes - offset))


def expected_piece(station, total, start, length):
    stop = start + length
    output = bytearray()
    while start < stop:
        base = start // CHUNK * CHUNK
        raw = wave(station, base // CHUNK, min(CHUNK, total - base))
        end = min(base + len(raw), stop)
        if end <= start:
            raise ValueError('sample request outside expected extent')
        output.extend(raw[start - base:end - base])
        start = end
    return bytes(output)


def batch(specs):
    return [(key, size, pieces(key, size)) for key, size in specs]


def expected_span(station):
    return 600 + 2 * ord(station[0])
