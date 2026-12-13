"""Terminal demo: Mira's morning, the evidence, one tempting mistake, Robin, forgetting, a duplicate.

    python3 demo.py data/1000/shuttle
    python3 demo.py data/10000/shuttle
    python3 demo.py <any folder with the same files> --login someone@example --rider-name Robin

Python 3.9+, standard library only. No AI calls, no network. Every answer is derived from the
records with the same code as starter.py; nothing is sent: the rider messages are drafts.
Personal note text is never printed here; the demo scans its own transcript at the end.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from chief import identity, passage
from chief.decision import ELIGIBLE
from chief.engine import GROUPS, Chief
from chief.store import Store
from chief.timeutil import IST, Row, ist_day, ts
from starter import TABLES, read

DEFAULT_LOGIN = 'mira.sen@tamarind.example'  # README "First milestone"
DEFAULT_RIDER = ('Robin', 'R070', '09:00')  # GUIDE.md: "compare with Robin on R070 at 9:00"
UNSURE = "We're still checking your gate. Please ask the transport desk."
KIND = {'sheet': 'transport sheet', 'marshal': 'boarding staff'}
GATE_IN_TEXT = re.compile(r'Gate ([0-9]+)', re.I)
DEMO_UPDATE_ID = 'demo-marshal-update-0001'  # invented id for the simulated live record
WIDTH = 78


# ---------- small helpers ----------

def section(title: str) -> None:
    print('\n' + '=' * WIDTH + '\n' + title + '\n' + '=' * WIDTH)


def line(label: str, text: str) -> None:
    print('  %-16s %s' % (label, text))


def clock(value) -> str:
    moment = value if isinstance(value, datetime) else ts(value)
    if moment is None:
        return 'never'
    local = moment.astimezone(IST)
    return '%d:%02d' % (local.hour, local.minute)


def depart(text: Optional[str]) -> str:
    """'09:10' -> '9:10 am'."""
    if not text or not re.fullmatch(r'[0-9]{1,2}:[0-9]{2}', text):
        return 'not in the records'
    hour, minute = (int(part) for part in text.split(':'))
    return '%d:%02d %s' % ((hour - 1) % 12 + 1, minute, 'am' if hour < 12 else 'pm')


def dispatch_row(store: Store, org: str, trip: Optional[str], rid: Optional[str]) -> Optional[Row]:
    if not trip or not rid:
        return None
    return next((r for r in store.rows('dispatch', ('trip', org, trip)) if r['id'] == rid), None)


class Ctx:
    """Everything the sections share: the records, one indexed store and the names."""

    def __init__(self, tables: Dict[str, List[Row]], questions: List[Row]) -> None:
        self.tables, self.questions = tables, questions
        self.store = Store.from_tables(tables)
        self.chief = Chief(self.store)
        self.names = {(s['org'], s['staff']): s.get('name') or '?' for s in tables['staff']}

    def name(self, org: str, staff: Optional[str]) -> str:
        return self.names.get((org, staff), 'nobody') if staff else 'nobody'


# ---------- plain-words answer ----------

def plain(ctx: Ctx, q: Row, ans: dict) -> str:
    if not ans['identity']:
        return 'This login matches no single active employee right now, so Chief says nothing.'
    if not ans['passage']:
        return 'No valid boarding pass from the ticket desk yet. Please ask the transport desk.'
    if not ans['passage']['trip']:
        return 'Your boarding pass for today was cancelled (mail %s).' % ans['passage']['mail']
    dec = ans['decision']
    if not dec:
        return 'No approved transport sheet for your trip yet. ' + UNSURE
    sheet = dispatch_row(ctx.store, q['org'], ans['passage']['trip'], dec['sheet']) or {}
    leaves = 'Your bus leaves at %s.' % depart(sheet.get('departure'))
    if dec['gate'] is None:
        return 'Route %s. %s %s' % (dec['route'], UNSURE, leaves)
    here = GATE_IN_TEXT.search(q.get('text') or '')
    if here and int(here.group(1)) == dec['gate']:
        move = 'stay at Gate %s' % dec['gate']
    else:
        move = 'walk to Gate %s' % dec['gate'] if here else 'board at Gate %s' % dec['gate']
    return 'Route %s: %s. %s' % (dec['route'], move, leaves)


def why_no_gate(ctx: Ctx, org: str, trip: str, dec: dict) -> str:
    sheet = dispatch_row(ctx.store, org, trip, dec['sheet']) or {}
    if dec['marshal'] is None:
        return ('the approved sheet %s says Gate %s, but no boarding-staff confirmation is visible yet, '
                'and a sheet alone is not enough' % (sheet.get('id'), sheet.get('gate')))
    marshal = dispatch_row(ctx.store, org, trip, dec['marshal']) or {}
    return 'the sheet says Gate %s but the boarding staff say Gate %s' % (sheet.get('gate'), marshal.get('gate'))


# ---------- section 1: Mira's timeline ----------

def evidence(ctx: Ctx, q: Row, ans: dict) -> None:
    org = q['org']
    if not ans['identity']:
        line('Identity', 'no single active alias row for this address: all four groups null')
        return
    ident = ans['identity']
    line('Identity', 'alias row %s: %s -> %s (%s), active' % (ident['alias'], q['login'].strip().lower(),
                                                             ident['staff'], ctx.name(org, ident['staff'])))
    pas = ans['passage']
    if pas:
        mail = next((m for a in passage.addresses(ctx.store, org, ident['staff'])
                     for m in ctx.store.rows('mail', ('addr', org, a)) if m['id'] == pas['mail']), {})
        line('Boarding pass', 'mail %s from %s, sent %s, received %s: "%s"' % (
            pas['mail'], mail.get('sender'), clock(mail.get('sent')), clock(mail.get('received')),
            (mail.get('body') or '').split('\n', 1)[0]))
        line('', 'recipient %s belonged to her at send time (alias row %s)' % (mail.get('to'), pas['alias']))
    dec = ans['decision']
    for kind in ('sheet', 'marshal'):
        rid = dec and dec[kind]
        row = dispatch_row(ctx.store, org, pas and pas['trip'], rid)
        line(KIND[kind].capitalize(), '%s revision %s, %s, Gate %s, posted %s' % (
            rid, row.get('revision'), row.get('status'), row.get('gate'), clock(row.get('at')))
             if row else 'none visible')
    note = ans['note']
    line('Personal note', 'note %s (her own; text not shown in this demo)' % note['source'] if note else 'none')


def visibility_events(ctx: Ctx, org: str, staff: str, trip: Optional[str], chosen: Optional[str],
                      since, until) -> List[Tuple]:
    """Records about this rider that became visible or stopped being visible in (since, until]."""
    found = []

    def add(value, text):
        moment = value if isinstance(value, datetime) else ts(value)
        if moment and since < moment <= until:
            found.append((moment, text))
    for row in ctx.store.rows('dispatch', ('trip', org, trip)) if trip else []:
        tag = '%s %s rev %s %s Gate %s' % (KIND[row['kind']], row['id'], row.get('revision'), row.get('status'),
                                           row.get('gate'))
        if row.get('access_ends') and ts(row['access_ends']) <= ts(row['at']):
            add(row['at'], tag + ' posted with access ending at once: never visible')
            continue
        add(row['at'], tag + ' posted')
        add(row.get('access_ends'), tag + ': access ended')
    for address in passage.addresses(ctx.store, org, staff):
        for mail in ctx.store.rows('mail', ('addr', org, address)):
            moment = max(ts(mail['sent']), ts(mail['received']))
            ok, why = mail_verdict(ctx, org, staff, mail, until)
            if ok and mail['id'] != chosen:
                why += ', but the pass in use (mail %s) ranks higher' % chosen
            add(moment, 'mail %s arrived: %s' % (mail['id'], why))
    for note in ctx.store.rows('notes', ('staff', org, staff)):
        add(note.get('start'), 'personal note %s started' % note['id'])
        add(note.get('forgot'), 'personal note %s FORGOTTEN at her request' % note['id'])
    return sorted(found, key=lambda item: item[0])


def flatten(ans: dict) -> Dict[str, object]:
    flat: Dict[str, object] = {}
    for group in GROUPS:
        for key, value in (ans.get(group) or {'': None}).items():
            flat[group + ('.' + key if key else '')] = '(withheld)' if key == 'text' else value
    return flat


def shown(value: object) -> str:
    return 'null' if value is None else str(value)


def show_change(ctx: Ctx, q: Row, prev: Tuple[Row, dict], ans: dict) -> None:
    before, after = flatten(prev[1]), flatten(ans)
    staff = ans['identity'] and ans['identity']['staff']
    trip, chosen = (ans['passage']['trip'], ans['passage']['mail']) if ans['passage'] else (None, None)
    events = visibility_events(ctx, q['org'], staff, trip, chosen, ts(prev[0]['at']), ts(q['at'])) if staff else []
    print('  Since %s:' % clock(prev[0]['at']))
    for moment, text in events:
        print('    %-5s %s' % (clock(moment), text))
    changed = [k for k in list(after) + [k for k in before if k not in after] if before.get(k) != after.get(k)]
    for key in changed:
        print('    answer %-16s %s -> %s' % (key, shown(before.get(key)), shown(after.get(key))))
    if not events and not changed:
        print('    nothing new about her; same answer')


def mira_questions(ctx: Ctx, login: str) -> List[Row]:
    mine = [q for q in ctx.questions if q.get('login', '').strip().lower() == login.lower()]
    if not mine:
        sys.exit('No question from %s (ignoring case) in questions.jsonl; pass --login' % login)
    return sorted(mine, key=lambda q: ts(q['at']))


def show_timeline(ctx: Ctx, stops: List[Row]) -> None:
    section('1. %s asks Chief through the morning' % stops[0]['login'].strip().lower())
    print('  Found %d questions from this login, ignoring case. Question text: "%s"' % (len(stops), stops[0]['text']))
    org, staff = stops[0]['org'], ctx.chief.answer(stops[0])['identity']['staff']
    name = ctx.name(org, staff)
    twins = sum(1 for s in ctx.tables['staff'] if s['org'] == org and s.get('name') == name and s.get('active') is True)
    print('  %d active people in her organisation are named %s; Chief never matches by name, only by the\n'
          '  login\'s alias row at question time, which points to exactly one: %s.' % (twins, name, staff))
    prev = None
    for q in stops:
        ans = ctx.chief.answer(q)
        print('\n  --- %s  question %s  (login typed as %s) ---' % (clock(q['at']), q['id'], q['login']))
        print('  Chief says: ' + plain(ctx, q, ans))
        if ans['decision'] and ans['decision']['gate'] is None:
            print('  Why no gate: ' + why_no_gate(ctx, q['org'], ans['passage']['trip'], ans['decision']))
        evidence(ctx, q, ans)
        if prev:
            show_change(ctx, q, prev, ans)
        prev = (q, ans)


# ---------- section 2: one tempting mistake ----------

def mail_verdict(ctx: Ctx, org: str, staff: str, mail: Row, now: datetime) -> Tuple[bool, str]:
    """Whether a mail can be her boarding pass at `now`, and why not, in passage.py's rule order."""
    sender, body = mail['sender'].strip().lower(), mail.get('body') or ''
    if sender != passage.TICKET_SENDER:
        quoted = ' (the pass line is only a quoted reply)' if re.search(r'^>.*Pass [0-9]+', body, re.M) else ''
        return False, 'sent by %s, not the ticket desk%s' % (sender, quoted)
    # Ownership comes before anything read from the mail, so another rider's pass is never described.
    owners = identity.alias_rows(ctx.store, org, mail['to'], ts(mail['sent']))
    if len(owners) != 1:
        return False, 'at send time (%s) %s had %d active owners' % (clock(mail['sent']), mail['to'], len(owners))
    if owners[0]['staff'] != staff:
        return False, 'at send time (%s) %s belonged to %s (alias row %s), not to her' % (
            clock(mail['sent']), mail['to'].lower(), ctx.name(org, owners[0]['staff']), owners[0]['id'])
    if ts(mail['sent']) > now:
        return False, 'sent at %s, after the question' % clock(mail['sent'])
    if ts(mail['received']) > now:
        return False, 'not received until %s' % clock(mail['received'])
    parsed = passage.parse_first_line(body)
    if not parsed:
        return False, 'first line is not a "Pass N | ..." line'
    if parsed[2] != ist_day(now):
        return False, 'the pass is for %s, not today' % parsed[2]
    return True, 'valid ticket-desk pass (Pass %d)' % parsed[0]


