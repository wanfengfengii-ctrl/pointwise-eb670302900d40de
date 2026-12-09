import re
import subprocess
import sys


def main():
    result = subprocess.run([sys.executable, '-B', 'incident.py', '--case', 'written-cycle'],
                            capture_output=True, text=True, timeout=105, check=False)
    print(result.stdout, end='', flush=True)
    if result.returncode not in (0, 1) or result.stderr:
        raise AssertionError((result.returncode, result.stderr))
    assert re.search(r'^full physical write:', result.stdout, re.M)
    assert re.search(r'^strong stop returncode: -9', result.stdout, re.M)
    assert all(label in result.stdout for label in ('cold sealed', 'cold supplement', 'written-cycle observed deviations:'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
