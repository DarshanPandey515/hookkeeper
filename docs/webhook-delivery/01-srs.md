# Webhook delivery software requirements specification

Status: approved with Q1–Q8 and the six follow-up changes. Derived from [00-requirements.md](00-requirements.md). The combined specification is approved; apply the six follow-up simplifications before implementation.

## Purpose

Hookkeeper records incoming webhooks before acknowledging them, delivers each event independently to connected apps, retries temporary failures, and gives the store engineer enough history and customer impact information to recover undelivered work.

## Functional requirements

### Receive and route events

- **FR-1 — Save before acknowledgement.** When a valid new request reaches POST /in/{source_id}, the system commits its event and a delivery for every enabled destination together, then returns 200. When the transaction fails, it returns 503 and does not acknowledge acceptance. A partial event/delivery transaction is not allowed. Links: R1, R4, R32.
- **FR-2 — Verify and limit incoming requests.** When ingest receives a provider request, it verifies the signature against the configured source secret. Invalid signatures return 401; bodies above 256 KB return 413 and are not saved. Verify authenticity using raw bytes before parsing. Authentic malformed or unsupported content is saved, flagged, and acknowledged with 200 after commit. The design fixes the byte boundary at 262,144 bytes. Links: R2.
- **FR-3 — Deduplicate provider events.** When a source receives an external ID already stored for that source, ingest returns 200 without creating another event or delivery. Concurrent duplicates produce one stored event. When the external ID is missing, each accepted request creates a separate flagged event. Provider ID extraction must be verified before implementation. Links: R3, R32.
- **FR-4 — Preserve unrouted events.** When no enabled route exists, ingest still commits the event, returns 200, and exposes its no-route condition on Home and Event detail. Explicit historical delivery creation is supported by FR-37. Links: R1, R4, R21.
- **FR-5 — Independent destinations.** When an event matches multiple routes, each destination receives its own delivery record, outcome, retry schedule, and limits. Failure at one destination cannot change another destination's delivery state. Route changes apply to future events, as previously accepted. Links: R4, R8.

### Deliver and recover

- **FR-6 — Classify responses.** When a worker sends a delivery, any 2xx marks it delivered. Any other HTTP response, connection failure, redirect, or request exceeding ten seconds counts as failure. Redirects are not followed. Every outgoing attempt carries the same X-Event-ID for its event. Links: R5, R26.
- **FR-7 — Schedule retries.** When an unpaused delivery fails for the first through fifth time, schedule its next attempt using 1 minute, 5 minutes, 30 minutes, 2 hours, or 6 hours respectively with 20% jitter. Its sixth failure makes it dead. For 429 and 503, honor valid Retry-After up to six hours. Use the design’s explicit jitter and Retry-After calculation. Keep the original schedule: a lone event recovering at minute 20 may not retry until about minute 36 without jitter; no fifteen-minute retry is added. Links: R6.
- **FR-8 — Claim and recover work.** When a worker claims a due delivery, assign a lease token and a 30-second lease. Expired work becomes claimable again. A result carrying an obsolete token cannot change delivery state. Two workers cannot hold a valid claim for the same delivery simultaneously. Links: R7, R32.
- **FR-9 — Enforce concurrency and fairness.** When workers claim deliveries, no app has more than five active outgoing requests and the whole service has no more than 50. Claiming must allow healthy apps to progress while another fails. Refill capacity immediately when a request completes; do not wait for the next one-second discovery poll. The design specifies a shared round-robin claim cursor. Links: R8.
- **FR-10 — Pause a failing app.** When an app reaches five consecutive failures, pause it and move its pending/retrying deliveries to held. Newly created deliveries for that app start held. An in-flight failure while paused returns to held unless it has exhausted retries. Ordering of concurrent results must be defined in design. Links: R9.
- **FR-11 — Probe and resume.** When a paused app's probe is due, send its oldest held delivery once per minute. This counts as an attempt. Success unpauses the app and releases remaining held work to pending. Valid Retry-After can delay a failed probe beyond the default one-minute minimum, up to six hours. Failure returns the probe to held, or dead at its sixth failure. Links: R9.
- **FR-12 — Expire held work.** When a delivery has been held for 24 hours, mark it dead. The treatment of repeated holding periods must be specified in design. Links: R9.

### Incidents and recovery actions

