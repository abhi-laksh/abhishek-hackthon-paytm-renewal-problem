"""One command for the four practice tracks. Python 3.9+, standard library only.

    python3 solve.py people  data/1000  > people-1000.jsonl
    python3 solve.py memory  data/10000 > memory-10000.jsonl
    python3 solve.py context data/1000  > context-1000.jsonl
    python3 solve.py rush    data/10000 > rush-10000.jsonl            (24 workers)
    python3 solve.py rush    data/10000 --workers 20 > changed.jsonl  (live change)

Each track lives in its own module (people.py, memory.py, context.py, rush.py) and exposes
solve(folder, **options) -> iterable of output rows. Rows are written as JSON Lines to stdout.
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

TRACKS = ('people', 'memory', 'context', 'rush')


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('track', choices=TRACKS)
    cli.add_argument('folder', type=Path, help='A practice data folder, e.g. data/1000')
    cli.add_argument('--workers', type=int, default=24, help='rush only: number of workers (default 24)')
    args = cli.parse_args()
    if not args.folder.is_dir():
        sys.exit('No such data folder: %s' % args.folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    module = importlib.import_module(args.track)
    options = {'workers': args.workers} if args.track == 'rush' else {}
    written = 0
    try:
        for row in module.solve(args.folder, **options):
            print(json.dumps(row, allow_nan=False))
            written += 1
    except (KeyError, TypeError, ValueError, OSError) as error:
        sys.exit('ERROR %s track stopped after %d rows, output is incomplete: %s: %s'
                 % (args.track, written, type(error).__name__, error))


if __name__ == '__main__':
    main()
