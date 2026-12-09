CHUNK = 64 * 1024
SLOT = 4 * 1024 * 1024
SEALED_SLOTS = 8
SUPPLEMENT = SEALED_SLOTS * SLOT
SPARE_SLOT = SEALED_SLOTS + 1
CONTROL = (SPARE_SLOT + 1) * SLOT
CELL = 4096
CONTROL_CELLS = 64
PLATE_BYTES = CONTROL + CONTROL_CELLS * CELL

CATALOG_CELLS = (0, 1)
CAPTURE_CELLS = range(2, 10)
SUPPLEMENT_CELLS = range(10, 42)


def slot_offset(slot):
    if not 0 <= slot <= SPARE_SLOT:
        raise ValueError('slot outside plate')
    return slot * SLOT


def cell_offset(cell):
    if not 0 <= cell < CONTROL_CELLS:
        raise ValueError('control cell outside plate')
    return CONTROL + cell * CELL
