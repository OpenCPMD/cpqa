# CPQA is a Quality Assurance framework for CP2K.
# (license header unchanged)

import os

__all__ = ['du', 'tail']


def du(dirname):
    result = 0
    for dirpath, dirnames, filenames in os.walk(dirname):
        result += sum(
            os.path.getsize(os.path.join(dirpath, fn))
            for fn in filenames
        )
    return result


def tail(fn, lines=20):
    """Return the last `lines` lines of file `fn` as a list of strings."""
    with open(fn, 'rb') as f:
        f.seek(0, 2)                     # end of file
        size = f.tell()
        lines_found = 0
        data = b''
        while lines + 1 > lines_found and size > len(data):
            read_size = min(1024, size - len(data))
            f.seek(-(read_size + len(data)), 2)   # seek backwards
            new_data = f.read(read_size)
            data = new_data + data
            lines_found += new_data.count(b'\n')

    if not data:
        return []

    # Split into lines and decode from bytes to string
    all_lines = data.split(b'\n')
    last_lines = all_lines[-lines:]      # last `lines` elements
    return [line.decode('utf-8') for line in last_lines]