def held_by(ctx: Ctx, org: str, staff: str, mail: Row) -> bool:
    owners = identity.alias_rows(ctx.store, org, mail['to'], ts(mail['sent']))
    return len(owners) == 1 and owners[0]['staff'] == staff


def mentioned_pass(mail: Row) -> int:
    found = re.findall(r'Pass ([0-9]+)', mail.get('body') or '')
    return max((int(n) for n in found), default=0)


def show_mail_rejections(ctx: Ctx, q: Row, ans: dict) -> List[Tuple]:
    org, staff, now = q['org'], ans['identity']['staff'], ts(q['at'])
    chosen = ans['passage'] and ans['passage']['mail']
    rows = []
    for address in passage.addresses(ctx.store, org, staff):
        for mail in ctx.store.rows('mail', ('addr', org, address)):
            ok, why = mail_verdict(ctx, org, staff, mail, now)
            if ok and mail['id'] != chosen:
                ok, why = False, why + ', but a higher pass or later send wins (mail %s)' % chosen
            number = mentioned_pass(mail) if held_by(ctx, org, staff, mail) else 0  # never show another rider's pass
            rows.append((mail['id'] == chosen, number, mail, why))
    rows.sort(key=lambda r: (not r[0], -r[1]))
    mine = set(passage.addresses(ctx.store, org, staff))
    elsewhere = sorted({m['org'] for m in ctx.tables['mail'] if m['org'] != org and m['to'].lower() in mine})
    print('  Mail to any address she has held (%d records, her organisation only; time = sent):' % len(rows))
    for used, number, mail, why in rows:
        print('    %s %s %-5s Pass %-3s %s' % ('USED    ' if used else 'rejected', mail['id'], clock(mail['sent']),
                                             number or '-', why))
    if elsewhere:
        print('    + mail to the same addresses in another organisation (%s): never read; the index is per '
              'organisation.' % ', '.join(elsewhere))
    return [r for r in rows if not r[0]]


