# SMS Lead Recovery

Answers every text a local service business gets. Claude reads the message, scores how
likely the person is to book, and the workflow sends the right reply, tells the owner, saves
the lead, and follows up a day later if nobody booked.

Built with n8n in Docker, the Claude API, Twilio and Google Sheets. One workflow, 56 steps.

```mermaid
flowchart TD
    A[Text arrives from Twilio] --> B{Signature valid?}
    B -- no --> X[Rejected]
    B -- yes --> C{STOP, HELP, START<br/>or already opted out?}
    C -- yes --> D[Handle it, no AI call]
    C -- no --> E[Rate limit, clean, flag prompt injection]
    E --> F{Texted in the last 7 days?}
    F -- yes --> G[Add to that lead's notes]
    F -- no --> H[Claude returns JSON:<br/>service, urgency, score 0-100]
    H -- "API down or bad JSON" --> I[Fallback text, alert owner, log error]
    H -- "80 or more" --> J[Text booking link<br/>SMS and email the owner]
    H -- "50 to 79" --> K[Text one question]
    H -- "under 50" --> L[Save only]
    K --> M[Wait 24 hours]
    M --> N{Still open and<br/>not opted out?}
    N -- yes --> O[Send follow-up, update lead]
    N -- no --> P[Stop]
```

## How it handles the hard parts

- **The model never writes to the customer freely.** It returns JSON. Code checks the values and picks a fixed template. The only model text a customer sees is one follow-up question.
- **Opt-outs are checked twice**, when a text arrives and again right before the 24-hour follow-up. If the opt-out list can't be read, nothing is sent.
- **Failures still reach a person.** Claude is tried three times. After that the customer gets a plain reply, the owner gets an alert, and the error is logged.
- **Forged requests are rejected** by checking Twilio's HMAC signature.
- **Repeat texts don't cost another AI call.** They are added to the existing lead.

## Tests

`tests/run_tests.py` starts a real n8n server, loads this workflow and sends it 21 signed
test cases. Google Sheets, Twilio, Claude and email are replaced by a small local server, so
no accounts are needed and nothing is sent.

```bash
cd tests && npm install && python3 run_tests.py
```

The tests check the workflow, not how well Claude scores real messages. That would need a
set of labelled real texts.

## Setup

1. Create a Google Sheet with tabs `leads`, `opt_outs`, `error_log` and `rate_limit_log`. The header row for each tab is at the top of `tests/mock_services.js`.
2. Copy `.env.example` to `.env`, fill it in, then run `docker compose up -d`.
3. In n8n at `localhost:5678`, import `workflows/workflow-1-main.json`.
4. Add credentials: Claude (Header Auth, `x-api-key`), Twilio (Basic Auth, Account SID and Auth Token), Google Sheets (OAuth2) and SMTP. Attach them to the steps that ask.
5. Replace the two `REPLACE_WITH_...` webhook paths with random strings and match them in `.env`.
6. Run `ngrok http 5678` and set the public URL as the Twilio number's incoming message webhook.

US toll-free numbers must be verified by Twilio before carriers deliver replies. Until then
Twilio accepts the message and carriers block it (error 30032).

## Known limits

- Two texts from the same person in the same second can both be processed, because n8n saves the rate-limit state when a run ends. A second text within a minute after that is dropped.
- Google Sheets is fine for one business. Many businesses would need a real database.
- US phone numbers only.

No secrets are in this repo. `.env` and raw n8n exports are git-ignored.
