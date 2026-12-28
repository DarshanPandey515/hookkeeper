# Webhook delivery requirements digest

Status: approved with Q1–Q8 decisions and the six follow-up changes. Requirements, stories, design, and traceability share one approval gate before enforcement and implementation.

## Sources and repository findings

- [BRD](../brd.md): the business reason and constraints.
- [PRD](../prd.md): product behavior and acceptance targets.
- Repository inspection found only README.md and the two source documents. There is no application code, CI, dependency configuration, or CodeGraph index to reuse or audit.
- The brief retains its five-day, 10–12-hour planning constraint; the exact submission date is unspecified. The user will supply a custom UI skill during UI work and configure existing infrastructure at deployment time.
- The revised workflow combines stories, design, and traceability into one approval gate. After approval, build enforcement first, then ingest and the worker as the first product slices.

## Extracted requirements

1. **R1 — Durable acknowledgement.** Save the event and its destination deliveries together before returning 200; return 503 if saving fails. Accepted events must not disappear. [BRD R1; PRD §5 R1, §11]
2. **R2 — Provider verification and ingest responses.** Verify provider signatures; return 401 for invalid signatures, 413 above 256 KB, 200 for saved or duplicate events, and 503 when saving fails. [PRD §11, §13]
3. **R3 — Provider deduplication.** Store a provider event once per source using its external ID. Accept, flag, and do not deduplicate events without an external ID. Verify provider ID locations and GitHub redelivery behavior against official documentation before implementation. [BRD Delivery rules; PRD §11]
4. **R4 — Routing and independent fan-out.** Connect sources to apps through enabled routes. Each app has independent delivery state, retries, and limits. Store and flag events with no route. [BRD R6; PRD §3, §5 R6, §11]
5. **R5 — Delivery outcome.** Any 2xx succeeds; every other response, redirects, and a 10-second timeout fail. Delivery is at least once and unordered; every outgoing request carries a stable X-Event-ID. [BRD Delivery rules; PRD §6, §15]
6. **R6 — Retry schedule.** Retry after failures one through five at 1 minute, 5 minutes, 30 minutes, 2 hours, and 6 hours, with 20% jitter; the sixth failure becomes dead. Keep this schedule: a lone event fails at about 0, 1, and 6 minutes, then next retries at about 36 minutes. A destination recovering at minute 20 may therefore wait about 16 minutes without jitter; recovery is automatic, not immediate. Honor Retry-After on 429 and 503 up to 6 hours. [BRD Delivery rules; PRD §6]
7. **R7 — Worker recovery.** Poll every second; claims last 30 seconds. Reclaim expired claims and reject stale results from the previous lease owner. Restart API and worker automatically. The one-second discovery poll must not gate active queue draining: refill a freed slot immediately. [PRD §6, §13, §16]
8. **R8 — Fair concurrency.** Limit active requests to five per app and 50 overall, and claim fairly across apps. A failing destination must not delay a healthy destination beyond its five-second first-attempt target. [PRD §5 R6, §6]
9. **R9 — App pause and recovery.** Pause after five consecutive failures; hold waiting and new deliveries. Probe the oldest held delivery once a minute. Successful probes resume the app; failed probes return to held unless the sixth failure makes them dead. Held deliveries become dead after 24 hours. [BRD R2, Delivery rules; PRD §6]
10. **R10 — Incident lifecycle.** Maintain one open incident per app. Open on pause or first dead delivery, update subsequent failure counts, and close when the app is unpaused and a delivery succeeds. Keep unreplayed dead deliveries on Home after closure. [PRD §7]
11. **R11 — In-app and Slack alerts.** Show incidents in the app and post to one Slack incoming webhook, once on opening and once on closing. Retry failed Slack posts three times and retain their failure state in the app. Email is excluded. [BRD R3, Decisions; PRD §7]
12. **R12 — Event history.** Show original payload, masked headers, destinations, all attempts, status codes, latency, and capped responses. Attempt numbering continues across replays. [BRD R4; PRD §5 R4, §11–13]
13. **R13 — Replay.** Replay one or up to 500 deliveries while preserving event ID, payload, and old history. Reset the retry counter; skip pending, sending, retrying, and held deliveries. Confirm replay of delivered deliveries and send X-Replay: true. Limit bulk replay to five sends per second per app and show the count before submission. [BRD R5; PRD §5 R5, §8, §11]
14. **R14 — Impact eligibility and customer grouping.** Include retrying, held, and dead deliveries. Group by email, then phone, provider customer ID, then order ID. Count unreadable events as ungrouped. GitHub and unsupported payloads remain ungrouped. [BRD R8; PRD §9]
15. **R15 — Impact amounts.** Count each undelivered Razorpay or Stripe payment ID once; ignore refunds. Keep Shopify order value separate and totals separated by currency. Use “undelivered.” Verify provider fields against official documentation. [BRD R8; PRD §5 R8, §9]
16. **R16 — Event search.** Search by email, phone, order ID, and payment ID; filter by status, source, app, and date range, with cursor pagination. [PRD §3, §11–12]
17. **R17 — Source, app, and route setup.** Add sources, display ingest URLs and secrets, add apps, and configure route toggles. Expose GET, POST, and PATCH setup APIs. [PRD §3, §11–12]
18. **R18 — Simulator events.** Send one sample or 100 fictional events from Razorpay, Stripe, Shopify, or GitHub through the real ingest and worker path. Display each send result. [BRD R7; PRD §10, §12]
19. **R19 — Simulator receivers and timing.** Provide Orders and Analytics receivers with success, failure (500 or 503), and slow (1–30 seconds) modes. Changes affect the next attempt. Fast mode divides retry, probe, and held timings by 360 and is visibly labeled. Only retry, probe, and held-expiry durations scale. Unprobed held deliveries expire after four minutes in fast mode; do not claim every event dies within two minutes. [PRD §5 R7, §10]
20. **R20 — Demo access and reset.** Provide one demo login and a demo-data reset button. [BRD Scope; PRD §10–11]
21. **R21 — Home.** Show incidents, unreplayed dead deliveries, no-route events, then recent events. Use “Nothing needs you.” and, before any events, “Send a sample event.” [PRD §7, §12]
22. **R22 — Screens and feedback.** Provide Home, Events, Event detail, Affected, Apps and sources, and Simulator. Include the specified empty states, loading skeletons, retryable errors naming what failed, collapsible/scrolling payloads, and refresh lists every three seconds. [PRD §12]
23. **R23 — Accessibility and usability.** Support 360 px layouts, laptop and phone use, keyboard actions, and non-color status cues. A first-time user must complete main flows without instructions; impact is reachable within two clicks. [BRD User and success, Scope; PRD §2, §12, §16]
24. **R24 — Performance.** Record 100 of 100 events sent within 10 seconds, p95 ingest latency below one second, and first healthy delivery attempt within five seconds. Paginate lists at 10,000 events. The five-second first-attempt target includes the 100-event burst with 2 KB payloads and a 100 ms healthy receiver. [BRD User and success; PRD §2, §13, §16]
25. **R25 — Authentication and request protection.** Hash the demo password; use secure same-origin session cookies with CSRF protection through a Vercel rewrite. Rate-limit login and ingest above the 100-event acceptance workload. Mask secret headers. [PRD §13]
26. **R26 — Destination URL protection.** Block private and metadata addresses and redirects, except for the two built-in receivers. [PRD §13, §16]
27. **R27 — Retention.** The BRD says history is kept 30 days. The PRD requires deleting eligible delivered/dead payloads and response bodies after 30 days while keeping status and attempt metadata; unfinished deliveries retain payloads. The user resolved the conflict in favor of the PRD: delete bodies 30 days after all deliveries for the event are delivered or dead. [BRD Delivery rules, Decisions; PRD §13]
28. **R28 — Storage.** Cap response bodies at 4 KB, warn at 400 MB, and refuse acknowledgement when the database cannot write. Plan for the specified 500 MB database limit. [PRD §13–14]
29. **R29 — Gateway health.** /health fails when the database is unreachable or the worker heartbeat is more than 60 seconds old. A free external monitor alerts the user when the gateway cannot. [PRD §7]
30. **R30 — Deployment architecture.** Use React and TypeScript on Vercel, async Django on one GCP VM, and Postgres on Supabase. Celery, Redis, and WebSocket updates are excluded. [BRD Constraints, Scope; PRD §4]
31. **R31 — Document operational limits.** Describe the single-VM ingest outage limitation in ARCHITECTURE.md, rely on provider retries where available, and explain manual GitHub redelivery after a gateway outage. [BRD Constraints and risks; PRD §14]
32. **R32 — Domain records and uniqueness.** Preserve source, app, route, event, delivery, attempt, and incident records and their specified fields; enforce unique source/external ID, event/app, source/app, and one open incident per app. Provide the specified delivery and event lookup indexes. [PRD §11]
33. **R33 — Scope limits.** One store and one user; no tenancy, billing, teams, roles, marketing site, transforms, custom mapping builder, or ordered delivery. A 2xx acknowledges app acceptance, not order fulfillment. [BRD Scope; PRD §4, §15]
34. **R34 — Verification and demonstration.** Automate the PRD §16 reliability, security, impact, and retention cases; demonstrate history, independent fan-out, failure alerts, affected customers, recovery, and replay in under five minutes. [PRD §16]

