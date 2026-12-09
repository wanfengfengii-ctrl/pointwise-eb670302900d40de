import sys
import tracemalloc

from disk_guard import restrict_writes
from fault_gate import FaultGate
from saltstore import Archive, ArchiveError
from saltstore.layout import CHUNK
from wire import command, send


class Worker:
    def __init__(self, incoming, outgoing, path, create):
        self.incoming = incoming
        self.outgoing = outgoing
        self.gate = FaultGate()
        self.cursors = {}
        self.next_id = 1
        opener = Archive.create if create else Archive
        self.store = opener(path, write_at=self.gate.write)

    def pieces(self, size):
        remaining = size
        while remaining:
            amount = min(CHUNK, remaining)
            block = self.incoming.read(amount)
            if len(block) != amount:
                raise EOFError('fixture input ended early')
            yield block
            remaining -= amount

    def open_cursor(self, iterator):
        number = self.next_id
        self.next_id += 1
        self.cursors[number] = iterator
        return {'cursor': number}

    def read_cursor(self, number, count):
        iterator = self.cursors[number]
        for _ in range(count):
            try:
                info, raw = next(iterator)
            except StopIteration:
                del self.cursors[number]
                return {'done': True}
            send(self.outgoing, info, raw)
        return {'done': False}

    def call(self, request):
        op = request['op']
        if op == 'put':
            specs = [(station, size, self.pieces(size)) for station, size in request['specs']]
            return self.store.commit(specs)
        if op == 'seal':
            self.store.seal()
        elif op == 'snapshot':
            iterator = self.store.snapshot(request.get('first'), request.get('last'))
            return self.open_cursor(iterator)
        elif op == 'delivery':
            return self.open_cursor(self.store.deliver())
        elif op == 'read':
            return self.read_cursor(request['cursor'], request['count'])
        elif op == 'start':
            self.gate.run(self.store.compact, request['mode'])
        elif op == 'wait':
            return self.gate.await_write()
        elif op == 'finish':
            self.gate.finish()
        elif op == 'compact':
            self.store.compact()
        elif op == 'peak':
            return {'peak': tracemalloc.get_traced_memory()[1]}
        else:
            raise ValueError(f'unknown fixture operation {op!r}')
        return {}

    def serve(self):
        send(self.outgoing, {'type': 'ready'})
        try:
            while (request := command(self.incoming)) is not None:
                if request['op'] == 'bye':
                    self.store.close()
                    send(self.outgoing, {'type': 'reply', 'value': {'peak': tracemalloc.get_traced_memory()[1]}})
                    return
                try:
                    value = self.call(request)
                    send(self.outgoing, {'type': 'reply', 'value': value})
                except ArchiveError as exc:
                    send(self.outgoing, {'type': 'error', 'name': type(exc).__name__, 'message': str(exc)})
        finally:
            self.store.close()


def main():
    path, mode = sys.argv[1:]
    restrict_writes(path)
    tracemalloc.start()
    Worker(sys.stdin.buffer, sys.stdout.buffer, path, mode == 'create').serve()


if __name__ == '__main__':
    main()