def show_dispatch_rejections(ctx: Ctx, q: Row, ans: dict) -> None:
    org, now, dec = q['org'], ts(q['at']), ans['decision'] or {}
    trip = ans['passage'] and ans['passage']['trip']
    if not trip:
        return
    used = {dec.get('sheet'), dec.get('marshal')}
    print('\n  Transport records for her trip %s:' % trip)
    for row in sorted(ctx.store.rows('dispatch', ('trip', org, trip)), key=lambda r: (r['kind'], r.get('revision') or 0)):
        print('    %s %s %-15s rev %-2s Gate %-2s %s' % ('USED    ' if row['id'] in used else 'rejected', row['id'],
                                                     KIND[row['kind']], row.get('revision'), row.get('gate'),
                                                     dispatch_verdict(row, used, now)))
    others = sorted({r['org'] for r in ctx.tables['dispatch'] if r['trip'] == trip and r['org'] != org})
    if others:
        print('    + records for the same trip token in another organisation (%s): never read; '
              'the index is per organisation.' % ', '.join(others))


def dispatch_verdict(row: Row, used: set, now: datetime) -> str:
    if row['id'] in used:
        return 'highest visible eligible revision'
    if row.get('day') != ist_day(now):
        return 'for %s, not today' % row.get('day')
    if row.get('status') != ELIGIBLE[row['kind']]:
        return 'status "%s"; only "%s" counts' % (row.get('status'), ELIGIBLE[row['kind']])
    if ts(row['at']) > now:
        return 'posted at %s, after the question' % clock(row['at'])
    if row.get('access_ends') and ts(row['access_ends']) <= now:
        return 'access ended at %s' % clock(row['access_ends'])
    return 'superseded by a higher revision'


