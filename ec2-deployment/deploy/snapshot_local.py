"""Create a migration snapshot after the administrator pauses local writes."""
import argparse
from pathlib import Path
import shutil
import sqlite3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--tickets', required=True)
    parser.add_argument('--contacts', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    source = Path(args.database).resolve()
    if not source.is_file():
        parser.error('Source database does not exist.')
    target = Path(args.output).resolve()
    for item in (Path(args.tickets).resolve(), Path(args.contacts).resolve()):
        if target == item or target.is_relative_to(item):
            parser.error('Output must be outside source data directories.')
    target.mkdir(parents=True, exist_ok=False)
    src = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
    dst = sqlite3.connect(target / 'urjachitra.sqlite3')
    try:
        src.backup(dst)
        # Clear only copied sessions; do not change the working local database.
        dst.execute('DELETE FROM sessions')
        dst.commit()
        if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Copied database failed integrity verification.')
    finally:
        dst.close()
        src.close()
    for original, name in ((args.tickets, 'ticket'), (args.contacts, 'customer_details')):
        folder = Path(original)
        if folder.is_dir():
            shutil.copytree(folder, target / name)
        else:
            (target / name).mkdir()
    print('Snapshot created. Source data was not changed. Protect the exported files.')


if __name__ == '__main__':
    main()
