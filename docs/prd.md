# PRD: Reliable webhook delivery

Companion to the [BRD](https://claude.ai/artifact/KBBSEEEYSLU1urbaEHYL2P). All requirements are P0. P1 items ship only if P0 works end to end.

## 1. Overview and problem

A gateway receives webhooks, saves them, delivers them to each app and shows what happened. It exists because Riya’s 20-minute outage left her unable to say what was lost or who was affected.

## 2. Goals and success metrics

| Goal | Metric |
| --- | --- |
| No accepted event lost | 100 of 100 recorded when sent within 10 s |
| Fast acknowledgement | p95 ingest reply under 1 s |
| Timely delivery | First attempt within 5 s for a healthy app |
| Self-recovery | A 20-minute outage recovers with no clicks |
| Fast diagnosis | Affected customers visible within 2 clicks |

## 3. Persona and primary flows

Riya is one of three engineers at a small online store, often checking from her phone under stress.

1. **Set up:** add a source, copy its ingest URL and secret, add apps, connect them as routes.
2. **Outage:** delivery fails, retries run, the app recovers, events are delivered.
3. **Needs her:** she gets an alert, reads the last response, fixes the app, replays.
4. **Customer complaint:** she searches by email or order ID and opens that event’s history.

## 4. Scope

**In:** ingest, delivery, retries, history, replay, fan-out, alerts, affected customers, simulator, demo login.

**Out:** billing, teams, roles, marketing site, payload transforms, custom mapping, ordered delivery, WebSockets.

## 5. Functional requirements

| ID | Pri | Requirement | Acceptance criteria |
| --- | --- | --- | --- |
| R1 | P0 | Durable ingest | 200 only after event and deliveries commit; database failure returns 503 |
| R2 | P0 | Automatic retry | A failed delivery succeeds after the app recovers, with no click |
| R3 | P0 | Alerts | Each incident in section 7 raises one alert |
| R4 | P0 | History | Raw payload, headers, attempts, status codes, latency and response are visible |
| R5 | P0 | Replay | One or 500 deliveries can be replayed; old attempts remain |
| R6 | P0 | Fan-out | With one app failing, the other still receives within 5 s |
| R7 | P0 | Simulator | Success, failure and slow modes change behaviour on the next attempt |
| R8 | P0 | Affected customers | Totals match the undelivered payments, counting each payment once |

## 6. Delivery states and retry rules

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> sending: claimed
  retrying --> sending: due
  sending --> delivered: 2xx
  sending --> retrying: failure
  sending --> dead: 6th failure
  pending --> held: app paused
  retrying --> held: app paused
  sending --> held: failure while paused
  held --> sending: probe
  held --> pending: app resumes
  held --> dead: held 24 h
  dead --> pending: replay
  delivered --> pending: replay
```

- Success is any 2xx. Everything else, including 4xx, redirects and a 10 s timeout, is a failure. 4xx is retried on purpose, because a fix on Riya’s side can clear it.
- Delays after failures 1 to 5 are 1 min, 5 min, 30 min, 2 h and 6 h, with 20% jitter.
- Retry-After on 429 or 503 is honoured, up to 6 h.
- The worker polls every 1 s. A claim holds a 30 s lease. An expired lease is reclaimed, and a late result from the old worker cannot change the state.
- Concurrency is 5 per app and 50 overall, with fair claiming across apps.
- App pause (circuit breaker): 5 consecutive failures pause the app and move its waiting deliveries to held. New ones start as held.
- Probe: once a minute the oldest held delivery is sent. It counts as an attempt. Success resumes the app; failure returns it to held, or dead on its 6th.
- A delivery held 24 h becomes dead.
- Delivery is at least once and unordered. Each request carries a stable X-Event-ID, which the app must deduplicate on.

## 7. Alerting rules

Alerts show in the app and post to one Slack incoming webhook.

| Trigger | Message example |
| --- | --- |
| A delivery becomes dead | Orders app: 3 events were not delivered. Last reply 503. |
| An app is paused after 5 failures | Orders app is failing. Deliveries are held. |
| A paused app recovers | Orders app is back. Sending 37 held events. |

An incident opens when an app is first paused or has its first dead delivery. Only one is open per app, and later failures update its counts. It closes when the app is unpaused and a delivery succeeds. Slack gets one message on open and one on close. A failed post is retried 3 times and stays visible in the app. Unreplayed dead deliveries stay on Home after closing.

A free external uptime monitor checks /health, which fails if the database is unreachable or the worker heartbeat is over 60 s old. It alerts Riya when the gateway cannot.

## 8. Replay behavior

- Replay targets deliveries, not the whole event, so a healthy app is not sent it again by accident.
- It keeps the event ID and payload, resets the attempt count and appends to history.
- Dead deliveries can be replayed. Pending, sending, retrying and held ones are already queued and are skipped.
- Replaying a delivered one asks for confirmation and adds X-Replay: true. The app chooses whether to process it again.
- Bulk replay shows the count first and sends at most 5 per second per app.

## 9. Affected-customer view rules

- Includes deliveries that are retrying, held or dead.
- Groups by email, then phone, then provider customer ID, then order ID.
- Amount at risk comes from Razorpay and Stripe payment events, counting each payment ID once. Shopify totals are shown separately as order value. Refunds are ignored.
- Shows totals per currency and never adds currencies together.
- Says “undelivered”, not “lost”.
- Events it cannot read are counted as ungrouped.

Verify these fields against provider docs before building.

| Field | Razorpay payment.captured | Stripe payment\_intent.succeeded | Shopify orders/paid |
| --- | --- | --- | --- |
| Payment ID | payload.payment.entity.id | data.object.id | none |
| Order ID | entity.order\_id | data.object.metadata.order\_id | id |
| Amount, currency | entity.amount (minor units), currency | data.object.amount (minor units), currency | total\_price (decimal), currency |
| Customer | entity.email, contact, customer\_id | data.object.receipt\_email, customer | email, phone, customer.id |

## 10. Simulator and demo requirements

- Send one sample or a burst of 100, from Razorpay, Stripe, Shopify or GitHub, with made-up data.
- Two built-in receivers, Orders and Analytics, each set to succeed, fail (500 or 503) or respond slowly (1 to 30 s).
- Fast retries switch: divides retry, probe and held timings by 360, so a delivery can go dead in under 2 minutes. The screen shows when it is on.
- Sample events go through the real ingest and worker path.
- One demo login and a reset button for demo data.

## 11. API and data model

| Method and path | Purpose |
| --- | --- |
| POST /in/{source\_id} | Ingest |
| POST /api/login | Demo session |
| GET, POST, PATCH /api/sources, /api/apps, /api/routes | Setup |
| GET /api/events?q=&status=&source=&app=&from=&to=&cursor= | Search by email, phone, order or payment ID |
| GET /api/events/{id} | History |
| POST /api/replays | Replay by delivery IDs or filter |
| GET /api/alerts, /api/affected | Attention and impact |
| POST /api/simulator/send, PATCH /api/simulator/receivers/{id} | Demo |
| GET /health | Database and worker heartbeat |

Ingest returns 200 when saved or already seen, 401 for a bad signature, 413 above 256 KB and 503 when it cannot save. Events with no route are stored and flagged.

```mermaid
erDiagram
  SOURCE ||--o{ EVENT : receives
  SOURCE ||--o{ ROUTE : has
  APP ||--o{ ROUTE : has
  EVENT ||--o{ DELIVERY : creates
  APP ||--o{ DELIVERY : gets
  DELIVERY ||--o{ ATTEMPT : records
  APP ||--o{ INCIDENT : has
  SOURCE { uuid id string name string provider string secret }
  APP { uuid id string name string url bool builtin datetime paused_at datetime next_probe_at int failure_streak }
  ROUTE { uuid source_id uuid app_id bool enabled }
  EVENT { uuid id uuid source_id string external_id bytes raw_body json headers string event_type string email string phone string customer_ref string order_ref string payment_ref bigint amount_minor string currency datetime received_at }
  DELIVERY { uuid id uuid event_id uuid app_id string status int attempt_count datetime next_attempt_at datetime held_at datetime lease_until uuid lease_token }
  ATTEMPT { uuid id uuid delivery_id int attempt_no int status_code int latency_ms string response datetime started_at }
  INCIDENT { uuid id uuid app_id datetime opened_at datetime closed_at int dead_count string slack_status }
```

Unique keys: event on (source\_id, external\_id); delivery on (event\_id, app\_id); route on (source\_id, app\_id); one open incident per app. Index delivery on (status, next\_attempt\_at) and (app\_id, status), and event on received\_at, email, order\_ref and payment\_ref. Attempt numbers keep rising across replays.

The external ID is the Stripe body id, or the provider’s delivery or event ID header for Shopify, GitHub and Razorpay. An event without one is accepted, never deduplicated and flagged, since hashing the body could merge two real events. Check headers, and whether GitHub redelivery reuses its ID, against provider docs.

## 12. UI screens and states

| Screen | Shows | Empty and error states |
| --- | --- | --- |
| Home | Incidents and unreplayed dead deliveries, events with no route, then recent events | “Nothing needs you.” With no events: “Send a sample event.” |
| Event detail | Destinations, attempt timeline, payload, response, replay | Long payloads scroll and collapse; “No route for this event.” |
| Events | Search, filters, bulk select, pagination | “No events match these filters.” |
| Affected | Customers, amounts, replay all | “No undelivered payments or orders.” |
| Apps and sources | Health, ingest URL, secret, and route toggles for each source | “Add your first app.” |
| Simulator | Send events, receiver behaviour, fast retries | Shows the result of each send |

Every screen has a loading skeleton and a retryable error that names what failed. Lists refresh every 3 s. All actions work by keyboard, status never relies on colour alone, and layouts work at 360 px width.

## 13. Non-functional requirements

- **Security:** verify provider signatures; hash the demo password; use secure same-origin cookies with CSRF protection through a Vercel rewrite; rate-limit login and ingest (well above the 100-event test); mask secret headers; block private and metadata addresses and redirects for app URLs, except the two built-in receivers.
- **Retention:** after 30 days delete payloads and response bodies of delivered and dead events, keeping status and attempt metadata. Unfinished deliveries keep their payload.
- **Storage:** response bodies are capped at 4 KB. Warn at 400 MB. If the database cannot write, ingest returns 503, so nothing is accepted that is not saved.
- **Performance:** 100 events in 10 s; lists stay paginated at 10,000 events.
- **Reliability:** API and worker restart automatically; killing the worker mid-send loses nothing.

## 14. Risks and operational limits

| Risk or limit | Response |
| --- | --- |
| Single VM: ingest stops if it fails | Uptime monitor alerts; provider retries; manual redelivery for GitHub |
| 500 MB database on the free plan | Raw payload cap, response cap, retention, warning at 400 MB |
| A crash after the app replies causes a repeat | App deduplicates on X-Event-ID |
| Scope exceeds 10 to 12 hours | Cut bulk filters first, then simplify the circuit breaker; keep R8 |

## 15. Open questions and assumptions

- Assumption: one store and one user; no tenancy.
- Assumption: a 2xx means the app accepted the event, not that the order shipped.
- Assumption: apps tolerate events arriving out of order.
- Open: the exact submission date.

## 16. Test plan and demo script

| Test | Pass condition |
| --- | --- |
| 100 events in 10 s | All recorded once; p95 reply under 1 s |
| Healthy app | First attempt within 5 s |
| Same provider event twice | One event |
| 20-minute outage (fake clock) | Delivered with no clicks |
| Two workers claiming | No delivery claimed twice within a lease |
| Worker killed mid-send | Reclaimed and delivered |
| Old worker replies late | State unchanged |
| Pause, probe, resume, Retry-After | Follow section 6 |
| Retries exhausted | Dead, one incident |
| Slack post fails | Retried, visible in app |
| One app failing | Healthy app unaffected |
| Bad signature, oversized body, private URL | 401, 413, rejected |
| No route | Stored and shown on Home |
| Retention job | Old bodies deleted, unfinished kept |
| Affected totals | Correct, reached within 2 clicks |
| Laptop, phone, keyboard, no instructions | A first-time user completes the main flows |

Demo, under 5 minutes:

1. Send an event and open its history.
2. Set Orders to fail, send 20 payments and show Analytics still receiving.
3. Show the alert and affected customers.
4. With fast retries on, let some go dead. Restore Orders, show held events draining, then replay the dead ones.
5. Explain one decision: save before acknowledging.
