"""Terminal demo: Leena's question, the evidence, a live clock, a duplicate replay, drafts, and checked AI wording.

    python3 demo.py data/1000/renewal                  # opening question x29e267e6f08b (4:12 pm)
    python3 demo.py data/1000/renewal --question <id>  # any other question
    python3 demo.py data/10000/renewal --no-ai         # template wording only, no network

Python 3.9+, standard library only. Nothing is ever sent: every draft is for a human to review.
With GEMINI_API_KEY set (and no --no-ai) it makes ONE call to Gemini for the wording, then checks
that wording in code against the computed facts before showing it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from chief import explain as ex
from chief.engine import GROUPS, Chief
from chief.store import Store
from chief.timeutil import Row, ts
from starter import TABLES, read

OPENING_QUESTIONS = ('x29e267e6f08b', 'x3f117b2f2c07')  # named in GUIDE.md for the two sizes
GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'
DEFAULT_MODEL = 'gemini-flash-lite-latest'
USD_TO_INR = 95
# Published list price for Gemini 2.5 Flash-Lite (USD per million tokens). Used only when the
# response says that model answered; otherwise the cost is reported as not measured.
KNOWN_PRICES = {'gemini-2.5-flash-lite': (0.10, 0.40)}
HTTP_TIMEOUT_S = 30
WIDTH = 78
ACTION_HELP = {
    'closed': 'No action on the reservation: a valid HOLD reached the desk. Price is a separate decision.',
    'escalate': 'Flag the missed booking window internally. Do not claim the buses are secured.',
    'pause_contact': 'Ask the owner to resolve the VP pause internally before anyone contacts the supplier.',
    'review_price': 'Review the approved price figures. The reservation itself is still open.',
    'request_hold': 'Get a capacity-only HOLD to the booking desk before the cut-off. Price stays separate.',
}


# ---------- output helpers ----------

def section(title: str) -> None:
    print('\n' + '=' * WIDTH + '\n' + title + '\n' + '=' * WIDTH)


def line(label: str, text: str) -> None:
    print('  %-22s %s' % (label, text))


# ---------- loading ----------

def load(folder: Path) -> Dict[str, List[Row]]:
    missing = [n for n in TABLES + ['questions'] if not (folder / (n + '.jsonl')).is_file()]
    if missing:
        sys.exit('Missing input files in %s: %s' % (folder, ', '.join(n + '.jsonl' for n in missing)))
    return {name: list(read(folder, name)) for name in TABLES + ['questions']}


def pick_question(questions: List[Row], wanted: Optional[str], tables: Dict[str, List[Row]]) -> Row:
    by_id = {q['id']: q for q in questions}
    if wanted:
        if wanted not in by_id:
            sys.exit('Question %s is not in questions.jsonl' % wanted)
        return by_id[wanted]
    opening = next((by_id[q] for q in OPENING_QUESTIONS if q in by_id), None)
    if opening:
        return opening
    full = Chief(Store.from_tables(tables))  # new data: open on the first question someone may answer
    return next((q for q in questions if full.answer(q).get('next')), questions[0])


def split_events(tables: Dict[str, List[Row]], start) -> Tuple[Dict[str, List[Row]], List[Tuple]]:
    """Records known at the opening question, and later records as a time-ordered event stream."""
    before: Dict[str, List[Row]] = {name: [] for name in TABLES}
    later = []
    for name in TABLES:
        for row in tables[name]:
            when = ts(row.get('at'))
            if when and when > start:
                later.append((when, name, row))
            else:
                before[name].append(row)
    later.sort(key=lambda item: item[0])
    return before, later


# ---------- section 1: the answer ----------

def show_answer(f: dict, task: Row) -> None:
    res, prc, appr, nxt = f['reservation'], f['price'], f['approval'], f['next']
    section('1. %s asks at %s' % (f['asked_by'], f['asked_at']))
    print('  "%s"' % f['question'])
    print('  Task %s: %s\n' % (task['id'], task.get('title')))
    booked = 'YES - HOLD receipt %s' % res['receipt'] if res['secured'] else \
        'NO - no valid "HOLD %s / " has reached %s' % (res['lot'], res['booking_desk'])
    line('Buses reserved?', booked)
    line('Follow-up state', '%s (promised by %s; supplier cut-off %s, %s min left)'
         % (res['state'], res['promise_time'], res['cutoff_time'], res['minutes_to_cutoff']))
    line('Who owns it', res['owner'] + (' via accepted handoff %s' % res['accepted_handoff']
                                        if res['accepted_handoff'] else ' (no accepted handoff)'))
    if prc:
        line('Real yearly increase', '%s = %s on current %s (supplier letter claims %s)'
             % (prc['real_increase'], prc['real_increase_pct'], prc['current_annual'],
                (prc['supplier_claimed_pct'] + '%') if prc['supplier_claimed_pct'] else 'no figure'))
        line('Recurring vs one-off', 'recurring %s per year; one-off mobilisation %s; year one %s'
             % (prc['quoted_annual_recurring'], prc['one_off_mobilisation'], prc['year_one_total']))
    else:
        line('Price', 'no valid supplier quote yet')
    if appr:
        line('Policy', 'limit %s, year-one ceiling %s -> %s' % (appr['limit_pct'], appr['year_one_limit'],
             'OVER limit' if appr['over_limit'] else 'within limit'))
        line('Finance', '%s: %s' % (appr['finance'], appr['finance_decision'] or 'no sign-off'))
        line('VP', '%s: %s' % (appr['vp'], appr['vp_decision'] or 'no sign-off'))
        line('Price cleared?', 'yes' if appr['price_cleared'] else 'no (chat cannot approve a price)')
        line('Supplier contact', 'PAUSED by the VP' if appr['supplier_contact_paused'] else 'not paused')
    line('Next action', '%s - %s' % (nxt['action'], ACTION_HELP[nxt['action']]))
    line('Reminder', '%s (ledger %s, rings %s)' % (nxt['reminder'], nxt['reminder_ledger'], nxt['reminder_time']))


def show_price_lines(store: Store, org: str, ans: dict) -> None:
    agr, prc = ans['agreement'], ans['price']
    print('\n  How the increase is worked out:')
    print('    Signed fleet (agreement %s)              %s / year' % (agr['source'], ex.inr(agr['original'])))
    for rid in agr['riders']:
        rider = store.docs.get((org, rid)) or {}
        print('    + rider %s standby, net of credits     %s / year' % (rid, ex.inr(ex.rider_yearly(rider))))
    print('    = current annual charge                         %s' % ex.inr(agr['current']))
    if not prc:
        return
    quote = store.docs.get((org, prc['quote'])) or {}
    print('    Quote %s (r%s) lines:' % (prc['quote'], quote.get('revision')))
    for item, how, amount, term in ex.quote_lines(quote.get('text') or ''):
        per_year = ' = %s / year' % ex.inr(ex.money.yearly(amount, term)) if how.startswith('recurring') else ''
        print('      %-20s %-28s %s / %s%s' % (item, how, ex.inr(amount), term, per_year))


# ---------- section 2: evidence ----------

def show_evidence(store: Store, people: ex.People, q: Row, task: Row, ans: dict) -> None:
    org, room, now = q['org'], task['room'], ts(q['at'])
    agr, prc, appr, fup, nxt = (ans[g] for g in GROUPS)
    section('2. Evidence behind each claim (record IDs)')
    src = store.docs.get((org, agr['source'])) or {}
    line('Agreement', '%s %s, lot %s, desk %s, cut-off %s' % (agr['source'], src.get('status'), agr['lot'],
         agr['desk'], ex.clock(agr['cutoff'])))
    for rid in agr['riders']:
        rider = store.docs.get((org, rid)) or {}
        line('Rider in effect', '%s signed, effective %s' % (rid, ex.day_clock(rider.get('effective'))))
    if prc:
        letter = ex.find(store, org, room, 'mail', prc['letter']) or {}
        line('Quote', '%s issued, lot %s' % (prc['quote'], (store.docs.get((org, prc['quote'])) or {}).get('lot')))
        line('Letter', '%s received %s from %s' % (prc['letter'], ex.clock(letter.get('at')), letter.get('sender')))
    if appr:
        line('Policy', appr['policy'])
        for role in ('finance', 'vp'):
            vote = ex.find(store, org, room, 'signoffs', appr[role]) or {}
            line(role.upper() + ' sign-off', '%s %s at %s' % (appr[role], vote.get('decision'), ex.clock(vote.get('at')))
                 if appr[role] else 'none on this quote')
        chat = ex.find(store, org, room, 'chat', appr['instruction']) or {}
        line('VP instruction', '%s at %s: "%s"' % (appr['instruction'], ex.clock(chat.get('at')),
             ex.short(chat.get('text'), 44)) if chat else 'none')
    proposals = [h['id'] for h in store.room(org, room, 'handoffs') if h['task'] == task['id']
                 and h['status'] != 'accepted' and ts(h['at']) <= now]
    line('Handoff', (fup['handoff'] or 'none accepted') + ('; ignored proposals: %s' % ', '.join(proposals)
                                                         if proposals else ''))
    line('HOLD receipt', fup['receipt'] or 'none')
    line('Reminder ledger', nxt['ledger'] or 'none')
    show_rejected(store, org, task, ans, now)


def show_rejected(store: Store, org: str, task: Row, ans: dict, now) -> None:
    found = ex.rejected(store, org, task, ans, now)
    if not found:
        print('\n  No tempting look-alike records at this time.')
        return
    _, record, kind, why = found[0]
    print('\n  Most tempting record REJECTED: %s (%s, %s)' % (record['id'], kind, ex.clock(record['at'])))
    print('    Why: ' + '; '.join(why) + '.')
    if len(found) > 1:
        print('  Also rejected:')
        for _, record, kind, why in found[1:7]:
            print('    %s %-28s %s' % (record['id'], kind[:28], ex.short(why[0], 60)))
    show_claims(store, org, task, ans, now)


def show_claims(store: Store, org: str, task: Row, ans: dict, now) -> None:
    claims = ex.ignored_claims(store, org, task, ans, now)
    if not claims:
        return
    print('\n  Words that sound like a decision but do not count:')
    for record, why in claims[:6]:
        said = record.get('text') or (record.get('body') or '').splitlines()[0]
        print('    %s %s "%s"' % (record['id'], ex.clock(record['at']), ex.short(said, 44)))
        print('      -> ' + why)


# ---------- section 3: live test ----------

def flatten(ans: dict) -> Dict[str, object]:
    flat: Dict[str, object] = {}
    for group in GROUPS:
        if not ans.get(group):
            flat[group] = None
            continue
        for key, value in ans[group].items():
            flat['%s.%s' % (group, key)] = value
    return flat


def describe(store: Store, people: ex.People, org: str, room: str, key: str, value) -> str:
    if value is None:
        return 'none'
    field = key.split('.')[-1]
    if field in ('owner',):
        return people.name(org, value)
    if field in ('original', 'current', 'annual', 'increase', 'year_one'):
        return ex.inr(value)
    if field == 'bps':
        return ex.pct(value)
    if field in ('ring', 'due', 'cutoff'):
        return ex.clock(value)
    if field in ('vp', 'finance'):
        return '%s (%s)' % (value, (ex.find(store, org, room, 'signoffs', value) or {}).get('decision'))
    if field == 'quote':
        return '%s (r%s)' % (value, (store.docs.get((org, value)) or {}).get('revision'))
    return ', '.join(value) if isinstance(value, list) else str(value)


def apply_events(store: Store, later: List[Tuple], start: int, moment, org: str, room: str) -> Tuple[int, List]:
    """Feed every event up to `moment` through Store.add; return the next index and this room's new records."""
    mine = []
    index = start
    while index < len(later) and later[index][0] <= moment:
        _, name, row = later[index]
        if store.add(name, row) and row.get('org') == org and row.get('room') == room:
            mine.append((name, row))
        index += 1
    return index, mine