- **FR-13 — Open and update incidents.** When an app first pauses or produces a dead delivery, open one incident if none is open. Further failures update that incident rather than opening another. Keep at most one open incident per app. The precise count definition belongs in design. Links: R10, R32.
- **FR-14 — Close incidents.** When an app is unpaused and a delivery succeeds, close its open incident. Dead deliveries that have not been replayed remain visible on Home. Links: R10, R21.
- **FR-15 — Notify incident changes.** When an incident opens or closes, show the change in-app and dispatch one Slack message for that transition to the configured incoming webhook. Failed posts receive three retries and remain visible in-app. Delivery mechanics must prevent duplicate application dispatch where possible; remote acknowledgement uncertainty must be addressed in design. Links: R11.
- **FR-16 — Show complete delivery history.** When GET /api/events/{id} loads an event, show its payload, masked headers, destinations, statuses, and attempt timeline with response status, latency, and response body up to the storage cap. After body deletion, show retained metadata and an explicit expired-body state. Links: R12, R27, R28.
- **FR-17 — Replay eligible deliveries.** When POST /api/replays targets one or up to 500 dead deliveries, queue them using the original event ID and payload, reset the retry counter, and preserve old attempts with continuing history numbers. Pending, sending, retrying, and held deliveries are skipped. A paused app holds replayed work. When a single targeted delivery’s payload is absent, return 410 with code payload_expired. Bulk replay skips those deliveries and returns their IDs and reason. Links: R13.
- **FR-18 — Confirm replay of delivered work.** When a user selects delivered deliveries for replay, require confirmation before queueing and include X-Replay: true on their outgoing replay attempts. This header does not guarantee the receiving app repeats business processing; the receiving app owns that decision. Links: R5, R13.
- **FR-19 — Preview and limit bulk replay.** When a user selects a bulk replay, show the delivery count before submission and require recount and confirmation if the eligible count changes at submission. Send replay work at no more than five requests per second per app. The request accepts delivery IDs or a filter; validation, selection consistency, partial outcomes, and errors belong in the design contract. Links: R13.

### Customer impact and investigation

- **FR-20 — Select affected work.** When GET /api/affected calculates impact, include events with at least one retrying, held, or dead delivery and count each payment only once despite multiple affected destinations. Exclude events whose deliveries are all pending, sending, or delivered. Links: R14, R15.
- **FR-21 — Group customers.** When an eligible event has usable customer identifiers, choose email first, then phone, provider customer ID, then order ID. Count unreadable or unsupported events as ungrouped. Group by one normalized email key, else one normalized phone key, across providers. Do not bridge different key types or merge transitively. Scope provider customer IDs to provider and order IDs to source; normalization and conflict handling are fixed in design. Links: R14.
- **FR-22 — Calculate amounts.** When eligible Razorpay payment.captured or Stripe payment_intent.succeeded events expose verified fields, sum undelivered payments once per payment identity, per currency, in minor units. Shopify orders/paid contributes separate order value using its decimal total and currency. Ignore refunds and never combine currencies. Scope payment identity to provider, so the same payment arriving through two sources counts once. Links: R15.
- **FR-23 — Search and paginate.** When GET /api/events receives q, status, source, app, from, to, and cursor parameters, support lookup by email, phone, order ID, and payment ID and apply the requested filters with cursor pagination. Show the specified no-results state. Match semantics, date boundaries, cursor validation, and page size belong in design. Links: R16, R24.

### Setup and demonstration

- **FR-24 — Configure sources and destinations.** When the user opens Apps and sources, show app health, source ingest URLs, secrets, and per-source route toggles. GET, POST, and PATCH /api/sources, /api/apps, and /api/routes support the setup flow. Provider options, required fields, validation, and error schemas will be specified in design. Links: R17, R32.
- **FR-25 — Validate destination addresses.** When creating or updating an app and when making an outgoing request, prevent requests to private or metadata addresses and do not follow redirects. Only the two built-in receiver destinations receive the specified exception. Address resolution and rebinding defenses belong in design. Links: R26.
- **FR-26 — Send simulator samples.** When POST /api/simulator/send requests one event or 100 fictional events from a supported provider, send them through the actual signature verification, ingest, and delivery path. The UI shows the result of each send. Links: R18.
- **FR-27 — Configure receivers.** When PATCH /api/simulator/receivers/{id} changes Orders or Analytics, its next attempt uses success, 500/503 failure, or a chosen 1–30 second response delay. Delays beyond ten seconds fail under the actual delivery timeout. Links: R19, R5.
- **FR-28 — Accelerate demonstration time.** When fast retries are enabled, display that mode and divide retry, probe, and held durations by 360. Do not scale discovery polling, leases, request timeouts, or send-rate limits. A continuously failing probed delivery may go dead within two minutes; an unprobed held delivery expires after four minutes in fast mode. Do not promise every delivery dies within two minutes. Links: R19.
- **FR-29 — Authenticate the demo user.** When POST /api/login receives the configured demo credentials, establish the protected demo session. Store only a password hash. Invalid credentials and rate-limit responses require exact design contracts. Links: R20, R25.
- **FR-30 — Reset demo data.** When the demo reset action runs, clear demo activity and restore sample sources, apps, routes, and receiver settings, as previously accepted. Concurrency with sends, reset confirmation, endpoint, and exact sample records belong in design. Links: R20.

