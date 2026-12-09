from .framing import decode, encode
from .layout import CELL, cell_offset


class Control:
    def __init__(self, plate):
        self.plate = plate

    def read(self, index, magic):
        return decode(self.plate.read(cell_offset(index), CELL), magic)

    def publish(self, index, magic, number, value):
        encoded = encode(magic, number, value)
        self.plate.write(cell_offset(index), encoded)
        self.plate.sync()

    def clear(self, cells):
        zero = bytes(CELL)
        for index in cells:
            self.plate.write(cell_offset(index), zero)
        self.plate.sync()