def needs_action(ans: dict) -> str:
    action = ans['next']['action']
    if action == 'closed':
        return 'NO for the reservation (receipt %s, %s). %s' % (
            ans['followup']['receipt'], ans['followup']['state'],
            'Price is cleared for human review.' if ans['approval'] and ans['approval']['cleared']
            else 'Price is still a separate open decision.')
    return 'YES - %s: %s' % (action, ACTION_HELP[action])


def show_live(ctx: dict, stops: List[Row]) -> None:
    store, chief, people, q, task = ctx['store'], ctx['chief'], ctx['people'], ctx['q'], ctx['task']
    org, room = q['org'], task['room']
    section('3. Live test: the clock moves, records arrive, the same question is asked again')
    if not stops:
        print('  No later questions for this task and viewer in questions.jsonl.')
        return
    previous, prev_q, index = ctx['answer'], q, 0
    for stop in stops:
        version = store.version[(org, room)]
        index, mine = apply_events(store, ctx['later'], index, ts(stop['at']), org, room)
        before, started = chief.computed, time.perf_counter()
        current = chief.answer(stop)
        took = (time.perf_counter() - started) * 1000
        print('\n  --- %s (question %s) ---' % (ex.clock(stop['at']), stop['id']))
        new = ', '.join('%s %s' % (name, row['id']) for name, row in mine[:5]) + (' ...' if len(mine) > 5 else '')
        print('  %d new record(s) in this room since %s%s' % (len(mine), ex.clock(prev_q['at']),
                                                            (': ' + new) if mine else ''))
        print('  Room version %d -> %d; recomputed %d answer(s) in %.1f ms; same as a full reload: %s'
              % (version, store.version[(org, room)], chief.computed - before, took,
                 'yes' if current == ctx['full'].answer(stop) else 'NO'))
        show_diff(store, people, org, room, previous, current)
        print('  Does Leena still need to act? ' + needs_action(current) if current['next'] else
              '  Viewer has no current access: nothing is shown.')
        previous, prev_q = current, stop