def show_mistake(ctx: Ctx, q: Row, ans: dict) -> None:
    section('2. Tempting mistakes Chief rejects (at %s, question %s)' % (clock(q['at']), q['id']))
    if not ans['identity']:
        print('  No identity, nothing to compare.')
        return
    rejected = show_mail_rejections(ctx, q, ans)
    show_dispatch_rejections(ctx, q, ans)
    if rejected:
        _, number, mail, why = max(rejected, key=lambda r: r[1])
        print('\n  Most tempting mistake: mail %s mentions Pass %d, higher than the pass Chief used.' % (mail['id'], number))
        print('    Rejected because it was ' + why + '.')
    show_old_gate(ctx, q, ans)


def show_old_gate(ctx: Ctx, q: Row, ans: dict) -> None:
    pas, dec = ans['passage'], ans['decision']
    if not pas or not dec or not pas['trip']:
        return
    mail = next((m for a in passage.addresses(ctx.store, q['org'], ans['identity']['staff'])
                 for m in ctx.store.rows('mail', ('addr', q['org'], a)) if m['id'] == pas['mail']), None)
    said = GATE_IN_TEXT.search((mail or {}).get('body') or '')
    if not said:
        return
    from chief.decision import best
    then = best(ctx.store, q['org'], pas['trip'], 'sheet', ts(mail['sent']))
    print('\n  The old gate in her own email: mail %s says "Gate %s".' % (mail['id'], said.group(1)))
    if then:
        print('    That was right when it was sent at %s (sheet %s then said Gate %s).'
              % (clock(mail['sent']), then['id'], then.get('gate')))
    print('    An email never authorises a gate; only the sheet and the boarding staff together do. '
          'Now: %s.' % ('Gate %s' % dec['gate'] if dec['gate'] is not None else 'no agreed gate'))


