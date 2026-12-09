import os
import sys


def restrict_writes(path):
    plate = os.path.abspath(path)
    writable = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def check(event, args):
        if event == 'open' and args[2] & writable:
            if not isinstance(args[0], (str, bytes)) or os.path.abspath(os.fsdecode(args[0])) != plate:
                raise PermissionError('workload permits writes only on the original plate')
        elif event in ('os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink'):
            raise PermissionError('workload permits only the existing plate path')
        elif event == 'os.truncate':
            target = args[0]
            if isinstance(target, int):
                opened, original = os.fstat(target), os.stat(plate)
                if (opened.st_dev, opened.st_ino) == (original.st_dev, original.st_ino):
                    return
            elif os.path.abspath(os.fsdecode(target)) == plate:
                return
            raise PermissionError('truncate outside the original plate')

    sys.addaudithook(check)