def show_diff(store: Store, people: ex.People, org: str, room: str, old: dict, new: dict) -> None:
    a, b = flatten(old), flatten(new)
    changed = [k for k in list(b) + [k for k in a if k not in b] if a.get(k) != b.get(k)]
    if not changed:
        print('  What changed: nothing in the answer.')
        return
    print('  What changed:')
    for key in changed:
        print('    %-22s %s -> %s' % (key, describe(store, people, org, room, key, a.get(key)),
                                     describe(store, people, org, room, key, b.get(key))))


# ---------- section 4: duplicate replay ----------

def show_duplicate(ctx: dict) -> None:
    store, chief, q, task = ctx['store'], ctx['chief'], ctx['q'], ctx['task']
    org, room = q['org'], task['room']
    section('4. Duplicate event: replay an already-loaded record twice')
    ledger = ctx['answer']['next']['ledger']
    name, record = ('reminders', ex.find(store, org, room, 'reminders', ledger)) if ledger else ('tasks', task)
    first = chief.answer(q)
    version, computed = store.version[(org, room)], chief.computed
    results = [store.add(name, dict(record)) for _ in range(2)]
    again = chief.answer(q)
    rows = [r for r in store.room(org, room, 'reminders') if r['task'] == task['id']]
    print('  Replayed %s record %s twice at %s.' % (name, record['id'], ex.clock(q['at'])))
    line('Store.add returned', ', '.join(map(str, results)) + '  (False = duplicate ignored)')
    line('Room version', '%d -> %d' % (version, store.version[(org, room)]))
    line('Chief.computed', '%d -> %d  (answer served from cache, no rework)' % (computed, chief.computed))
    line('Answer identical', 'yes' if again == first else 'NO')
    line('Reminder rows on task', '%d stored; decision "%s" on %s -> still one reminder, no second one'
         % (len(rows), again['next']['reminder'], again['next']['ledger'] or 'a new single reminder'))


