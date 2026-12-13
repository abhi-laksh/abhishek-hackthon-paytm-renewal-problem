"""Turn a free-text chat message into one question from the data. Plain code, no AI.

A message such as "I'm mira.sen@tamarind.example, it's 8:52, where do I go?" gives a login and a time. We match those against the askers and times of the loaded questions. If the message is
not specific enough we say what is missing instead of guessing.
"""
import re
from typing import Dict, List, Optional, Tuple

EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
CLOCK = re.compile(r'\b(\d{1,2})[:.](\d{2})\s*(a\.?m\.?|p\.?m\.?)?', re.I)
HOUR = re.compile(r'\b(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)', re.I)
MAX_LISTED = 6
ASK_WHO = ("To keep everyone's records private I can only look you up by your own work login or email. "
           "What is it, and what time is it for you?")

Question = Dict[str, str]  # {challenge, id, time, who, text}


def parse_time(text: str) -> Optional[Tuple[str, Optional[str]]]:
    """('8:52', 'am') / ('4:12', None) / ('9:00', 'am'), or None."""
    m = CLOCK.search(text)
    if m:
        return '%d:%s' % (int(m.group(1)), m.group(2)), _meridian(m.group(3))
    m = HOUR.search(text)
    if m:
        return '%d:00' % int(m.group(1)), _meridian(m.group(2))
    return None


def _meridian(raw: Optional[str]) -> Optional[str]:
    return None if not raw else ('am' if raw.lower().startswith('a') else 'pm')


def time_matches(q: Question, wanted: Tuple[str, Optional[str]]) -> bool:
    clock, meridian = wanted
    q_clock, q_meridian = q['time'].split(' ')
    return q_clock == clock and (meridian is None or meridian == q_meridian)


def minutes(clock: str) -> int:
    """'8:43 am' -> 523."""
    hm, meridian = clock.split(' ')
    hour, minute = (int(x) for x in hm.split(':'))
    return (hour % 12 + (12 if meridian == 'pm' else 0)) * 60 + minute


def minutes_of(wanted: Tuple[str, Optional[str]], like: str) -> int:
    """The stated time in minutes; with no am/pm, assume the same half of the day as `like`."""
    return minutes('%s %s' % (wanted[0], wanted[1] or like.split(' ')[1]))


def people_in(message: str, questions: List[Question]) -> List[Question]:
    """Questions asked by the exact login or email in the message. Names alone never identify anyone:
    anyone can type a name, and matching on names would reveal who is in the records."""
    emails = {e.lower() for e in EMAIL.findall(message)}
    return [q for q in questions if emails & set(e.lower() for e in EMAIL.findall(q['who']) or [q['who']])]


def _time_text(text: str) -> Optional[str]:
    m = CLOCK.search(text) or HOUR.search(text)
    return m.group(0) if m else None


def combine(message: str, history: List[str], questions: List[Question]) -> str:
    """The latest message, plus the most recent earlier time and login it leaves out. Latest always wins."""
    extra = []
    if not _time_text(message):
        extra += [t for t in (_time_text(m) for m in reversed(history)) if t][:1]
    if not EMAIL.search(message):
        extra += [m for m in reversed(history) if EMAIL.search(m)][:1]
    return ' '.join([message] + extra)


def names_someone(message: str, questions: List[Question]) -> bool:
    """True when the message gives a login or a time, i.e. it starts a new question, not a follow-up."""
    return bool(EMAIL.search(message) or parse_time(message))


def resolve(message: str, questions: List[Question]) -> Tuple[Optional[Question], str]:
    """(question, '') when the message pins one down, else (None, what to ask). The reply is the same whether
    or not a login exists, so nobody can use the chat to find out who is in the records."""
    people = people_in(message, questions)
    if not people:
        return None, ASK_WHO
    who = people[0]['who'].strip().lower()
    theirs = [q for q in questions if q['who'].strip().lower() == who]
    wanted = parse_time(message)
    at_time = [q for q in theirs if wanted and time_matches(q, wanted)]
    if at_time:
        return at_time[0], ''
    if len(theirs) == 1 and not wanted:
        return theirs[0], ''
    earlier = [q for q in theirs if wanted and minutes(q['time']) <= minutes_of(wanted, q['time'])]
    if earlier:  # no question at that exact minute: use their latest one before it, and say so
        return dict(earlier[-1], nearest='%s %s' % (wanted[0], wanted[1] or earlier[-1]['time'].split(' ')[1])), ''
    times = list(dict.fromkeys(q['time'] for q in theirs))  # their own times only, after they gave their login
    lead = "There's nothing for you before %s." % ' '.join(x for x in wanted if x) if wanted else ''
    return None, ('%s What time is it for you? You asked at %s.' % (lead, ', '.join(times[:MAX_LISTED]))).strip()
