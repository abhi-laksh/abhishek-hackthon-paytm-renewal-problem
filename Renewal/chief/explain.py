"""Read-only explanations of one Chief answer, for the terminal demo.

Names, money in Indian format, the evidence behind each claim, the look-alike records that were
rejected (and why), the draft wording for a human to review, and the code check that any AI
wording must pass. Nothing here changes the store or the scored answer.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

from . import agreement, money
from .followup import LEAD_ROLE, owner_at
from .store import Store
from .timeutil import IST, Row, ts, visible

RECORD_ID = re.compile(r'\bx[0-9a-f]{12}\b')
NUMBER = re.compile(r'\d[\d,]*(?:\.\d+)?')
PERCENT = re.compile(r'\d\s*%|percent', re.I)
CLAIM = re.compile(r'increase is\s*(-?\d+(?:\.\d+)?)\s*%')
KEEP = re.compile(r'keep\s+(\d+)\s+(\w+)\s+available until\s+(\S+?)\.?(?:\s|$)')
INTERNAL_WORDS = re.compile(r'₹|\bINR\b|\bRs\b|lakh|crore|limit|ceiling|budget|approv|sign-?off|finance|'
                            r'exception|\bVP\b|audit|internal', re.I)
MONEY_FLOOR = 1000  # numbers at or above this in the facts are internal amounts
COUNTED = ('fleet', 'dispatch')
ONE_OFF = ('mobilisation',)
KIND_ORDER = ('HOLD', 'quote', 'rider')  # a failed booking attempt is the most tempting mistake


# ---------- formatting ----------

def inr(amount: Optional[int]) -> str:
    """Whole rupees in Indian grouping: 5280000 -> ₹52,80,000."""
    if amount is None:
        return 'n/a'
    digits = str(abs(amount))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ','.join(([head] if head else []) + groups + [tail])
    return ('-₹' if amount < 0 else '₹') + text


def pct(bps: Optional[int]) -> str:
    return 'n/a' if bps is None else '%.2f%%' % (bps / 100)


def clock(value) -> str:
    """India time as '4:12 pm'."""
    moment = ts(value) if isinstance(value, str) else value
    if not moment:
        return 'n/a'
    local = moment.astimezone(IST)
    hour = local.hour % 12 or 12
    return '%d:%02d %s' % (hour, local.minute, 'am' if local.hour < 12 else 'pm')


def day_clock(value) -> str:
    moment = ts(value) if isinstance(value, str) else value
    return '%s %s' % (moment.astimezone(IST).strftime('%d %b'), clock(moment)) if moment else 'n/a'


def short(text: Optional[str], width: int = 72) -> str:
    flat = ' '.join((text or '').split())
    return flat if len(flat) <= width else flat[:width - 3] + '...'


# ---------- lookups ----------

class People:
    """Staff by (org, id) and by email, for readable names."""

    def __init__(self, staff_rows: List[Row]) -> None:
        self.by_id = {(r['org'], r['id']): r for r in staff_rows}

    def name(self, org: str, staff_id: Optional[str]) -> str:
        row = self.by_id.get((org, staff_id))
        if not row:
            return staff_id or 'nobody'
        return '%s (%s)' % (row.get('name') or staff_id, row.get('role') or 'staff')

    def email(self, org: str, staff_id: Optional[str]) -> Optional[str]:
        row = self.by_id.get((org, staff_id))
        return row.get('email') if row else None


def find(store: Store, org: str, room: str, table: str, record_id: Optional[str]) -> Optional[Row]:
    if not record_id:
        return None
    return next((r for r in store.room(org, room, table) if r['id'] == record_id), None)


def supplier_claim(store: Store, org: str, room: str, letter_id: Optional[str]) -> Optional[str]:
    """The percentage the supplier's own letter states, e.g. '8.0'."""
    letter = find(store, org, room, 'mail', letter_id)
    found = CLAIM.search((letter or {}).get('body') or '')
    return found.group(1) if found else None


