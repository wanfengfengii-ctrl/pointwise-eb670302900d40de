import os

from .errors import Corrupt
from .layout import PLATE_BYTES


class Plate:
    def __init__(self, path, create=False, write_at=None):
        mode = os.O_RDWR
        if create:
            mode |= os.O_CREAT | os.O_EXCL
        self.fd = os.open(path, mode, 0o600)
        self._write_at = os.pwrite if write_at is None else write_at
        try:
            if create:
                os.ftruncate(self.fd, PLATE_BYTES)
            if os.fstat(self.fd).st_size != PLATE_BYTES:
                raise Corrupt('plate has an invalid length')
        except BaseException:
            self.close()
            raise

    def read(self, offset, length):
        self._check_range(offset, length)
        data = os.pread(self.fd, length, offset)
        if len(data) != length:
            raise OSError('short plate read')
        return data

    def write(self, offset, data):
        self._check_range(offset, len(data))
        remaining = memoryview(data)
        while remaining:
            written = self._write_at(self.fd, remaining, offset)
            if not 0 < written <= len(remaining):
                raise OSError('plate write made no progress')
            offset += written
            remaining = remaining[written:]

    def sync(self):
        os.fsync(self.fd)

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)

    @staticmethod
    def _check_range(offset, length):
        if not 0 <= offset <= PLATE_BYTES or not 0 <= length <= PLATE_BYTES - offset:
            raise ValueError('I/O outside fixed plate')
