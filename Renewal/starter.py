"""Python 3.9+ entry for the renewal challenge. Same command as the kit's starter.

    python3 starter.py data/1000/renewal > pilot.jsonl
    python3 starter.py <any folder with the same files> > answers.jsonl

No model calls and no extra packages: every scored field is computed from the records.
"""
import argparse
import json
from pathlib import Path

from chief.engine import GROUPS, Chief
from chief.store import Store

TABLES = ['access', 'chat', 'documents', 'handoffs', 'mail', 'policy', 'reminders', 'signoffs', 'staff', 'tasks']


def read(folder, name):
    with (folder / (name + ".jsonl")).open(encoding="utf-8") as records:
        for line in records:
            if line.strip():
                yield json.loads(line)


def prepare(tables):
    """Index the records by room once. Each run uses one company size."""
    return Chief(Store.from_tables(tables))


def answer(question, context):
    """The five named groups from GUIDE.md, with explicit None for null."""
    return context.answer(question)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("folder", type=Path, help="Directory containing questions.jsonl")
    cli.add_argument("--inspect", action="store_true", help="List counts and exit")
    args = cli.parse_args()
    if args.inspect:
        for name in TABLES + ["questions"]:
            print(name, sum(1 for _ in read(args.folder, name)))
        print("Output fields", "q", *GROUPS)
        return
    context = prepare({name: list(read(args.folder, name)) for name in TABLES})
    for q in read(args.folder, "questions"):
        result = answer(q, context)
        print(json.dumps(dict(result, q=q["id"]), allow_nan=False))


if __name__ == "__main__":
    main()
