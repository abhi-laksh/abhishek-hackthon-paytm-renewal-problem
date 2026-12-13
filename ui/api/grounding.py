"""Ask Gemini about one answer, using only our facts, then check its reply in code.

The model sees the question, our summary, the answer groups and the evidence records, plus the
user's message. After the reply, every record-ID-like token and every number in it must appear in
those facts; otherwise the check fails and lists what it could not find.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Dict, Set, Tuple

GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'
DEFAULT_MODEL = 'gemini-flash-lite-latest'
HTTP_TIMEOUT_S = 20
MAX_OUTPUT_TOKENS = 400
IST = timezone(timedelta(hours=5, minutes=30))
SYSTEM_INSTRUCTION = """You are Chief, chatting with the person who asked QUESTION. Our code has already decided the
answer: our_summary, with its parts in answer_groups and the records it used in evidence_records. They have already
seen our_summary. Now reply to USER MESSAGE.

Rules:
- Answer USER MESSAGE directly in the first sentence. Do not repeat our_summary unless they ask for it.
- Then give the reason in plain words, using the matching rule. 1 to 3 short sentences, plain text, warm.
- Copy every number and amount exactly as written in the facts; never compute, round or convert.
- Say times the way people do, using times_in_india (for example "5:00 pm, 14 Dec"), never ISO timestamps.
- Do not write record IDs, rule names, field names or action codes (like request_hold); describe them in words
  ("the supplier's letter", "the booking desk receipt").
- Never contradict our_summary and never add facts that are not in the facts.
- If they ask who to write or reply to (for example "which Kavya?"): the request to keep the buses must go to
  the supplier's booking desk address in the facts. Replying to a person, even the supplier's own contact, does
  not secure the buses. A Kavya on our side (internal analyst) is not the supplier. Nothing is sent without a
  person reviewing it.
- If the facts do not cover the question at all, say you can't tell from the records.
"""

# The decision rules each entry's code applies, in our own words, so the model can explain "why".
RULES = {
    'mira': [
        'Identity: the login must match exactly one active alias row at the question time; names are never used.',
        'Boarding pass: only mail from the ticket desk, sent and received by the question time, to an address '
        'that belonged to this rider when it was sent; the highest pass number wins.',
        'Gate: the newest approved transport sheet and the newest confirmed boarding-staff check for the trip must '
        'both be visible and agree. If either is missing or they disagree, the gate is null and the rider is told '
        'to ask the transport desk. A rider\'s own email never decides the gate.',
        'Personal note: shown only from its start until the moment the rider asked to forget it; never after.',
    ],
    'renewal': [
        'Only records the asker could see at the question time count; without access to the task nothing is shown.',
        'Price: the highest issued quote revision for this agreement and lot, attached to a received mail from '
        'the supplier named in the agreement. The real increase is computed from the price lines, not the '
        'percentage the supplier claims.',
        'Approval: the latest room policy sets the limits; Finance and the named VP must sign off on that exact '
        'quote, and a VP pause instruction stops the action.',
        'Follow-up: the buses count as held only when a HOLD for the exact lot was delivered to the booking desk '
        'before the cut-off. Chat or email claims such as "done" or "booked" do not count.',
    ],
}

# Record IDs in both datasets: x + 12 hex, trip/room/file/lot + hex, staff codes U + digits, thread ids.
ID_TOKEN = re.compile(r'\b(?:x[0-9a-f]{12}|(?:trip|room|file|lot)[0-9a-f]{8,}|U\d{3,}|[mt][0-9a-f]{12})\b')
NUMBER = re.compile(r'\d[\d,]*(?:\.\d+)?')
ISO_TIME = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})')


class GeminiError(RuntimeError):
    """A failed call; the message is safe to show (never contains the key)."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def local_times(facts_text: str) -> Dict[str, str]:
    """Each ISO time in the facts, in India time as people say it ('3:30 pm, 14 Dec')."""
    found = {}
    for raw in set(ISO_TIME.findall(facts_text)):
        try:
            moment = datetime.fromisoformat(raw.replace('Z', '+00:00')).astimezone(IST)
        except ValueError:
            continue
        hour = moment.hour % 12 or 12
        found[raw] = '%d:%02d %s, %d %s' % (hour, moment.minute, 'am' if moment.hour < 12 else 'pm',
                                             moment.day, moment.strftime('%b'))
    return dict(sorted(found.items()))


