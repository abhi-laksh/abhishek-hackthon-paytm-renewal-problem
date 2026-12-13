"""Messy-input tests from the jury review. Invented records only; no kit data needed."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

MIRA = Path(__file__).resolve().parents[1]
if str(MIRA) not in sys.path:
    sys.path.insert(0, str(MIRA))

import starter  # noqa: E402
from chief.store import Store  # noqa: E402

NOTE = {'id': 'n1', 'org': 'TW', 'owner': 'U1', 'start': '2026-12-14T08:41+05:30', 'text': 'private'}
FORGOTTEN = dict(NOTE, forgot='2026-12-14T08:59+05:30')
SHEET = {'id': 's1', 'org': 'TW', 'trip': 't1', 'kind': 'sheet', 'at': '2026-12-14T08:52+05:30',
         'status': 'approved', 'day': '2026-12-14', 'revision': 5, 'gate': 7}


def load(table, rows):
    with contextlib.redirect_stderr(io.StringIO()) as err:
        store = Store.from_tables({table: rows})
    return store, err.getvalue()


class StickyForgetTest(unittest.TestCase):
    def test_an_old_copy_never_brings_a_forgotten_note_back(self):
        for order in ([FORGOTTEN, NOTE], [NOTE, FORGOTTEN]):
            store, err = load('notes', order)
            notes = store.rows('notes', ('staff', 'TW', 'U1'))
            self.assertEqual(len(notes), 1)
            self.assertEqual(notes[0]['forgot'], FORGOTTEN['forgot'])
            self.assertIn('WARNING', err)
            self.assertNotIn('private', err)  # the warning never prints the note

    def test_live_old_copy_after_forget_is_ignored(self):
        store, _ = load('notes', [FORGOTTEN])
        with contextlib.redirect_stderr(io.StringIO()):
            changed = store.add('notes', NOTE)
        self.assertFalse(changed)
        self.assertEqual(store.rows('notes', ('staff', 'TW', 'U1'))[0]['forgot'], FORGOTTEN['forgot'])


class ConflictTest(unittest.TestCase):
    def test_line_order_never_decides_a_conflict(self):
        other = dict(SHEET, gate=4)
        kept = [load('dispatch', order)[0].rows('dispatch', ('trip', 'TW', 't1'))
                for order in ([SHEET, other], [other, SHEET])]
        self.assertEqual(kept[0], kept[1])
        self.assertEqual(len(kept[0]), 1)

    def test_higher_revision_wins_and_is_reported(self):
        newer = dict(SHEET, revision=6, gate=4)
        for order in ([SHEET, newer], [newer, SHEET]):
            store, err = load('dispatch', order)
            self.assertEqual(store.rows('dispatch', ('trip', 'TW', 't1'))[0]['gate'], 4)
            self.assertIn('arrived twice with different content', err)

    def test_bad_time_warning_names_the_field(self):
        _, err = load('dispatch', [dict(SHEET, at='8.52 am')])
        self.assertIn('unreadable time in at', err)


class ByteOrderMarkTest(unittest.TestCase):
    def test_first_line_survives_a_byte_order_mark(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'notes.jsonl').write_text('{"id": "a"}\n{"id": "b"}\n', encoding='utf-8-sig')
            with contextlib.redirect_stderr(io.StringIO()) as err:
                rows = list(starter.read(Path(folder), 'notes'))
        self.assertEqual([r['id'] for r in rows], ['a', 'b'])
        self.assertEqual(err.getvalue(), '')


if __name__ == '__main__':
    unittest.main()
