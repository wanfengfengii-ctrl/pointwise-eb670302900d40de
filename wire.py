import json


def send(stream, value, raw=b''):
    header = dict(value, wire_bytes=len(raw))
    stream.write(json.dumps(header, separators=(',', ':')).encode('ascii') + b'\n')
    if raw:
        stream.write(raw)
    stream.flush()


def command(stream):
    line = stream.readline()
    return json.loads(line) if line else None