35. **R35 — Historical fan-out.** Explicitly create missing deliveries for saved events using current enabled routes, including previously unrouted events and apps added later. Never duplicate an existing event/app delivery. [User Q3 decision; extends PRD §8 and §11]

## Confirmed conversation decisions

- The original brief’s planning constraint is retained; no deadline-based scope reduction is authorized.
- The custom UI skill will be provided during UI work; infrastructure configuration happens at deployment time.
- Route changes affect future ingest; historical deliveries require an explicit action. Replay into a paused app remains held. Slow requests exceeding ten seconds fail. Demo reset clears activity and restores sample setup.

## Resolved questions and resulting rules

| Decision | Confirmed behavior |
| --- | --- |
| Q1 | PRD retention wins. Delete bodies 30 days after every delivery for that event is delivered or dead. Keep metadata. Unfinished events retain their bodies. |
| Q2 | Single replay without a body returns 410 with code payload_expired. Bulk replay skips those deliveries and reports them. |
| Q3 | Include historical delivery creation, including a new app receiving old events. This is an approved scope extension, recorded as R35. |
| Q4 | Authentic malformed and unsupported payloads are saved as raw bytes, return 200 after commit, and are flagged. Signature verification must not depend on successful JSON parsing. |
| Q5 | Merge customers by normalized email or phone. Order identity is source-scoped; payment identity is provider-scoped. |
| Q6 | X-Replay only informs the destination. The receiving app decides whether to repeat processing. |
| Q7 | The five-second healthy first-attempt target includes the 100-event burst using 2 KB bodies and a 100 ms receiver. |
| Q8 | Only retry, probe, and held-expiry clocks scale. Polls, leases, request timeouts, and send-rate limits remain unchanged. |