# ---------- section 5: drafts ----------

def show_privacy(ctx: dict, questions: List[Row]) -> None:
    """Other people asking about the same task: without a current grant they get nothing."""
    q, people = ctx['q'], ctx['people']
    section('5. Privacy: the same task asked by someone without access')
    others = [o for o in questions if o['task'] == q['task'] and o['org'] == q['org'] and o['viewer'] != q['viewer']]
    blocked = [o for o in others if not any(ctx['full'].answer(o).get(g) for g in GROUPS)]
    if not blocked:
        print('  No one without access asked about this task in this data.')
        return
    for o in sorted(blocked, key=lambda o: ts(o['at']))[:3]:
        print('  %s asked at %s (question %s): no current grant -> all five groups null, nothing revealed.'
              % (people.name(o['org'], o['viewer']), ex.clock(o['at']), o['id']))


def reminder_text(f: dict) -> str:
    res, nxt, appr = f['reservation'], f['next'], f['approval'] or {}
    plan = {
        'keep': 'Keep the existing reminder %s for %s; do not create a second one.' % (nxt['reminder_ledger'], nxt['reminder_time']),
        'create': 'Create one reminder for %s.' % nxt['reminder_time'],
        'replace': 'Replace reminder %s with one for %s at %s.' % (nxt['reminder_ledger'], res['owner'], nxt['reminder_time']),
        'cancel': 'Cancel the live reminder %s.' % nxt['reminder_ledger'],
        'none': 'No reminder needed.',
    }[nxt['reminder']]
    lines = ['To: %s, task owner' % res['owner'],
             'Task %s "%s" - follow-up is %s (promised by %s).' % (f['task']['id'], f['task']['title'],
                                                                   res['state'], res['promise_time']),
             ACTION_HELP[nxt['action']]]
    if nxt['action'] == 'request_hold':
        lines.append('Send the HOLD below from your own mailbox (owner or lead) to %s before %s (%s min left).'
                     % (res['booking_desk'], res['cutoff_time'], res['minutes_to_cutoff']))
    if nxt['action'] == 'pause_contact':
        lines.append('VP instruction %s paused supplier contact.' % appr.get('vp_instruction'))
    if appr and not appr.get('price_cleared'):
        lines.append('Price not cleared: Finance %s, VP %s.' % (appr.get('finance_decision') or 'no sign-off',
                                                                 appr.get('vp_decision') or 'no sign-off'))
    if nxt.get('reminder_overdue'):
        lines.append('That reminder time (%s) has already passed: surface it to %s now.' % (nxt['reminder_time'], res['owner']))
    return '\n'.join(lines + [plan])