### Product screens and operations

- **FR-31 — Prioritize Home.** When Home loads, present incidents and unreplayed dead deliveries, no-route events, then recent events. Use “Nothing needs you.” when nothing needs attention and “Send a sample event.” before events exist. Links: R21.
- **FR-32 — Present screen states.** When any required screen loads or fails, show its loading skeleton or a retryable error naming the failed operation. Event detail supports scrolling and collapsing long payloads and the no-route message. Events, Affected, and setup use the PRD's specified empty states. Lists refresh every three seconds. Links: R22.
- **FR-33 — Retain and remove bodies.** When records reach their approved retention boundary, remove eligible payload and response bodies, retain status and attempt metadata, and preserve unfinished delivery payloads. Start the 30-day clock when every delivery for that event is delivered or dead. Replay or historical delivery creation cancels that clock while work is unfinished; a later all-terminal transition starts it again. Unrouted events retain bodies until deliveries exist and finish. Links: R27.
- **FR-34 — Report storage pressure.** When database storage reaches 400 MB, expose a warning. Cap stored responses at 4 KB and incoming payloads at 256 KB; when persistence fails, respond 503. Warning location and measurement belong in design. Links: R28, R1.
- **FR-35 — Report gateway health.** When GET /health runs, return an unhealthy result if the database cannot be reached or the worker heartbeat is older than 60 seconds. Configure a free external monitor to alert the user about unhealthy service. Exact response schema, probe timeout, and external-monitor configuration belong in design. Links: R29.
- **FR-36 — Explain operational recovery.** When delivering deployment documentation, include ARCHITECTURE.md describing single-VM ingest downtime, reliance on supported provider retries, and manual GitHub redelivery after gateway outages. Links: R31.

- **FR-37 — Create historical deliveries.** When the user explicitly selects up to 500 saved events and current enabled destination routes, create only missing event/app deliveries. Return existing pairs as skipped, hold new work for paused apps, and preserve the event ID and payload. A single expired event returns 410 payload_expired; bulk skips and reports expired events. Do not resend an existing delivery through this action. Links: R4, R13, R35.

## Non-functional requirements

- **NFR-1 — Durable throughput.** In the acceptance run, record all 100 provider-unique events sent within ten seconds, exactly once per source/external ID, with p95 acknowledgement below one second. Use 2,048-byte payloads and a 100 ms healthy receiver for the burst test; record the environment alongside the result. Links: R1, R3, R24.
- **NFR-2 — Healthy delivery latency.** Start the first outgoing attempt within five seconds for a healthy app, including when another app fails. This applies to all events in the 100-event burst with 2,048-byte bodies and a 100 ms healthy receiver, measured from each event’s commit to its first outgoing request. Completion-triggered slot refill is required. Links: R8, R24.
- **NFR-3 — Automatic recovery.** In a fake-clock test, a 20-minute destination outage recovers without a user click. Worker termination during send loses no accepted event; stale results cannot change current state. Links: R7, R9, R34.
- **NFR-4 — Scheduling limits.** Poll every second, use 30-second leases, cap concurrency at five per app and 50 overall, and enforce five bulk replay sends per second per app. Links: R7, R8, R13.
- **NFR-5 — Investigation scale.** Lists remain paginated with 10,000 stored events. The documents provide no maximum list-response latency; no additional numerical target is asserted. Links: R16, R24.
- **NFR-6 — Request security.** Reject bad signatures, block prohibited destination addresses and redirects, mask secret headers, hash the password, and enforce secure same-origin cookies and CSRF through a Vercel rewrite. Rate limits must admit the 100-in-ten-seconds acceptance workload; exact limits belong in design. Links: R2, R25, R26.
- **NFR-7 — Body and retention limits.** Enforce 256 KB incoming payload and 4 KB stored response caps; warn at 400 MB. Apply the approved 30-day retention policy without deleting unfinished payloads. Use 262,144 incoming bytes, 4,096 stored response bytes, and a 400,000,000-byte warning threshold. Bodies expire 30 days after the event becomes all-terminal. Links: R27, R28.
- **NFR-8 — Accessible interaction.** At 360 px width and laptop width, every action is keyboard-operable and every status includes a cue beyond color. From the primary product navigation, affected customers are reachable within two clicks. Links: R23.
- **NFR-9 — First-use usability.** A first-time user completes setup, investigation, and recovery flows without instructions on laptop and phone. The automated portion must cover navigation and accessible actions; actual first-use comprehension also requires observed human evaluation. Links: R23, R34.
- **NFR-10 — Operational availability.** Automatically restart API and worker; fail health when the database is unreachable or heartbeat age exceeds 60 seconds; provide external monitoring. The sources specify no uptime percentage and the single VM remains a failure point. Links: R7, R29, R31.
- **NFR-11 — Deployment constraints.** Deploy React/TypeScript to Vercel, async Django API and worker to one GCP VM, and Postgres to Supabase. Do not introduce Celery, Redis, or WebSockets. Links: R30.
- **NFR-12 — Relational integrity.** Enforce the source/external-ID, event/app, route source/app, and single-open-incident uniqueness rules and specified lookup indexes in persistent storage. Missing external IDs must not collapse distinct requests. Links: R3, R32.
- **NFR-13 — Verification coverage.** Cover every PRD §16 behavior in the later traceability matrix and executable tests where objectively automatable. Run a demonstration under five minutes covering successful history, isolation, impact, incidents, recovery, and replay. Human first-use evaluation is separately identified in NFR-9. Links: R34.