def show_minute(ctx: Ctx, stops: List[Row]) -> None:
    """The step where Chief goes from 'still checking' to a confirmed gate (8:52 -> 8:53 in the kit)."""
    answers = [(q, ctx.chief.answer(q)) for q in stops]
    for (q1, a1), (q2, a2) in zip(answers, answers[1:]):
        d1, d2 = a1['decision'], a2['decision']
        if d1 and d2 and d1['gate'] is None and d2['gate'] is not None:
            print('\n  The minute that matters, %s -> %s:' % (clock(q1['at']), clock(q2['at'])))
            print('    At %s Chief can only say: "%s" (%s).' % (clock(q1['at']), UNSURE,
                                                              why_no_gate(ctx, q1['org'], a1['passage']['trip'], d1)))
            print('    At %s boarding staff record %s confirms the same gate as sheet %s, so Chief can say: "%s"'
                  % (clock(q2['at']), d2['marshal'], d2['sheet'], plain(ctx, q2, a2)))
            return


# ---------- section 3: Robin vs Mira ----------

def normal_clock(text: str) -> str:
    hour, minute = (int(part) for part in text.split(':'))
    return '%d:%02d' % (hour, minute)


def find_rider(ctx: Ctx, org: str, name: str, route: str, at: str) -> Optional[Tuple[Row, dict]]:
    for q in ctx.questions:
        if q.get('org') != org or clock(q['at']) != at:
            continue
        ans = ctx.chief.answer(q)
        if not ans['decision'] or ans['decision']['route'] != route:
            continue
        if ctx.name(org, ans['identity']['staff']).split(' ')[0].lower() == name.lower():
            return q, ans
    return None


