"""The two challenges behind the API: questions, our scored answer, a plain summary, and evidence.

Every answer comes from the entry's own Chief (the same code as starter.py). The summary reuses the
entry's demo wording. Evidence is only the records whose IDs the answer cites, looked up in the
asker's own organisation.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from loader import load_entry

ROOT = Path(__file__).resolve().parents[2]
Row = Dict[str, Any]

MIRA_LABELS = {
    'identity.staff': 'Staff record', 'identity.alias': 'Login alias', 'passage.mail': 'Ticket mail',
    'passage.alias': 'Address at send time', 'decision.sheet': 'Transport sheet rev {revision}',
    'decision.marshal': 'Boarding staff check rev {revision}', 'note.source': 'Personal note',
}
RENEWAL_LABELS = {
    'agreement.source': 'Signed agreement', 'agreement.riders': 'Rider {series}',
    'price.quote': 'Supplier quote r{revision}', 'price.letter': 'Supplier letter',
    'approval.instruction': 'VP chat instruction', 'approval.policy': 'Approval policy',
    'approval.vp': 'VP sign-off ({decision})', 'approval.finance': 'Finance sign-off ({decision})',
    'followup.owner': 'Follow-up owner: {name}', 'followup.handoff': 'Accepted handoff',
    'followup.receipt': 'HOLD receipt mail', 'next.ledger': 'Reminder ledger',
}


class _Blank(dict):
    def __missing__(self, key: str) -> str:
        return '?'


def cited_values(groups: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Every (path, string value) inside the answer groups, in order, e.g. ('price.quote', 'x...')."""
    found: List[Tuple[str, str]] = []

    def walk(path: str, value: Any) -> None:
        if isinstance(value, str):
            found.append((path, value))
        elif isinstance(value, dict):
            for key, inner in value.items():
                walk('%s.%s' % (path, key) if path else key, inner)
        elif isinstance(value, list):
            for inner in value:
                walk(path, inner)
    walk('', groups)
    return found


def field_value(value: Any) -> Any:
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, (int, float, str)):
        return value
    if isinstance(value, list):
        return ', '.join(str(v) for v in value)
    return json.dumps(value, ensure_ascii=False)


def plain_fields(row: Row, drop: Tuple[str, ...] = ()) -> Dict[str, Any]:
    return {k: field_value(v) for k, v in row.items() if v is not None and k not in drop}


class Challenge:
    """Shared behaviour; subclasses fill in loading, summary and evidence rules."""

    name = ''
    title = ''
    groups: Tuple[str, ...] = ()
    labels: Dict[str, str] = {}

    def __init__(self, size: int) -> None:
        self.size = size
        self._lock = threading.Lock()
        self.questions: Dict[str, Row] = {}
        self.answers: Dict[str, dict] = {}
        self.by_id: Dict[Tuple[str, str], Tuple[str, Row]] = {}
        self.ts: Callable[[str], Any] = lambda value: None
        self.ist = None

    # ----- loading -----

    def load(self) -> str:
        started = time.time()
        self._load()
        ordered = sorted(self.questions.values(), key=lambda q: (self.ts(q['at']), q['id']))
        self.questions = {q['id']: q for q in ordered}
        with self._lock:
            for q in ordered:
                self.answers[q['id']] = json.loads(json.dumps(self._answer(q)))
        same, total = self._compare_with_committed()
        return '%s: %d questions loaded, %d/%d match the committed %s, %.2fs' % (
            self.name, len(self.questions), same, total, self.committed_file().name, time.time() - started)

    def committed_file(self) -> Path:
        return ROOT / self.folder_name / ('pilot.jsonl' if self.size == 1000 else 'rollout.jsonl')

    def _compare_with_committed(self) -> Tuple[int, int]:
        path = self.committed_file()
        if not path.is_file():
            return 0, 0
        same = total = 0
        with path.open(encoding='utf-8') as rows:
            for line in rows:
                row = json.loads(line)
                qid = row.pop('q')
                total += 1
                same += int(self.answers.get(qid) == row)
        return same, total

    # ----- public -----

    def question_view(self, q: Row) -> dict:
        local = self.ts(q['at']).astimezone(self.ist)
        hour = local.hour % 12 or 12
        return {'id': q['id'], 'at': q['at'], 'time': '%d:%02d %s' % (hour, local.minute, 'am' if local.hour < 12 else 'pm'),
                'who': q.get('login') or q.get('viewer') or '', 'text': q.get('text') or '', 'org': q.get('org')}

    def question_list(self) -> List[dict]:
        return [self.question_view(q) for q in self.questions.values()]

    def answer_view(self, qid: str) -> dict:
        q = self.questions[qid]
        groups = self.answers[qid]
        with self._lock:
            summary = self._summary(q, groups)
        return {'id': qid, 'challenge': self.name, 'question': self.question_view(q), 'summary': summary,
                'groups': groups, 'evidence': self._evidence(q, groups)}

    def _evidence(self, q: Row, groups: dict) -> List[dict]:
        found, seen = [], set()
        for path, value in cited_values(groups):
            hit = self._lookup(q, path, value)
            if not hit or (hit[0], value) in seen:
                continue
            table, row = hit
            item = self._evidence_item(q, groups, path, table, row)
            if item:
                seen.add((table, value))
                found.append(item)
        return found

    def _lookup(self, q: Row, path: str, value: str) -> Optional[Tuple[str, Row]]:
        return self.by_id.get((q['org'], value))

    def _evidence_item(self, q: Row, groups: dict, path: str, table: str, row: Row) -> Optional[dict]:
        label = self.labels.get(path, table.capitalize()).format_map(_Blank(self._label_values(q, row)))
        return {'id': row.get('id'), 'table': table, 'label': label, 'fields': plain_fields(row)}

    def _label_values(self, q: Row, row: Row) -> dict:
        return row

    def _index(self, seen: Dict[Tuple[str, str, str], Row]) -> None:
        """(org, id) -> (table, row) from the store's winning copy of each record."""
        self.by_id = {(org, rid): (table, row) for (table, org, rid), row in seen.items()}

    # ----- per entry -----

    folder_name = ''

    def _load(self) -> None:
        raise NotImplementedError

    def _answer(self, q: Row) -> dict:
        raise NotImplementedError

    def _summary(self, q: Row, groups: dict) -> str:
        raise NotImplementedError


