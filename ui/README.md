# Chief UI (local demo, not part of the scored submissions)

Answers come from the Renewal and Mira code unchanged (the API checks all answers against the committed
`pilot.jsonl` at start-up). Gemini only explains: it sees the question, our answer, the cited records and the
decision rules, and our code then checks every record ID and number in its reply.

```sh
# terminal 1, from the hackathon folder (Python 3.9+, no packages); reads GEMINI_API_KEY from the env or .env
python3 ui/api/server.py                 # http://127.0.0.1:8765, add --size 10000 for the large data
# terminal 2 (Node 20+)
cd ui/web && npm install && npm run dev  # http://localhost:5173
```
Without a key everything works except "Ask Chief", which shows the error on the page.