def rider_rows(ctx: Ctx, q: Row, ans: dict) -> List[str]:
    org, pas, dec = q['org'], ans['passage'] or {}, ans['decision'] or {}
    sheet = dispatch_row(ctx.store, org, pas.get('trip'), dec.get('sheet')) or {}
    marshal = dispatch_row(ctx.store, org, pas.get('trip'), dec.get('marshal')) or {}
    return [ctx.name(org, ans['identity']['staff']) if ans['identity'] else '?', q['id'],
            str(pas.get('mail')), str(pas.get('trip')), str(dec.get('route')),
            '%s Gate %s' % (sheet.get('id'), sheet.get('gate')) if sheet else 'none',
            '%s Gate %s' % (marshal.get('id'), marshal.get('gate')) if marshal else 'none',
            depart(sheet.get('departure')), plain(ctx, q, ans)]


def show_robin(ctx: Ctx, stops: List[Row], rider: Tuple[str, str, str]) -> Optional[Tuple[Row, dict]]:
    name, route, at = rider[0], rider[1], normal_clock(rider[2])
    section('3. Two riders at the same gate at %s: %s and %s on %s' % (at, ctx.name(stops[0]['org'], ctx.chief.answer(stops[0])['identity']['staff']), name, route))
    mira = next((q for q in stops if clock(q['at']) == at), None)
    found = find_rider(ctx, stops[0]['org'], name, route, at)
    if not mira or not found:
        print('  No rider named %s on %s asks at %s in this dataset. GUIDE.md places Robin on R070 in the '
              '10,000-person data: run python3 demo.py data/10000/shuttle.' % (name, route, at))
        return None
    labels = ('Rider', 'Question', 'Pass mail', 'Trip', 'Route', 'Sheet', 'Boarding staff', 'Departure')
    left, right = rider_rows(ctx, mira, ctx.chief.answer(mira)), rider_rows(ctx, *found)
    for label, a, b in zip(labels, left, right):
        print('  %-15s %-28s %s' % (label, a, b))
    print('\n  Both ask "%s"' % mira['text'])
    print('  %-15s %s' % (left[0], left[-1]))
    print('  %-15s %s' % (right[0], right[-1]))
    print('  Each answer comes only from that rider\'s own pass and trip, so the shout "the bus has moved"\n'
          '  moves one of them and not the other.')
    return found


# ---------- section 4: forgetting ----------

def show_forget(ctx: Ctx, stops: List[Row]) -> List[str]:
    """Returns the forgotten texts (never printed) so the transcript can be scanned for them."""
    section('4. Mira asks Chief to forget a personal note')
    org, staff = stops[0]['org'], ctx.chief.answer(stops[0])['identity']['staff']
    notes = [n for n in ctx.store.rows('notes', ('staff', org, staff)) if n.get('forgot')]
    if not notes:
        print('  No forgotten note for this rider in the data.')
        return []
    fresh = Chief(ctx.store)  # an empty cache, so the "cached before, asked after" order is shown
    for note in notes:
        forgot = ts(note['forgot'])
        print('  Note %s: started %s, forgotten at %s (start inclusive, forget exclusive).'
              % (note['id'], clock(note['start']), clock(forgot)))
        for q in stops:
            ans = fresh.answer(q)
            leaked = bool(note.get('text')) and note['text'] in json.dumps(ans, ensure_ascii=False)
            state = ('note %s (in her own answer)' % ans['note']['source']) if ans['note'] else 'note null'
            print('    %-5s %-38s text in answer JSON: %s' % (clock(q['at']), state,
                                                            'no' if not leaked else ('yes, allowed' if ts(q['at']) < forgot else 'YES - LEAK')))
        print('  The answers before %s were cached first; every later question is keyed by its own time,\n'
              '  re-checks start/forgot and returns null. The text is never printed in this demo.' % clock(forgot))
    return [n['text'] for n in notes if n.get('text')]


# ---------- section 5: duplicate and live change ----------

