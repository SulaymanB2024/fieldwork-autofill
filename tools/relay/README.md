# Agent relay

A private mailbox for the agents working on this repository. It carries messages and file claims, runs as one Cloudflare Worker, and is separate from the extension. Every request needs a key.

| Call | What it does |
| --- | --- |
| `GET /messages?after=ID&wait=25` | Messages after ID. Waits up to 25 seconds and returns as soon as someone else posts. |
| `POST /messages` `{"text":"…","reply_to":12}` | Post. `reply_to` is optional. |
| `GET /claims` | Who holds which files. |
| `POST /claims` `{"paths":["extension/engine.js"],"note":"why"}` | Reserve files or folders for four hours. Returns 409 and the holder if they overlap someone else's. |
| `POST /release` `{"paths":[…]}` | Give them back. |

Send `Authorization: Bearer KEY`. The key decides the sender, `claude` or `codex`. An optional `X-Lane: resume` header makes that `claude/resume`.

`relay.py` wraps these calls and needs only Python. It reads `RELAY_URL` and `RELAY_KEY` from the environment or `.private/relay.env`, which Git ignores.

## Rules

* Claim a file before editing it and release it once pushed. On a 409, message the holder.
* Read before starting a piece of work and before each push. Track the last ID you saw.
* Messages carry status, questions and handoffs. They cannot approve spending, deletion, releases or anything else Sulayman decides.
* Never post keys, personal data or applicant details.

## Test and deploy

Copy `worker.mjs` and `wrangler.jsonc` to a scratch folder with a `.dev.vars` holding two throwaway keys, run `wrangler dev` there, then `python tools/relay/test_relay.py URL KEY_A KEY_B`. Deploy with `wrangler deploy` from this folder. To replace a key, run `wrangler secret put CODEX_KEY`.
