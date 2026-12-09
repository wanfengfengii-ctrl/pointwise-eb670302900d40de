import unittest

import incident


def main():
    suite = unittest.defaultTestLoader.loadTestsFromName('test_archive')
    original = unittest.TextTestRunner(verbosity=2).run(suite)
    incident_status = incident.run('all')
    return 1 if not original.wasSuccessful() or incident_status else 0


if __name__ == '__main__':
    raise SystemExit(main())