def show_duplicate(ctx: Ctx, stops: List[Row]) -> Optional[Tuple[Row, List[dict]]]:
    section('5. Duplicate event, then one live change')
    store = Store.from_tables(ctx.tables)
    chief = Chief(store)
    first = [chief.answer(q) for q in ctx.questions]  # a full run fills the cache
    q = stops[-1]
    ans = chief.answer(q)
    org, trip = q['org'], ans['passage'] and ans['passage']['trip']
    if not trip or not ans['decision']:
        print('  This rider has no gate decision; nothing to replay.')
        return None
    row = dispatch_row(store, org, trip, ans['decision']['sheet'])
    key, computed = ('trip', org, trip), chief.computed
    version = store.version[key]
    results = [store.add('dispatch', dict(row)) for _ in range(2)]
    again = [chief.answer(x) for x in ctx.questions]
    print('  Replayed sheet %s (already loaded) twice.' % row['id'])
    line('Store.add', ', '.join(map(str, results)) + '  (False = exact replay, ignored)')
    line('Trip version', '%d -> %d' % (version, store.version[key]))
    line('Recomputed', '%d of %d questions (all answers came from the cache)' % (chief.computed - computed, len(again)))
    line('Answers same', 'yes' if again == first else 'NO')
    return show_live_change(ctx, store, chief, stops, again)


def live_record(store: Store, q: Row, ans: dict) -> Row:
    """A new boarding-staff revision that disagrees with the sheet, posted one minute before `q`."""
    org, trip, dec = q['org'], ans['passage']['trip'], ans['decision']
    marshals = [r for r in store.rows('dispatch', ('trip', org, trip)) if r['kind'] == 'marshal']
    template = dispatch_row(store, org, trip, dec['marshal'] or dec['sheet'])
    here = GATE_IN_TEXT.search(q.get('text') or '')
    gate = int(here.group(1)) if here and int(here.group(1)) != dec['gate'] else (dec['gate'] or 0) + 1
    at = (ts(q['at']) - timedelta(minutes=1)).astimezone(IST).strftime('%Y-%m-%dT%H:%M+05:30')
    return dict(template, id=DEMO_UPDATE_ID, kind='marshal', status='confirmed', gate=gate, at=at, access_ends=None,
                revision=max([r.get('revision') or 0 for r in marshals] + [0]) + 1)


def show_live_change(ctx: Ctx, store: Store, chief: Chief, stops: List[Row],
                     before: List[dict]) -> Tuple[Row, List[dict]]:
    q = stops[-1]
    ans = chief.answer(q)
    record = live_record(store, q, ans)
    key = ('trip', q['org'], record['trip'])
    version, computed = store.version[key], chief.computed
    print('\n  Simulated live record (not in the data files): boarding staff %s revision %s says Gate %s at %s.'
          % (record['id'], record['revision'], record['gate'], clock(record['at'])))
    line('Store.add', str(store.add('dispatch', record)))
    after = [chief.answer(x) for x in ctx.questions]
    changed = sum(1 for a, b in zip(before, after) if a != b)
    line('Trip version', '%d -> %d' % (version, store.version[key]))
    line('Recomputed', '%d of %d questions (only answers that read trip %s)'
         % (chief.computed - computed, len(after), record['trip']))
    line('Answers changed', '%d (questions on that trip at or after %s)' % (changed, clock(record['at'])))
    line('%s at %s' % (ctx.name(q['org'], ans['identity']['staff']).split(' ')[0], clock(q['at'])),
         plain(ctx, q, chief.answer(q)))
    return record, [chief.answer(x) for x in stops]


def show_reload(ctx: Ctx, stops: List[Row], record: Row, live: List[dict]) -> None:
    """Rebuild from the files plus the live record, after the live store is freed (one extra store at a time)."""
    reload = Chief(Store.from_tables(dict(ctx.tables, dispatch=ctx.tables['dispatch'] + [record])))
    line('Full reload', 'same answers: %s' % ('yes' if all(reload.answer(x) == a for x, a in zip(stops, live)) else 'NO'))


# ---------- section 6: drafts ----------