def build_facts(answer: dict) -> dict:
    """The only material the model sees: question, summary, groups, evidence, plus India-time renderings."""
    facts = {'question': answer['question'], 'our_summary': answer['summary'], 'answer_groups': answer['groups'],
             'evidence_records': answer['evidence'], 'rules': RULES.get(answer.get('challenge'), [])}
    facts['times_in_india'] = local_times(json.dumps(facts, ensure_ascii=False))
    return facts


def _norm(token: str) -> str:
    text = token.replace(',', '')
    if '.' in text:
        return ('%f' % float(text)).rstrip('0').rstrip('.')
    return str(int(text))


def numbers_in(text: str) -> Set[str]:
    cleaned = ID_TOKEN.sub(' ', (text or '').replace('₹', ' '))
    return {_norm(n) for n in NUMBER.findall(cleaned) if n.strip(',')}


def check_reply(reply: str, facts: dict) -> dict:
    facts_text = json.dumps(facts, ensure_ascii=False)
    # A reply may cite only records: IDs from the answer groups and the evidence, never the question's own ID.
    cited = json.dumps([facts['answer_groups'], facts['evidence_records']], ensure_ascii=False)
    known_ids = set(ID_TOKEN.findall(cited)) - {facts['question'].get('id')}
    known_numbers = numbers_in(facts_text)
    reply_ids, reply_numbers = set(ID_TOKEN.findall(reply)), numbers_in(reply)
    unknown_ids = sorted(reply_ids - known_ids)
    unknown_numbers = sorted(reply_numbers - known_numbers, key=lambda n: float(n))
    return {'passed': not unknown_ids and not unknown_numbers, 'unknown_ids': unknown_ids,
            'unknown_numbers': unknown_numbers, 'checked_ids': len(reply_ids), 'checked_numbers': len(reply_numbers)}


def _error_message(error: urllib.error.HTTPError) -> str:
    detail = error.read().decode('utf-8', 'replace')
    try:
        detail = json.loads(detail)['error']['message']
    except (ValueError, KeyError, TypeError):
        pass
    return ' '.join(str(detail).split())[:200]


def generate(system: str, prompt: str, key: str, model: str, as_json: bool = False) -> Tuple[str, dict]:
    """One generateContent call. Returns (reply text, usage). Raises GeminiError on any failure."""
    config = {'temperature': 0.2, 'maxOutputTokens': MAX_OUTPUT_TOKENS}
    if as_json:
        config['responseMimeType'] = 'application/json'
    body = {'systemInstruction': {'parts': [{'text': system}]},
            'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
            'generationConfig': config}
    request = urllib.request.Request(GEMINI_URL % model, data=json.dumps(body).encode('utf-8'), method='POST',
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        raise GeminiError(502, 'Gemini HTTP %s: %s' % (error.code, _error_message(error).replace(key, '***')))
    except (urllib.error.URLError, OSError) as error:
        raise GeminiError(502, 'Gemini network error: %s' % getattr(error, 'reason', error))
    except ValueError:
        raise GeminiError(502, 'Gemini returned a response that is not JSON')
    try:
        parts = payload['candidates'][0]['content']['parts']
        reply = ''.join(part.get('text', '') for part in parts).strip()
    except (KeyError, IndexError, TypeError):
        reason = (payload.get('promptFeedback') or {}).get('blockReason') or 'no candidates'
        raise GeminiError(502, 'Gemini returned no answer (%s)' % reason)
    if not reply:
        raise GeminiError(502, 'Gemini returned an empty answer')
    return reply, payload.get('usageMetadata') or {}


def call_gemini(facts: dict, message: str, key: str, model: str) -> Tuple[str, dict]:
    prompt = 'FACTS:\n%s\n\nUSER MESSAGE:\n%s' % (json.dumps(facts, ensure_ascii=False, indent=1), message)
    return generate(SYSTEM_INSTRUCTION, prompt, key, model)


def ask(answer: dict, message: str, key: str, model: str) -> dict:
    facts = build_facts(answer)
    reply, usage = call_gemini(facts, message, key, model)
    out_tokens = int(usage.get('candidatesTokenCount', 0)) + int(usage.get('thoughtsTokenCount', 0))
    return {'reply': reply, 'check': check_reply(reply, facts), 'fallback': answer['summary'], 'model': model,
            'tokens': {'in': int(usage.get('promptTokenCount', 0)), 'out': out_tokens}}