## Business rules

1. Acceptance means the gateway saved the event; destination 2xx means the app accepted it. Neither proves fulfillment.
2. Events are source-level records. Deliveries are per-destination work; attempts are immutable history entries for each actual send.
3. At-least-once transport permits repeated sends after uncertain outcomes. Receiving apps own business-level deduplication.
4. An incident belongs to one app and aggregates its failures. Closure does not remove undelivered dead work.
5. Retry budget resets on replay, but visible history numbering never resets.
6. Supported impact parsers are Razorpay payment.captured, Stripe payment_intent.succeeded, and Shopify orders/paid. Unsupported payloads remain ungrouped.
7. Refunds do not contribute to impact. Currency totals and payment versus order totals remain separate.
8. A route is unique for a source/app pair, and a delivery is unique for an event/app pair.
9. The only built-in destination exceptions are Orders and Analytics.
10. State names pending, sending, delivered, retrying, held, and dead follow the PRD; exact states, events, guards, and actions are specified by the Mermaid state diagrams in 03-design.md, as approved by the user in place of the Statechart skill.

## Glossary

| Term | Meaning |
| --- | --- |
| Source | A provider connection that receives webhooks at its own ingest address |
| Event | The saved original provider notification |
| External ID | Provider identifier used to recognize a repeated event for a source |
| App | A destination receiving events |
| Route | An enabled or disabled connection from a source to an app |
| Delivery | One event's work for one destination |
| Attempt | One outgoing request and its recorded result |
| Lease | Temporary ownership of a delivery by a worker |
| Pending | Queued for its initial or replay send |
| Sending | Currently claimed for an outgoing attempt |
| Retrying | Waiting for a scheduled retry |
| Held | Waiting because its app is paused |
| Dead | No longer scheduled automatically after retry exhaustion or held expiry |
| Probe | A held delivery sent to test whether a paused app recovered |
| Incident | An app's aggregated period of failures requiring attention |
| Replay | Explicitly queueing eligible delivery work again while preserving history |
| Amount at risk | Undelivered payment amount; it does not mean the payment itself was lost |
| Ungrouped | An event for which supported customer impact data cannot be extracted |

## Out of scope

Billing, teams, roles, multi-store tenancy, marketing pages, payload transforms, custom mapping builders, ordered delivery, Redis, Celery, WebSockets, email alerts, guaranteed exactly-once business processing, and proof that an accepted order was fulfilled. Links: R30, R33.

## Decisions and assumptions

Q1–Q8 are resolved in the digest. Engineering decisions are specified in 03-design.md rather than left as implementation guesses. The original five-day, 10–12-hour brief is recorded as a planning constraint; this specification does not authorize scope cuts.

ASSUMPTION: none added. The follow-up design changes are approved.

The user waived the Statechart skill dependency; Mermaid state diagrams and transition tests will define the flows. The custom UI skill remains an input to later UI implementation. After approval, implement enforcement first, then ingest and worker behavior.

The approved first slice is implemented locally with Dockerfile/Compose, then deployed after SSH access is supplied and before UI work. Ingest may lock its affected apps but never the claim coordinator.