class Mira(Challenge):
    name, folder_name, title = 'mira', 'Mira', 'Will Mira catch her bus?'
    groups = ('identity', 'passage', 'decision', 'note')
    labels = MIRA_LABELS

    def _load(self) -> None:
        mods = load_entry(ROOT / 'Mira', ['starter', 'demo', 'chief.timeutil'])
        starter, self.demo, timeutil = mods['starter'], mods['demo'], mods['chief.timeutil']
        self.ts, self.ist = timeutil.ts, timeutil.IST
        folder = ROOT / 'Mira' / 'data' / str(self.size) / 'shuttle'
        tables = {name: list(starter.read(folder, name)) for name in starter.TABLES}
        questions = list(starter.read(folder, 'questions'))
        self.ctx = self.demo.Ctx(tables, questions)
        self.questions = {q['id']: q for q in questions}
        self._index(self.ctx.store._seen)

    def _answer(self, q: Row) -> dict:
        return self.ctx.chief.answer(q)

    def _summary(self, q: Row, groups: dict) -> str:
        return self.demo.plain(self.ctx, q, groups)

    def _lookup(self, q: Row, path: str, value: str) -> Optional[Tuple[str, Row]]:
        if path == 'identity.staff':  # a staff code, not a record id
            row = self.ctx.store.staff(q['org'], value)
            return ('staff', row) if row else None
        return super()._lookup(q, path, value)

    def _evidence_item(self, q: Row, groups: dict, path: str, table: str, row: Row) -> Optional[dict]:
        if table != 'notes':
            return super()._evidence_item(q, groups, path, table, row)
        # A note is shown only as the asker's own visible note, never once forgotten.
        forgot = self.ts(row.get('forgot')) if row.get('forgot') else None
        if path != 'note.source' or not groups.get('note') or (forgot and forgot <= self.ts(q['at'])):
            return None
        return {'id': row['id'], 'table': table, 'label': 'Personal note',
                'fields': plain_fields(row, drop=('forgot',))}


class Renewal(Challenge):
    name, folder_name, title = 'renewal', 'Renewal', 'Are the 12 buses booked?'
    groups = ('agreement', 'price', 'approval', 'followup', 'next')
    labels = RENEWAL_LABELS

    def _load(self) -> None:
        mods = load_entry(ROOT / 'Renewal', ['starter', 'demo', 'chief.explain', 'chief.timeutil'])
        starter, self.demo, self.ex = mods['starter'], mods['demo'], mods['chief.explain']
        self.ts, self.ist = mods['chief.timeutil'].ts, mods['chief.timeutil'].IST
        folder = ROOT / 'Renewal' / 'data' / str(self.size) / 'renewal'
        tables = {name: list(starter.read(folder, name)) for name in starter.TABLES}
        self.chief = starter.prepare(tables)
        self.store = self.chief.store
        self.people = self.ex.People(tables['staff'])
        self.staff_rows = {(r.get('org'), r.get('id')): r for r in tables['staff'] if isinstance(r, dict)}
        self.questions = {q['id']: q for q in starter.read(folder, 'questions')}
        self._index(self.store._seen)

    def question_view(self, q: Row) -> dict:
        """Show who is asking by name and email instead of an opaque viewer id."""
        view = super().question_view(q)
        person = self.staff_rows.get((q.get('org'), q.get('viewer')))
        if person:
            view['who'] = '%s <%s>' % (person.get('name'), person.get('email'))
        return view

    def _answer(self, q: Row) -> dict:
        return self.chief.answer(q)

    def _summary(self, q: Row, groups: dict) -> str:
        task = self.store.task(q['org'], q['task'])
        if not task or not groups.get('next'):
            return 'This person has no current access to the task, so Chief reveals nothing.'
        facts = self.ex.facts(self.store, self.people, q, task, groups)
        action = self.demo.ACTION_HELP.get(groups['next']['action'], '')
        return (self.demo.template_summary(facts) + ' ' + action).strip()

    def _label_values(self, q: Row, row: Row) -> dict:
        if 'name' in row:
            return dict(row, name='%s (%s)' % (row.get('name'), row.get('role') or 'staff'))
        return row


def load_all(size: int) -> Dict[str, Challenge]:
    """Mira first, then Renewal (each import clears the other's shared module names)."""
    return {c.name: c for c in (Mira(size), Renewal(size))}
