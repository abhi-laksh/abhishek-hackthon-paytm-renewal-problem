"""JSON API over the two scored entries (Mira and Renewal), for the React UI.

    python3 ui/api/server.py [--size 1000|10000] [--port 8765]

Python 3.9+, standard library only. Everything is loaded once at startup. The scored answers come
from each entry's own code; Gemini is used only by POST /api/ask and follow-ups in POST /api/chat, and its reply is checked in code.
GEMINI_API_KEY is read from the environment, else from the repo's .env file. It is never logged or returned.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

from challenges import ROOT, Challenge, load_all  # noqa: E402
from grounding import DEFAULT_MODEL, GeminiError, ask  # noqa: E402
from resolve import ASK_WHO, EMAIL, combine, names_someone, people_in, resolve  # noqa: E402
from understand import phrase, understand  # noqa: E402

ENV_FILE = ROOT / '.env'
MAX_MESSAGE = 500
MAX_TRANSCRIPT = 10  # recent turns (both sides) shown to Gemini for natural wording
MAX_HISTORY = 6  # earlier user messages considered when working out who and when
MAX_BODY_BYTES = 16 * 1024
NO_KEY = ('GEMINI_API_KEY is not set: start the API with the key in the environment or in %s' % ENV_FILE)


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def read_env_key(path: Path, name: str) -> str:
    """The environment wins; otherwise a plain KEY=VALUE line in the .env file. Empty string if absent."""
    value = os.environ.get(name, '').strip()
    if value or not path.is_file():
        return value
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        key, sep, raw = line.strip().partition('=')
        key = key.strip()
        if key.startswith('export '):
            key = key[len('export '):].strip()
        if sep and key == name:
            return raw.strip().strip('"').strip("'")
    return ''


class Api:
    def __init__(self, challenges: Dict[str, Challenge], size: int, key: str, model: str) -> None:
        self.challenges, self.size, self.key, self.model = challenges, size, key, model
        self._all: Optional[List[dict]] = None

    def challenge(self, name: Optional[str]) -> Challenge:
        if name not in self.challenges:
            raise ApiError(400, 'challenge must be one of: %s' % ', '.join(self.challenges))
        return self.challenges[name]

    def question_id(self, challenge: Challenge, qid: Optional[str]) -> str:
        if not qid:
            raise ApiError(400, 'q (question id) is required')
        if qid not in challenge.questions:
            raise ApiError(404, 'No question %s in %s (size %d)' % (qid, challenge.name, self.size))
        return qid

    def health(self, _: dict) -> dict:
        return {'ok': True, 'gemini': bool(self.key), 'model': self.model, 'size': self.size,
                'challenges': list(self.challenges)}

    def questions(self, params: dict) -> dict:
        c = self.challenge(params.get('challenge'))
        return {'challenge': c.name, 'title': c.title, 'questions': c.question_list()}

    def answer(self, params: dict) -> dict:
        c = self.challenge(params.get('challenge'))
        return c.answer_view(self.question_id(c, params.get('q')))

    def all_questions(self) -> List[dict]:
        if self._all is None:
            self._all = [dict(v, challenge=c.name) for c in self.challenges.values() for v in c.question_list()]
        return self._all

    def chat(self, body: dict) -> dict:
        """Free-text chat. Code (and, if needed, Gemini reading only the user's own words) works out who is
        asking and when; code then picks that question and returns Chief's computed answer. A message that
        names nobody and no time, once a question is open, is a follow-up for Gemini, checked by code."""
        message = self.message(body)
        c = self.challenge(body.get('challenge'))
        questions = [q for q in self.all_questions() if q['challenge'] == c.name]
        context = body.get('context') if isinstance(body.get('context'), dict) else None
        if context and context.get('challenge') != c.name:
            context = None
        if context and not names_someone(message, questions):
            reply = self.ask({'challenge': context.get('challenge'), 'q': context.get('q'), 'message': message})
            return dict(reply, kind='reply', challenge=context.get('challenge'), q=context.get('q'))
        history = self.history(body)
        convo = history + [message]
        query = combine(message, history, questions)
        if context and not (EMAIL.search(message) or people_in(message, questions)):
            current = c.questions.get(context.get('q') or '')
            if current:  # "and at 8:53?" keeps the person already being answered
                query = '%s %s' % (message, c.question_view(current)['who'])
        picked, clarify = resolve(query, questions)
        understood = None
        if not picked and self.key:
            try:
                transcript = self.transcript(body, message)
                understood = understand(convo, c.name, self.key, self.model, transcript)
                specific = ''
                if understood['query'] and understood['intent'] != 'list_people':
                    picked, specific = resolve(understood['query'] + ' ' + query, questions)
                if not picked:
                    note = self.next_note(understood, specific)
                    return {'kind': 'clarify', 'text': phrase(convo, c.name, note, self.key, self.model, transcript)}
            except GeminiError as error:
                return {'kind': 'clarify', 'text': '%s (Gemini could not read the message: %s)' % (clarify, error)}
        if not picked:
            return {'kind': 'clarify', 'text': clarify}
        heard = {'person': understood['person'], 'time': understood['time']} if understood else None
        return {'kind': 'answer', 'challenge': c.name, 'q': picked['id'], 'answer': c.answer_view(picked['id']),
                'understood': heard, 'asker': picked['who'], 'time': picked['time'], 'nearest': picked.get('nearest')}

    @staticmethod
    def next_note(understood: dict, specific: str) -> str:
        """What the next reply must get across, decided by code (Gemini words it). Never confirms or denies
        that anyone exists, and never gives a count."""
        need = 'their work login or email' if not understood.get('time') else 'their work login or email (keep the time they gave)'
        if understood['intent'] == 'list_people':
            return ("Decline kindly: you can't share other people's names or details. Then ask for %s and the "
                    "time, explaining you look people up only by their own login, for privacy." % need)
        if specific and specific != ASK_WHO:
            return 'They gave their own login. ' + specific  # their own times only
        if EMAIL.search(understood.get('person') or ''):
            return ("Nothing can be shown for the login and time they gave. Ask them to check the login is typed "
                    "exactly as their work login, and to confirm the time.")
        if understood.get('time'):
            return ("Ask for %s, explaining briefly that for privacy you can only look someone up by their own "
                    "work login, not by name." % need)
        return ("Ask for their work login or email and the time, explaining briefly that for privacy you can "
                "only look someone up by their own login, not by name.")

    @staticmethod
    def transcript(body: dict, message: str) -> str:
        """Both sides of the recent chat, used only for Gemini's wording (never for matching)."""
        raw = body.get('transcript')
        turns = []
        for turn in raw[-MAX_TRANSCRIPT:] if isinstance(raw, list) else []:
            if isinstance(turn, dict) and turn.get('role') in ('user', 'chief') and isinstance(turn.get('text'), str):
                turns.append('%s: %s' % (turn['role'].upper(), turn['text'].strip()[:MAX_MESSAGE]))
        return '\n'.join(turns + ['USER: %s' % message])

    def history(self, body: dict) -> List[str]:
        """The user's earlier messages since the last answer, so 'I'm Mira' then 'it's 8:53' combine."""
        raw = body.get('history')
        if not isinstance(raw, list):
            return []
        return [m.strip()[:MAX_MESSAGE] for m in raw[-MAX_HISTORY:] if isinstance(m, str) and m.strip()]

    def message(self, body: dict) -> str:
        message = body.get('message')
        if not isinstance(message, str) or not message.strip():
            raise ApiError(400, 'message must be a non-empty string')
        if len(message.strip()) > MAX_MESSAGE:
            raise ApiError(400, 'message is longer than %d characters' % MAX_MESSAGE)
        return message.strip()

    def ask(self, body: dict) -> dict:
        c = self.challenge(body.get('challenge'))
        qid = self.question_id(c, body.get('q'))
        message = self.message(body)
        if not self.key:
            raise ApiError(503, NO_KEY)
        try:
            return ask(c.answer_view(qid), message, self.key, self.model)
        except GeminiError as error:
            raise ApiError(error.status, str(error))


def make_handler(api: Api):
    routes_get = {'/api/health': api.health, '/api/questions': api.questions, '/api/answer': api.answer}

    class Handler(BaseHTTPRequestHandler):
        server_version = 'ChiefAPI/1'

        def _send(self, status: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self._cors()
            self.end_headers()
            self.wfile.write(data)

        def _cors(self) -> None:
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')

        def _run(self, work) -> None:
            try:
                self._send(200, work())
            except ApiError as error:
                self._send(error.status, {'error': str(error)})
            except Exception as error:  # report, never crash the server
                sys.stderr.write('ERROR %s %s: %s: %s\n' % (self.command, self.path, type(error).__name__, error))
                self._send(500, {'error': 'Internal error: %s' % type(error).__name__})

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors()
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            url = urlparse(self.path)
            route = routes_get.get(url.path)
            params = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not route:
                self._send(404, {'error': 'No such endpoint: GET %s' % url.path})
                return
            self._run(lambda: route(params))

        def do_POST(self) -> None:  # noqa: N802
            route = {'/api/ask': api.ask, '/api/chat': api.chat}.get(urlparse(self.path).path)
            if not route:
                self._send(404, {'error': 'No such endpoint: POST %s' % urlparse(self.path).path})
                return
            self._run(lambda: route(self._json_body()))

        def _json_body(self) -> dict:
            try:
                length = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                raise ApiError(400, 'Content-Length is not a number')
            if length <= 0:
                raise ApiError(400, 'Request body is empty: send JSON {"challenge", "q", "message"}')
            if length > MAX_BODY_BYTES:
                raise ApiError(413, 'Request body is larger than %d bytes' % MAX_BODY_BYTES)
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, 'Request body is not valid JSON')
            if not isinstance(body, dict):
                raise ApiError(400, 'Request body must be a JSON object')
            return body

        def log_message(self, fmt: str, *args) -> None:
            sys.stderr.write('%s %s\n' % (self.address_string(), fmt % args))

    return Handler


def parse_args() -> Tuple[int, int]:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--size', type=int, choices=(1000, 10000), default=1000, help='Company size (default 1000)')
    cli.add_argument('--port', type=int, default=8765, help='Port (default 8765)')
    args = cli.parse_args()
    return args.size, args.port


def main() -> None:
    size, port = parse_args()
    challenges = load_all(size)
    for challenge in challenges.values():  # Mira first, then Renewal
        print(challenge.load(), flush=True)
    key = read_env_key(ENV_FILE, 'GEMINI_API_KEY')
    model = os.environ.get('GEMINI_MODEL', '').strip() or DEFAULT_MODEL
    print('Gemini: %s (model %s)' % ('key found' if key else 'no key, /api/ask will return 503', model), flush=True)
    server = ThreadingHTTPServer(('127.0.0.1', port), make_handler(Api(challenges, size, key, model)))
    print('Listening on http://127.0.0.1:%d' % port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
