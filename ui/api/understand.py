"""Gemini reads the person's own chat messages and says who is asking and when. Nothing else.

It sees only what the user typed (never records). Our code then validates its output and does the
matching against the data, so a wrong or invented name or time simply finds nothing.
"""
import json
import re
from typing import Dict, List, Optional

from grounding import generate

TOPIC = {
    'mira': ('shuttle riders asking which gate or bus to take on the morning of 14 Dec (questions 8:43 to 9:03 am)',
             'am'),
    'renewal': ('staff asking whether the 12 buses for the supplier renewal are booked, on the afternoon of 14 Dec '
                '(questions 3:20 to 5:25 pm)', 'pm'),
}
SYSTEM = """You are Chief, a friendly assistant in a chat that only helps %s.
To look anything up, Chief needs two things from the user: WHO they are (their own work login or email; a name alone is not enough) and the
clock TIME they are asking at. Read the whole transcript (USER and CHIEF turns) and return JSON only:
{"person": string or null, "time": string or null, "intent": "ask" or "list_people", "reply": string}

Rules:
- person: the most recent work login or email the user gave for THEMSELVES, exactly as written (latest wins).
  null if they only gave a name.
- time: the latest time they gave, as "h:mm am" or "h:mm pm". Turn words into a clock time ("quarter to nine" is
  "8:45 am"). With no am/pm, use %s. null if they gave none.
- intent: "list_people" if they ask for other people's names, a list of people, or who is in the records;
  otherwise "ask".
- reply: what Chief says next, 1 or 2 short sentences, plain text, in natural words:
  - respond to what they actually just said first (a greeting, a worry, an off-topic question);
  - if they ask for other people's details, kindly say you can't share those;
  - if they ask about something outside this chat's topic, say briefly what you can help with;
  - then ask only for what is still missing (their work login or email, the time, or both);
  - never say whether a name or person exists in the records, and never mention how many people there are;
  - greet only if CHIEF has not spoken yet; never repeat an earlier CHIEF sentence; vary your wording;
  - never invent gates, routes, prices, names or times.
"""
TIME = re.compile(r'^\d{1,2}:\d{2} (am|pm)$')
MAX_FIELD = 120
MAX_REPLY = 400


def _clean(value: object, limit: int = MAX_FIELD) -> Optional[str]:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:limit] if value and value.lower() != 'null' else None


def understand(messages: List[str], challenge: str, key: str, model: str,
               transcript: str = '') -> Dict[str, Optional[str]]:
    """{person, time, reply, query}: query is what our own matcher should search for."""
    convo = transcript or '\n'.join('USER: %s' % m for m in messages)
    raw, _ = generate(SYSTEM % TOPIC[challenge], 'TRANSCRIPT:\n' + convo, key, model, as_json=True)
    try:
        data = json.loads(raw)
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    person, time = _clean(data.get('person')), _clean(data.get('time'))
    time = time.lower() if time and TIME.match(time.lower()) else None
    query = ' '.join(x for x in (person, time) if x)
    intent = 'list_people' if data.get('intent') == 'list_people' else 'ask'
    return {'intent': intent, 'person': person, 'time': time, 'reply': _clean(data.get('reply'), MAX_REPLY), 'query': query}


PHRASE = """You are Chief, a friendly assistant in a chat that only helps %s.
Our code has decided what Chief's next message must get across; it is in NOTE. Write that message.

Rules:
- 1 to 3 short sentences, plain text, warm and natural, continuing the TRANSCRIPT.
- Respond to what the user just said first (use their name if they gave one), then get NOTE's point across
  in your own words. Do not copy NOTE's wording, and do not reuse wording from earlier CHIEF turns.
- Say nothing beyond NOTE: no names, emails, times, numbers, gates or prices that are not in NOTE or in the
  user's own words. Never share other people's details.
- Do not greet again if CHIEF has already spoken. Never repeat an earlier CHIEF sentence.
- Never say whether a name or person exists, or how many people there are.
- Do not mention NOTE, code, records lookups or JSON.
"""
NUMBER = re.compile(r'\d+')
EMAIL_TOKEN = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')


def phrase(messages: List[str], challenge: str, note: str, key: str, model: str, transcript: str = '') -> str:
    """Gemini words the next reply; code keeps it only if it adds no number or email beyond the note and chat."""
    convo = transcript or '\n'.join('USER: %s' % m for m in messages)
    reply, _ = generate(PHRASE % TOPIC[challenge][0], 'TRANSCRIPT:\n%s\n\nNOTE: %s' % (convo, note), key, model)
    allowed = note + ' ' + ' '.join(messages)
    new_numbers = set(NUMBER.findall(reply)) - set(NUMBER.findall(allowed))
    new_emails = {e.lower() for e in EMAIL_TOKEN.findall(reply)} - {e.lower() for e in EMAIL_TOKEN.findall(allowed)}
    return note if new_numbers or new_emails else reply
