# BRD: Reliable webhook delivery for Riya

Dec 27, 2026 · @Darshan Pandey

Build a gateway that saves every webhook before acknowledging it, delivers it to each app, and tells Riya when it needs her.

## Problem

Riya’s server was down for 20 minutes. A customer paid, but the order never arrived. She can’t tell which events she missed, who is affected or how to get them back.

## User and success

Riya is one of three engineers at a small online store. The build succeeds when:

| Measure | Target |
| --- | --- |
| Accepted events that are recorded | 100%, including 100 sent within 10 seconds |
| Short outage | Recovers with no action from Riya |
| Failing app’s effect on a healthy app | Healthy app keeps receiving on time |
| Affected customers after an outage | Visible on one screen |
| First use on laptop and phone | Works without instructions |

## Requirements

| ID | Requirement | Done when |
| --- | --- | --- |
| R1 | Lose no accepted event | The event is committed before the 2xx reply |
| R2 | Recover from short outages | Retries deliver it without a click |
| R3 | Say when Riya is needed | An in-app and Slack alert fires when retries run out or an app is paused, and again when it recovers |
| R4 | Show each event’s history | Payload, destination, every attempt and response are visible |
| R5 | Recover missed events | Replay works for one or hundreds |
| R6 | Fan out safely | Each app has its own status, retries and limits |
| R7 | Try it without a server | Sample events plus a receiver set to succeed, fail or respond slowly |
| R8 | Show who is affected (our addition) | Failed payments and orders grouped by customer, with the amount at risk |

R8 comes from Riya’s own gap: she doesn’t know how many customers are affected. It reads Razorpay, Stripe and Shopify payloads only. GitHub and other events stay ungrouped.

## Delivery rules

Delivery is at least once, so each receiving app must ignore an event ID it has already processed.

- A delivery moves from pending to sending, then to delivered, retrying or dead. While an app is paused after 5 failures, its deliveries are held.
- Retry delays are 1 min, 5 min, 30 min, 2 h and 6 h, with jitter. After the last failure it is marked dead.
- A worker that crashes mid-send loses its lease, and the delivery is picked up again.
- Repeat events from a provider are stored once.
- Payloads are capped at 256 KB and history is kept for 30 days.

## Scope

| In | Out |
| --- | --- |
| Ingest, retries, history, replay, fan-out | Billing, teams, roles |
| Simulator and demo login | Marketing site |
| Alerts and the affected-customer view | Custom payload mapping builder |
| Laptop, phone and keyboard use | Celery, Redis, live WebSocket updates |

## Constraints and risks

The build has 5 days and about 10 to 12 hours. It runs as React and TypeScript on Vercel, async Django on one GCP VM and Postgres on Supabase.

| Risk | Response |
| --- | --- |
| The single VM goes down, so ingest stops | Rely on provider retries and state the limit in ARCHITECTURE.md |
| GitHub does not retry on its own | Tell Riya to redeliver from GitHub after a gateway outage |
| UI work runs long | Cut bulk filters, then simplify the app pause (circuit breaker) |
| Database pauses or fills during review | Check the Supabase dashboard and keep payloads capped |

## Decisions and assumptions

- Decision: alerts appear in the app and in one Slack channel. Email is out.
- Decision: payloads and attempts are kept for 30 days.
- Assumption: the deadline is 5 days from receipt. Confirm the exact date.

Product behaviour, screens, API and tests are specified in the PRD.
