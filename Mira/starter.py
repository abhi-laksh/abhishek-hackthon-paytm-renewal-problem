"""Python 3.9+ entry for the shuttle challenge. Same command as the kit's starter.

    python3 starter.py data/1000/shuttle > pilot.jsonl
    python3 starter.py <any folder with the same files> > answers.jsonl

No model calls and no extra packages: every scored field is computed from the records.
"""
import argparse
import json
import sys
from pathlib import Path

from chief.engine import EMPTY, GROUPS, Chief
from chief.store import Store

TABLES = ['aliases', 'dispatch', 'mail', 'notes', 'staff']


def read(folder, name):
    with (folder / (name + ".jsonl")).open(encoding="utf-8-sig") as records:
        for number, line in enumerate(records, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except ValueError as error:
                print("WARNING %s.jsonl line %d skipped: %s" % (name, number, error), file=sys.stderr)


def prepare(tables):
    """Index the records by organisation and address, rider or trip. Each run uses one company size."""
    store = Store.from_tables(tables)
    if store.replays:
        print("INFO %d exact duplicate records ignored" % store.replays, file=sys.stderr)
    return Chief(store)


def answer(question, context):
    """The four named groups from GUIDE.md, with explicit None for null."""
    return context.answer(question)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("folder", type=Path, help="Directory containing questions.jsonl")
    cli.add_argument("--inspect", action="store_true", help="List counts and exit")
    args = cli.parse_args()
    missing = [name for name in TABLES + ["questions"] if not (args.folder / (name + ".jsonl")).is_file()]
    if missing:
        sys.exit("Missing input files in %s: %s" % (args.folder, ", ".join(n + ".jsonl" for n in missing)))
    if args.inspect:
        for name in TABLES + ["questions"]:
            print(name, sum(1 for _ in read(args.folder, name)))
        print("Output fields", "q", *GROUPS)
        return
    context = prepare({name: list(read(args.folder, name)) for name in TABLES})
    failed = 0
    for q in read(args.folder, "questions"):
        if not isinstance(q, dict) or not isinstance(q.get("id"), str):
            print("WARNING skipped a question without an id: %.100r" % (q,), file=sys.stderr)
            continue
        try:
            result = answer(q, context)
        except Exception as error:  # one malformed question must not stop the other answers
            failed += 1
            print("WARNING question %s: %s: %s (answered with nulls)" % (q.get("id"), type(error).__name__, error),
                  file=sys.stderr)
            result = dict(EMPTY)
        print(json.dumps(dict(result, q=q["id"]), allow_nan=False))
    if failed:
        print("WARNING %d question(s) could not be answered; see messages above" % failed, file=sys.stderr)


if __name__ == "__main__":
    main()
