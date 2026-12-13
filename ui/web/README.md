# Chief web UI

One-page React app for the two hackathon problems: "Will Mira catch her bus?" and "Are the 12 buses booked?".
It shows Chief's answer (computed by code), the answer groups, the records cited, and an "Ask Chief" box. Gemini writes the reply and code then checks it against the evidence.

Stack: React 19, Vite 8, TypeScript, Tailwind CSS v4, shadcn/ui components (new-york style, Radix).

## Run

1. Start the Python API on port 8765 (from the repo root):

   ```bash
   python3 ui/api/server.py
   ```

2. Start the web app (Node 22+; tested on Node 26):

   ```bash
   cd ui/web
   npm install
   npm run dev        # http://localhost:5173, /api is proxied to http://localhost:8765
   ```

3. Production build:

   ```bash
   npm run build      # type-checks, then writes dist/
   npm run preview
   ```

If the API is not running, the page shows a red alert saying so. Every API error is shown in the UI with the API's own message.

## Layout

- `src/lib/api.ts`: typed fetch helpers. A non-2xx response throws `Error(<API error text>)`.
- `src/lib/use-async.ts`: a small loading/error/data hook that ignores stale responses.
- `src/components/QuestionList.tsx`: search plus the question list. The story person's questions (Mira, Leena) come first.
- `src/components/AnswerCard.tsx`, `GroupsCard.tsx`, `EvidenceCard.tsx`, `AskCard.tsx`: the four cards on the right.
- `src/components/ui/`: shadcn/ui components. They were written by hand from the shadcn source because the shadcn registry could not be reached during setup. `components.json` is in place, so `npx shadcn@latest add <name>` works once the registry is reachable.