def supplier_draft(f: dict) -> str:
    """Capacity-only request to the booking desk. No prices, limits, approvals, notes or record IDs."""
    if not f['supplier_draft_prefix']:
        return ''
    res = f['reservation']
    what = res['capacity'] or 'the vehicles'
    until = (' until %s' % res['held_until']) if res['held_until'] else ''
    sender = res['owner'].split(' (')[0]
    return ('%sPlease keep the %s for this schedule available%s, as our signed agreement provides.\n'
            'This message reserves capacity only and does not accept any change to terms.\n\nRegards,\n%s'
            % (f['supplier_draft_prefix'], what, until, sender))


def template_summary(f: dict) -> str:
    res, prc, appr, nxt = f['reservation'], f['price'], f['approval'], f['next']
    parts = ['Buses reserved: %s.' % ('yes, receipt %s' % res['receipt'] if res['secured']
                                      else 'no, follow-up is %s' % res['state'])]
    if prc:
        claim = ('; the supplier letter %s claims %s%%' % (prc['letter'], prc['supplier_claimed_pct'])
                 if prc['supplier_claimed_pct'] else '')
        parts.append('Real increase %s (%s) on %s%s. One-off mobilisation %s.'
                     % (prc['real_increase'], prc['real_increase_pct'], prc['current_annual'], claim,
                        prc['one_off_mobilisation']))
    if appr:
        parts.append('Finance %s, VP %s: price %s.' % (appr['finance_decision'] or 'no sign-off',
                     appr['vp_decision'] or 'no sign-off', 'cleared' if appr['price_cleared'] else 'not cleared'))
    parts.append('Owner %s. Next: %s.' % (res['owner'], nxt['action']))
    return ' '.join(parts)