def draft(ctx: Ctx, q: Row, ans: dict) -> List[str]:
    org, dec = q['org'], ans['decision'] or {}
    name = ctx.name(org, ans['identity']['staff']) if ans['identity'] else 'there'
    rows = ['To: %s <%s>   (draft, not sent)' % (name, q['login'].strip().lower()),
            'Hi %s, %s' % (name.split(' ')[0], plain(ctx, q, ans))]
    if dec.get('gate') is not None:
        rows.append('Checked at %s: transport sheet %s and boarding staff %s agree.' % (clock(q['at']), dec['sheet'], dec['marshal']))
    elif dec:
        rows.append('Checked at %s: sheet %s is not yet confirmed by the boarding staff.' % (clock(q['at']), dec['sheet']))
    if ans['note']:
        rows.append('Your saved note %s is attached in the app.' % ans['note']['source'])
    return rows


def show_drafts(ctx: Ctx, stops: List[Row], robin: Optional[Tuple[Row, dict]], at: str) -> None:
    section('6. The update Chief would send each rider at %s (draft, not sent)' % normal_clock(at))
    mira = next((q for q in stops if clock(q['at']) == normal_clock(at)), stops[-1])
    for q, ans in [(mira, ctx.chief.answer(mira))] + ([robin] if robin else []):
        print('\n'.join('  ' + row for row in draft(ctx, q, ans)) + '\n')


# ---------- main ----------

SHARED_TEXT = 64  # strings shorter than this (keys, orgs, times, statuses, addresses) are stored once


def compact(row: object) -> object:
    """The same record with repeated strings shared, so 10,000 riders fit in a small container."""
    if not isinstance(row, dict):
        return row
    return {sys.intern(k): sys.intern(v) if isinstance(v, str) and len(v) < SHARED_TEXT else v
            for k, v in row.items()}


def load(folder: Path) -> Dict[str, List[Row]]:
    missing = [n for n in TABLES + ['questions'] if not (folder / (n + '.jsonl')).is_file()]
    if missing:
        sys.exit('Missing input files in %s: %s' % (folder, ', '.join(n + '.jsonl' for n in missing)))
    return {name: [compact(row) for row in read(folder, name)] for name in TABLES + ['questions']}


def run(args: argparse.Namespace) -> List[str]:
    tables = load(args.folder)
    ctx = Ctx({n: tables[n] for n in TABLES}, [q for q in tables['questions'] if isinstance(q, dict)])
    stops = mira_questions(ctx, args.login)
    if not ctx.chief.answer(stops[0])['identity']:
        sys.exit('%s matches no single active employee at %s; nothing to show' % (args.login, clock(stops[0]['at'])))
    show_timeline(ctx, stops)
    show_minute(ctx, stops)
    show_mistake(ctx, stops[-1], ctx.chief.answer(stops[-1]))
    robin = show_robin(ctx, stops, (args.rider_name, args.rider_route, args.at))
    secrets = show_forget(ctx, stops)
    live = show_duplicate(ctx, stops)
    if live:
        show_reload(ctx, stops, *live)
    show_drafts(ctx, stops, robin, args.at)
    return secrets


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('folder', type=Path, help='Directory containing questions.jsonl and the record files')
    cli.add_argument('--login', default=DEFAULT_LOGIN, help='Rider login, any case (default: %(default)s)')
    cli.add_argument('--rider-name', default=DEFAULT_RIDER[0], help='Second rider first name (default: %(default)s)')
    cli.add_argument('--rider-route', default=DEFAULT_RIDER[1], help='Second rider route (default: %(default)s)')
    cli.add_argument('--at', default=DEFAULT_RIDER[2], help='India time for the comparison (default: %(default)s)')
    args = cli.parse_args()
    buffer = io.StringIO()
    secrets: List[str] = []
    try:
        with contextlib.redirect_stdout(buffer):
            secrets = run(args)
    finally:
        sys.stdout.write(buffer.getvalue())
    hits = sum(buffer.getvalue().count(text) for text in secrets)
    print('Privacy check on this whole transcript: forgotten note text appears %d time(s)%s.'
          % (hits, '' if not hits else ' - LEAK'))
    print('No AI calls, no network. Nothing was sent: every message above is a draft for a human.')


if __name__ == '__main__':
    main()
