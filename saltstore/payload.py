import hashlib

from .errors import InvalidBatch
from .layout import CHUNK
from .record import Recording


def receive(plate, offset, item):
    digest = hashlib.sha256()
    position = 0
    for piece in item.pieces:
        if not isinstance(piece, bytes) or not 0 < len(piece) <= CHUNK:
            raise InvalidBatch('invalid input piece')
        if len(piece) > item.nbytes - position:
            raise InvalidBatch('recording is longer than declared')
        plate.write(offset + position, piece)
        digest.update(piece)
        position += len(piece)
    if position != item.nbytes:
        raise InvalidBatch('recording is shorter than declared')
    return Recording(item.station, offset, item.nbytes, digest.hexdigest())


def matches(plate, entry):
    digest = hashlib.sha256()
    for position in range(0, entry.nbytes, CHUNK):
        digest.update(plate.read(entry.offset + position, min(CHUNK, entry.nbytes - position)))
    return digest.hexdigest() == entry.digest
