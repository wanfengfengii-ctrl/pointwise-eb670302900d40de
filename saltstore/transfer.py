import hashlib

from .layout import CHUNK, SLOT, slot_offset


def slot_digest(plate, slot):
    digest = hashlib.sha256()
    base = slot_offset(slot)
    for offset in range(0, SLOT, CHUNK):
        digest.update(plate.read(base + offset, CHUNK))
    return digest.hexdigest()


def verified_copy(plate, source, target, expected):
    """Copy one 4 MiB slot and prove the destination matches the original."""
    digest = hashlib.sha256()
    src_base, dst_base = slot_offset(source), slot_offset(target)
    for offset in range(0, SLOT, CHUNK):
        block = plate.read(src_base + offset, CHUNK)
        plate.write(dst_base + offset, block)
        digest.update(block)
    plate.sync()
    if digest.hexdigest() != expected:
        raise OSError('verified copy read an unexpected source extent')
    if slot_digest(plate, target) != expected:
        raise OSError('verified copy left a mismatched destination')


def restore_copy(plate, source, target, expected):
    """Copy a slot whose source was already digest-verified by the caller."""
    src_base, dst_base = slot_offset(source), slot_offset(target)
    for offset in range(0, SLOT, CHUNK):
        block = plate.read(src_base + offset, CHUNK)
        plate.write(dst_base + offset, block)
    plate.sync()
    if slot_digest(plate, target) != expected:
        raise OSError('restore copy left a mismatched destination')