def show_drafts(f: dict) -> Dict[str, str]:
    section('6. Next step for a human to review (draft, not sent)')
    print('  Internal reminder (draft, not sent):')
    print('\n'.join('    ' + row for row in reminder_text(f).splitlines()))
    draft = supplier_draft(f)
    if draft:
        print('\n  Supplier draft to %s (draft, not sent):' % f['reservation']['booking_desk'])
        print('\n'.join('    ' + row for row in draft.splitlines()))
    else:
        print('\n  No supplier draft: the action is %s, so nobody writes to the supplier now.' % f['next']['action'])
    return {'summary': template_summary(f), 'supplier_draft': draft}


# ---------- section 6: AI wording with a code check ----------

def prompt_for(f: dict) -> str:
    draft_rule = ('a capacity-only email body for the booking desk that starts exactly with "%s", asks them to keep '
                  'the vehicles available until the time in the facts, and mentions no prices, amounts, percentages, '
                  'limits, approvals, internal people, notes or record IDs.' % f['supplier_draft_prefix']
                  if f['supplier_draft_prefix'] else 'an empty string (no supplier contact for this action).')
    return ('You write short wording for a procurement lead. Use ONLY the facts in the JSON below. Do not compute, '
            'round or convert any number; copy amounts, percentages, times and record IDs exactly as written.\n'
            'summary: at most 110 words, plain text, for %s: are the buses reserved, the real increase versus the '
            'supplier\'s claim (recurring versus one-off), who approved what, who owns the follow-up, and the next '
            'action. Cite record IDs in brackets.\nsupplier_draft: %s\nFACTS:\n%s'
            % (f['asked_by'], draft_rule, json.dumps(f, ensure_ascii=False, indent=1)))


