import json
import os
import select
import signal
import subprocess
import sys
from pathlib import Path

from sample_data import pieces
from saltstore.layout import CHUNK
from wire import send


class RemoteError(Exception):
    def __init__(self, name, message):
        super().__init__(f'{name}: {message}')
        self.name = name


class Client:
    def __init__(self, plate, create):
        worker = Path(__file__).with_name('worker.py')
        self.process = subprocess.Popen([sys.executable, '-B', str(worker), str(plate),
                                         'create' if create else 'open'],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.buffer = bytearray()
        self.exit_peak = None

    def __enter__(self):
        try:
            message, _ = self.receive()
            if message['type'] != 'ready':
                raise RuntimeError('worker protocol did not start')
        except BaseException:
            self._cleanup()
            raise
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc is None and self.process.poll() is None:
                self.exit_peak = self.request('bye')['peak']
                status = self.process.wait(timeout=10)
                if status:
                    raise RuntimeError(f'worker exit status {status}')
        finally:
            self._cleanup()

    def _cleanup(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=10)
        self.process.stdin.close()
        self.process.stdout.close()

    def _fill(self):
        fd = self.process.stdout.fileno()
        if not select.select([fd], [], [], 35)[0]:
            raise TimeoutError('worker produced no response within the fixture watchdog')
        received = os.read(fd, CHUNK)
        if not received:
            raise EOFError(f'worker output closed early, status={self.process.poll()}')
        self.buffer.extend(received)

    def receive(self):
        while (end := self.buffer.find(b'\n')) < 0:
            self._fill()
            if len(self.buffer) > 8192 and b'\n' not in self.buffer:
                raise ValueError('worker message header is too large')
        header = json.loads(bytes(self.buffer[:end]))
        del self.buffer[:end + 1]
        length = header.pop('wire_bytes')
        if not 0 <= length <= CHUNK:
            raise ValueError('invalid worker message length')
        while len(self.buffer) < length:
            self._fill()
        raw = bytes(self.buffer[:length])
        del self.buffer[:length]
        if header['type'] == 'error':
            raise RemoteError(header['name'], header['message'])
        return header, raw

    def request(self, op, **fields):
        send(self.process.stdin, dict(op=op, **fields))
        return self._reply()

    def put(self, specs):
        send(self.process.stdin, {'op': 'put', 'specs': specs})
        for station, size in specs:
            for raw in pieces(station, size):
                self.process.stdin.write(raw)
        self.process.stdin.flush()
        return self._reply()

    def _reply(self):
        header, raw = self.receive()
        if header['type'] != 'reply' or raw:
            raise ValueError('unexpected worker reply')
        return header['value']

    def consume(self, cursor, audit, count=None):
        while True:
            send(self.process.stdin, {'op': 'read', 'cursor': cursor, 'count': 64 if count is None else count})
            while True:
                header, raw = self.receive()
                if header['type'] == 'reply':
                    break
                audit.add(header, raw)
            if count is not None or header['value']['done']:
                return

    def kill(self):
        self.process.kill()
        status = self.process.wait(timeout=10)
        if status != -signal.SIGKILL:
            raise RuntimeError(f'worker did not exit from SIGKILL: {status}')
        return status