## Corrections carried into checks

| Correction | Required deterministic check |
| --- | --- |
| A discovery poll must not limit queue throughput | Worker scheduler test verifies replacement claims happen on completion without advancing the discovery clock; burst benchmark verifies all first attempts begin within five seconds. |
| A lone event does not retry at minute 20 | Fake-clock test expects attempts at 0, 1, 6, and 36 minutes with jitter fixed to its midpoint and verifies delivery after recovery at minute 20 without clicks. |
| Fast mode does not expire every held event in two minutes | Fake-clock tests keep an unprobed held event alive at 120 seconds and expire it at 240 seconds; demo checks use accurate wording. |
| Retention and replay must agree | Database tests protect mixed-state event bodies; API tests assert 410 payload_expired and reported bulk skips. |

## Specification gaps to resolve in technical design

These are engineering decisions, not additional product requirements: exact rate limits and error schemas; pagination ordering; jitter distribution and Retry-After precedence; completion ordering for concurrent app failures; fairness policy; incident count meaning; Slack retry timing and durable dispatch; retention-job cadence; secret masking rules; header forwarding/signing; operational logs and metrics; database storage measurement and warning placement; setup input validation; bulk replay atomicity; response byte measurement and encoding.

## Assumptions awaiting confirmation

ASSUMPTION: none added. Unresolved behavior remains explicitly open rather than becoming a requirement.

## Workflow prerequisites

The user explicitly waived the Statechart skill prerequisite. Mermaid state diagrams with named events, guards, actions, and transition tests satisfy the design requirement.

Enforcement belongs after specification approval and before product implementation, following the explicit phase sequence. No source code or enforcement configuration is created in this stage.

## Approved implementation simplifications

Ingest locks affected apps only and never the singleton coordinator. Recovery uses count/confirmation and simple per-delivery idempotency, without preview/result tables. Customer grouping selects email, else phone, else the PRD fallbacks without transitive links. Enforcement is standard Ruff/mypy/ESLint/strict TypeScript/tests, with no custom AST/graph checkers or violation fixtures, timeboxed to 45 minutes. The first slice is local ingest → claim → send → retry with duplicate/crash tests and Docker support. Deploy it after SSH access is provided, before UI work. Preserve mono-ui.skill for UI work with red failure states and specific errors.