def call_gemini(f: dict, key: str, model: str) -> Tuple[Dict[str, str], dict, str]:
    """One generateContent call. Returns (wording, usage, model version). Raises RuntimeError on any failure."""
    body = {'contents': [{'role': 'user', 'parts': [{'text': prompt_for(f)}]}],
            'generationConfig': {'temperature': 0.2, 'maxOutputTokens': 800, 'responseMimeType': 'application/json',
                                 'responseSchema': {'type': 'OBJECT', 'required': ['summary', 'supplier_draft'],
                                                    'properties': {'summary': {'type': 'STRING'},
                                                                   'supplier_draft': {'type': 'STRING'}}}}}
    request = urllib.request.Request(GEMINI_URL % model, data=json.dumps(body).encode('utf-8'), method='POST',
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        detail = error.read().decode('utf-8', 'replace')
        try:
            detail = json.loads(detail)['error']['message']
        except (ValueError, KeyError, TypeError):
            pass
        raise RuntimeError('Gemini HTTP %s: %s' % (error.code, ex.short(detail, 160)))
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeError('Gemini network error: %s' % getattr(error, 'reason', error))
    try:
        text = payload['candidates'][0]['content']['parts'][0]['text']
        wording = json.loads(text)
        wording = {k: str(wording.get(k) or '') for k in ('summary', 'supplier_draft')}
    except (KeyError, IndexError, ValueError, TypeError) as error:
        raise RuntimeError('Gemini returned an unreadable answer (%s)' % type(error).__name__)
    return wording, payload.get('usageMetadata') or {}, payload.get('modelVersion') or model


def report_usage(usage: dict, version: str) -> None:
    prompt, output = usage.get('promptTokenCount', 0), usage.get('candidatesTokenCount', 0)
    thoughts = usage.get('thoughtsTokenCount', 0)
    line('Model', version)
    line('Tokens', 'input %d, output %d%s, total %d' % (prompt, output, ', thinking %d' % thoughts if thoughts else '',
                                                       usage.get('totalTokenCount', prompt + output + thoughts)))
    price = next((p for name, p in KNOWN_PRICES.items() if version.startswith(name)), None)
    if not price:
        line('Cost', 'price not measured for %s (tokens shown above)' % version)
        return
    usd = (prompt * price[0] + (output + thoughts) * price[1]) / 1e6
    line('Estimated cost', '₹%.4f  (= $%.6f at list price; $1 = ₹%d)' % (usd * USD_TO_INR, usd, USD_TO_INR))


def show_ai(f: dict, template: Dict[str, str], use_ai: bool, model: str) -> None:
    section('7. AI wording (Gemini), verified in code against the computed facts')
    wording, source = template, 'template'
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not use_ai:
        print('  AI wording skipped (--no-ai) - showing template wording.')
    elif not key:
        print('  ERROR: GEMINI_API_KEY is not set - showing template wording.')
    else:
        print('  Sending only the computed facts for this answer (no mail bodies, no withdrawn or other-room records).')
        try:
            candidate, usage, version = call_gemini(f, key, model)
            report_usage(usage, version)
            failures = ex.verify(candidate, f)
            if failures:
                print('  CHECK FAILED - falling back to template wording:')
                print('\n'.join('    - ' + item for item in failures))
            else:
                print('  CHECK PASSED: every number and record ID is in the facts; supplier draft is capacity-only.')
                wording, source = candidate, 'Gemini'
        except RuntimeError as error:
            print('  ERROR: %s - showing template wording.' % error)
    show_wording(f, wording, source)


def show_wording(f: dict, wording: Dict[str, str], source: str) -> None:
    failures = ex.verify(wording, f)
    print('\n  Wording shown (%s), code check: %s' % (source, 'PASSED' if not failures else 'FAILED'))
    print('\n'.join('    - ' + item for item in failures))
    print('  Summary for %s:' % f['asked_by'])
    print('\n'.join('    ' + row for row in wrap(wording['summary'])))
    if wording['supplier_draft']:
        print('  Supplier draft (draft, not sent):')
        print('\n'.join('    ' + row for row in wording['supplier_draft'].splitlines()))


def wrap(text: str, width: int = WIDTH - 6) -> List[str]:
    rows, current = [], ''
    for word in text.split():
        if current and len(current) + 1 + len(word) > width:
            rows.append(current)
            current = word
        else:
            current = (current + ' ' + word).strip()
    return rows + ([current] if current else [])


# ---------- main ----------

def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('folder', type=Path, help='Directory containing questions.jsonl and the record files')
    cli.add_argument('--question', help='Question id (default: the opening question named in GUIDE.md)')
    cli.add_argument('--no-ai', action='store_true', help='Skip the Gemini call; show template wording')
    cli.add_argument('--model', default=DEFAULT_MODEL, help='Gemini model (default: %(default)s)')
    args = cli.parse_args()
    tables = load(args.folder)
    q = pick_question(tables['questions'], args.question, tables)
    before, later = split_events(tables, ts(q['at']))
    store = Store.from_tables(before)
    chief, people = Chief(store), ex.People(tables['staff'])
    task = store.task(q['org'], q['task'])
    answer = chief.answer(q)
    if not task or not answer['next']:
        print('Question %s: this viewer has no current access to the task, so Chief reveals nothing.' % q['id'])
        return
    facts = ex.facts(store, people, q, task, answer)
    show_answer(facts, task)
    show_price_lines(store, q['org'], answer)
    show_evidence(store, people, q, task, answer)
    stops = sorted((s for s in tables['questions'] if s['task'] == q['task'] and s['viewer'] == q['viewer']
                    and s['org'] == q['org'] and ts(s['at']) > ts(q['at'])), key=lambda s: ts(s['at']))
    ctx = {'store': store, 'chief': chief, 'people': people, 'q': q, 'task': task, 'answer': answer,
           'later': later, 'full': Chief(Store.from_tables(tables))}
    show_live(ctx, stops)
    show_duplicate(ctx)
    show_privacy(ctx, tables['questions'])
    template = show_drafts(facts)
    show_ai(facts, template, not args.no_ai, args.model)
    print('\nNothing was sent, signed, booked or paid. All drafts await a human.')


if __name__ == '__main__':
    main()