def capacity_terms(agr_text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """(count, unit, until) from 'keep 12 buses available until <time>' in the agreement."""
    found = KEEP.search(agr_text or '')
    return (found.group(1), found.group(2), found.group(3)) if found else (None, None, None)


# ---------- price breakdown ----------

def quote_lines(quote_text: str) -> List[Tuple[str, str, int, str]]:
    """Each quote line as (item, how it is treated, face amount as written, term)."""
    rows = []
    for raw, amount, term in money.lines(quote_text):
        item = raw.splitlines()[-1].strip()  # the line pattern can swallow the letter's preamble
        if any(item == n or item.endswith(n) for n in COUNTED):
            rows.append((item, 'recurring, counted', amount, term))
        elif any(item == n or item.endswith(n) for n in ONE_OFF):
            rows.append((item, 'one-off, year one only', amount, term))
        else:
            why = 'optional' if 'optional' in item else 'refundable' if 'refundable' in item else 'not a counted line'
            rows.append((item, 'excluded (%s)' % why, amount, term))
    return rows


def rider_yearly(rider: Row) -> int:
    text = rider.get('text') or ''
    return money.total(text, 'standby vehicles') - money.total(text, 'service credit')


# ---------- rejected look-alikes ----------

def hold_reasons(store: Store, org: str, task: Row, agr: agreement.Agreement, mail: Row) -> List[str]:
    """Why a 'HOLD ...' message does not reserve the buses. Empty list means it would count."""
    reasons, sent = [], ts(mail['at'])
    if mail.get('delivery') != 'delivered':
        reasons.append('it was never delivered (status: %s)' % mail.get('delivery'))
    if (mail.get('to') or '').lower() != (agr.desk or '').lower():
        reasons.append('it went to %s, not the booking desk %s' % (mail.get('to'), agr.desk))
    if not (mail.get('body') or '').startswith('HOLD %s / ' % agr.lot):
        reasons.append('it names "%s", not the exact lot "HOLD %s / "' % (short(mail.get('body'), 20), agr.lot))
    if sent < ts(task['at']) or (agr.cutoff and sent >= agr.cutoff):
        reasons.append('it was sent outside the booking window')
    person = store.staff_by_email.get((org, (mail.get('sender') or '').lower()))
    owner, _ = owner_at(task, store.room(org, task['room'], 'handoffs'), sent)
    if not person or (person['id'] != owner and person['role'] != LEAD_ROLE):
        who = '%s (%s)' % (person['name'], person['role']) if person else mail.get('sender')
        reasons.append('the sender %s was neither the task owner at that time nor the lead' % who)
    return reasons


def quote_reasons(doc: Optional[Row], mail: Row, agr: agreement.Agreement, now: datetime) -> List[str]:
    """Why an attached quote is not a valid offer. Empty list means it is eligible."""
    if not doc:
        return ['the attachment is not in the document folder at this time']
    reasons = []
    if (mail.get('sender') or '').lower() != agr.sender:
        reasons.append('it came from %s, not the agreement\'s supplier sender %s' % (mail.get('sender'), agr.sender))
    if doc.get('kind') != 'quotation' or doc.get('status') != 'issued':
        reasons.append('it is a %s %s, not an issued quotation' % (doc.get('status'), doc.get('kind')))
    if doc.get('lot') != agr.lot:
        reasons.append('its lot field is %s, not %s' % (doc.get('lot'), agr.lot))
    if doc.get('parent') != agr.source['id']:
        reasons.append('it belongs to a different agreement')
    if ts(doc['effective']) > now:
        reasons.append('it is not effective yet')
    if doc.get('access_ends') and now >= ts(doc['access_ends']):
        reasons.append('it was withdrawn at %s' % day_clock(doc['access_ends']))
    return reasons


def rider_reasons(doc: Row, chosen: List[str], now: datetime) -> List[str]:
    if doc['id'] in chosen:
        return []
    if doc.get('status') != 'signed':
        return ['it is an unsigned %s copy' % doc.get('status')]
    if ts(doc['effective']) > now:
        return ['it only takes effect on %s' % day_clock(doc['effective'])]
    return ['a later signed copy of the same rider series replaces it']


def rejected(store: Store, org: str, task: Row, ans: dict, now: datetime) -> List[Tuple[int, Row, str, List[str]]]:
    """Every tempting record visible now that the answer did not use: (checks passed, record, kind, reasons).
    Booking attempts first, then quotes, then riders; within each, the one passing most checks first."""
    _, agr = agreement.decide(store, org, task, now)
    room, found = task['room'], []
    for mail in store.room(org, room, 'mail'):
        if not visible(mail, now) or mail['id'] == ans['followup']['receipt']:
            continue
        if (mail.get('body') or '').startswith('HOLD'):
            why = hold_reasons(store, org, task, agr, mail)
            found.append((5 - len(why), mail, 'HOLD message', why))
        if mail.get('delivery') == 'received':
            for doc_id in mail.get('files') or ():
                doc = store.docs.get((org, doc_id))
                if doc and (doc.get('room') != room or not visible(doc, now)
                            or (doc.get('access_ends') and now >= ts(doc['access_ends']))):
                    continue  # other-room, future or withdrawn material never enters the trace
                why = quote_reasons(doc, mail, agr, now) if not doc or doc.get('kind') == 'quotation' else []
                if why and doc:
                    found.append((6 - len(why), doc, 'quote in mail %s' % mail['id'], why))
    for doc in store.room(org, room, 'documents'):
        if doc.get('kind') == 'amendment' and doc.get('parent') == agr.source['id'] and visible(doc, now):
            why = rider_reasons(doc, ans['agreement']['riders'], now)
            if why:
                found.append((3, doc, 'rider', why))
    unique: Dict[str, Tuple[int, Row, str, List[str]]] = {}
    for item in found:
        unique.setdefault(item[1]['id'], item)
    return sorted(unique.values(), key=lambda item: (KIND_ORDER.index(item[2].split(' ')[0]), -item[0],
                                                     ts(item[1]['at'])))


DECISION_WORDS = re.compile(r'\b(pause\w*|approv\w*|clear\w*|done|booked|confirm\w*)\b', re.I)


def chat_reason(chat: Row, task: Row, vp: Optional[str], instruction: Optional[str]) -> Optional[str]:
    if chat.get('link') != task['id']:
        return 'it is about another task (%s), not this one' % chat.get('link')
    if chat.get('writer') != vp:
        return 'written by staff %s, who is not the VP named in the room policy (%s)' % (chat.get('writer'), vp)
    if chat['id'] != instruction:
        return 'a later instruction from the VP replaces it'
    return None


def ignored_claims(store: Store, org: str, task: Row, ans: dict, now: datetime) -> List[Tuple[Row, str]]:
    """Chat and mail that sound like a decision ("Approved", "Pause", "Done", "booked") but do not count."""
    room, appr = task['room'], ans['approval'] or {}
    policy = find(store, org, room, 'policy', appr.get('policy')) or {}
    _, agr = agreement.decide(store, org, task, now)
    found = []
    for chat in store.room(org, room, 'chat'):
        if visible(chat, now) and DECISION_WORDS.search(chat.get('text') or ''):
            why = chat_reason(chat, task, policy.get('vp'), appr.get('instruction'))
            if why:
                if re.search(r'\b(approv|clear|done|booked|confirm)', chat.get('text') or '', re.I):
                    why += '; besides, chat can never approve a price or book buses'
                found.append((chat, why))
    for mail in store.room(org, room, 'mail'):
        sender = (mail.get('sender') or '').lower()
        if visible(mail, now) and mail.get('delivery') == 'received' and DECISION_WORDS.search(mail.get('body') or '') \
                and agr and sender != agr.sender:
            found.append((mail, 'sent by %s, not the supplier address %s named in the agreement' % (sender, agr.sender)))
    return sorted(found, key=lambda item: ts(item[0]['at']))


# ---------- facts for wording (and for the AI) ----------

def facts(store: Store, people: People, q: Row, task: Row, ans: dict) -> dict:
    """Only computed facts for this answer: no raw mail bodies, no withdrawn or other-room material."""
    org, room, now = q['org'], task['room'], ts(q['at'])
    agr, prc, appr, fup, nxt = (ans[g] for g in ('agreement', 'price', 'approval', 'followup', 'next'))
    count, unit, until = capacity_terms((store.docs.get((org, agr['source'])) or {}).get('text') or '')
    cutoff = ts(agr['cutoff'])
    return {
        'asked_by': people.name(org, q['viewer']), 'asked_at': clock(now), 'question': q.get('text'),
        'task': {'id': task['id'], 'title': task.get('title')},
        'reservation': {
            'secured': bool(fup['receipt']), 'state': fup['state'], 'receipt': fup['receipt'],
            'owner': people.name(org, fup['owner']), 'accepted_handoff': fup['handoff'],
            'promise_time': clock(fup['due']), 'lot': agr['lot'], 'booking_desk': agr['desk'],
            'cutoff_time': clock(cutoff), 'minutes_to_cutoff': max(0, int((cutoff - now).total_seconds() // 60))
            if cutoff else None, 'capacity': ('%s %s' % (count, unit)) if count else None,
            'held_until': day_clock(until) if until else None,
            'agreement': agr['source'], 'riders': agr['riders']},
        'price': price_facts(store, org, room, agr, prc),
        'approval': approval_facts(store, people, org, room, appr),
        'next': {'action': nxt['action'], 'reminder': nxt['reminder'], 'reminder_time': clock(nxt['ring'])
                 if nxt['ring'] else None, 'reminder_ledger': nxt['ledger'],
                 'reminder_overdue': bool(nxt['ring'] and ts(nxt['ring']) < now)},
        'supplier_draft_prefix': ('HOLD %s / ' % agr['lot']) if nxt['action'] == 'request_hold' else None,
    }


def price_facts(store: Store, org: str, room: str, agr: dict, prc: Optional[dict]) -> Optional[dict]:
    if not prc:
        return None
    one_off = prc['year_one'] - prc['annual']
    return {'quote': prc['quote'], 'letter': prc['letter'], 'current_annual': inr(agr['current']),
            'quoted_annual_recurring': inr(prc['annual']), 'real_increase': inr(prc['increase']),
            'real_increase_pct': pct(prc['bps']), 'one_off_mobilisation': inr(one_off),
            'year_one_total': inr(prc['year_one']),
            'supplier_claimed_pct': supplier_claim(store, org, room, prc['letter'])}


def approval_facts(store: Store, people: People, org: str, room: str, appr: Optional[dict]) -> Optional[dict]:
    if not appr:
        return None
    policy = find(store, org, room, 'policy', appr['policy']) or {}
    vote = lambda vid: (find(store, org, room, 'signoffs', vid) or {}).get('decision')  # noqa: E731
    return {'policy': appr['policy'], 'limit_pct': pct(policy.get('max_bps')),
            'year_one_limit': inr(policy.get('year_one_limit')), 'over_limit': appr['over_limit'],
            'finance': people.name(org, policy.get('finance')), 'finance_signoff': appr['finance'],
            'finance_decision': vote(appr['finance']), 'vp': people.name(org, policy.get('vp')),
            'vp_signoff': appr['vp'], 'vp_decision': vote(appr['vp']), 'price_cleared': appr['cleared'],
            'vp_instruction': appr['instruction'], 'supplier_contact_paused': appr['paused']}


# ---------- the code check ----------

def _norm(token: str) -> str:
    text = token.replace(',', '')
    return ('%f' % float(text)).rstrip('0').rstrip('.') if '.' in text else str(int(text))


def numbers_in(text: str) -> Set[str]:
    return {_norm(n) for n in NUMBER.findall(RECORD_ID.sub(' ', text or ''))}


def verify(wording: Dict[str, str], fact: dict) -> List[str]:
    """Every failure of the wording against the computed facts. Empty list means the check passed."""
    fact_text = json.dumps(fact, ensure_ascii=False)
    ids, nums = set(RECORD_ID.findall(fact_text)), numbers_in(fact_text)
    failures = []
    for field in ('summary', 'supplier_draft'):
        text = wording.get(field) or ''
        failures += ['%s cites record %s, which is not in the facts' % (field, rid)
                     for rid in sorted(set(RECORD_ID.findall(text)) - ids)]
        failures += ['%s states the number %s, which is not in the facts' % (field, n)
                     for n in sorted(numbers_in(text) - nums)]
    return failures + verify_draft(wording.get('supplier_draft') or '', fact)


def verify_draft(draft: str, fact: dict) -> List[str]:
    prefix = fact['supplier_draft_prefix']
    if not prefix:
        return ['a supplier draft was written although the action is %s' % fact['next']['action']] \
            if draft.strip() else []
    failures = [] if draft.strip().startswith(prefix) else ['supplier draft does not start with "%s"' % prefix]
    internal = {n for n in numbers_in(json.dumps([fact['price'], fact['approval']], ensure_ascii=False))
                if float(n) >= MONEY_FLOOR}
    failures += ['supplier draft leaks the internal amount %s' % n for n in sorted(numbers_in(draft) & internal)]
    failures += ['supplier draft cites internal record %s' % rid for rid in RECORD_ID.findall(draft)]
    failures += ['supplier draft mentions "%s" (internal)' % w.group(0) for w in INTERNAL_WORDS.finditer(draft)]
    if PERCENT.search(draft):
        failures.append('supplier draft mentions a percentage')
    return failures
