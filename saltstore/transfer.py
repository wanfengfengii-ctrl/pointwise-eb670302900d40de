from .layout import CHUNK, SLOT, slot_offset


def copy_slot(plate, source, target):
    start, end = slot_offset(source), slot_offset(target)
    for offset in range(0, SLOT, CHUNK):
        plate.write(end + offset, plate.read(start + offset, CHUNK))
    plate.sync()


def exchange(plate, left, right, scratch):
    copy_slot(plate, left, scratch)
    copy_slot(plate, right, left)
    copy_slot(plate, scratch, right)
