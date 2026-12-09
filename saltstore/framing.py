import hashlib
import json
import struct

from .layout import CELL

_PREFIX = struct.Struct('<4sQI')
_HASH_BYTES = 16
_HEADER_BYTES = _PREFIX.size + _HASH_BYTES


def _digest(prefix, body):
    checksum = hashlib.blake2s(prefix, digest_size=_HASH_BYTES)
    checksum.update(body)
    return checksum.digest()


def encode(magic, number, value):
    body = json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    if len(body) > CELL - _HEADER_BYTES:
        raise ValueError('control record exceeds cell')
    prefix = _PREFIX.pack(magic, number, len(body))
    return (prefix + _digest(prefix, body) + body).ljust(CELL, b'\x00')


def decode(raw, magic):
    if len(raw) != CELL:
        return None
    actual, number, length = _PREFIX.unpack_from(raw)
    if actual != magic or not number or not 0 < length <= CELL - _HEADER_BYTES:
        return None
    end = _HEADER_BYTES + length
    body = raw[_HEADER_BYTES:end]
    if _digest(raw[:_PREFIX.size], body) != raw[_PREFIX.size:_HEADER_BYTES] or any(raw[end:]):
        return None
    try:
        return number, json.loads(body)
    except (UnicodeError, ValueError):
        return None
