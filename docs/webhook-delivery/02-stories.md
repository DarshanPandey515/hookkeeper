# User stories, use cases, and acceptance criteria

Status: approved with the follow-up simplifications in 03-design.md. Derived from [01-srs.md](01-srs.md). Each story can be implemented and verified as a focused slice, subject to its stated prerequisites. Actor is the store engineer unless a provider or worker is explicitly named.

Acceptance identifiers are stable. Each Given/When/Then criterion maps to an executable test in 04-traceability.md; observed first-use comprehension additionally requires a human trial and is not claimed to be provable by an automated test.

## S1 — Save an authentic notification

As a store engineer, I want to receive provider webhooks durably, so that accepted notifications can be recovered.

Links: FR-1, FR-2, NFR-1, NFR-6.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: A source and its enabled routes exist. Main flow: The provider sends signed raw bytes; signature verification succeeds; one transaction saves the event and deliveries; the gateway acknowledges. Alternate flow: An authentic malformed or unsupported body is stored unchanged and flagged. Exception flow: Invalid signature or oversized body is rejected; failed persistence returns 503. Postconditions: Every 200 refers to a committed event.

- **AC-S1-1:** Given an authentic 2,048-byte body and two routes, when ingest commits, then 200 is sent only after one event and two deliveries exist.
- **AC-S1-2:** Given a database error during delivery creation, when ingest runs, then 503 is returned and neither event nor partial deliveries remain.
- **AC-S1-3:** Given an invalid signature, when ingest runs, then 401 is returned and no event is saved.
- **AC-S1-4:** Given authentic bodies of 262,144 and 262,145 bytes, when ingest runs, then the first is accepted and the second returns 413.
- **AC-S1-5:** Given authentic malformed bytes or an unsupported event, when ingest runs, then 200 is returned after saving the exact bytes and flags.
- **AC-S1-6:** Given the ingest state/event table, when every allowed edge and every other state/event pair is exercised, then allowed paths yield the specified response and invalid paths cannot mutate storage.

## S2 — Recognize duplicate provider notifications

As a store engineer, I want to recognize repeated provider events, so that duplicate requests do not multiply work.

Links: FR-3, NFR-12.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Provider identity extraction is configured. Main flow: Two requests with the same source and external ID converge on one event. Alternate flow: Requests without IDs remain separate and flagged; the same ID at different sources remains separate. Exception flow: Concurrent inserts are resolved through the unique constraint, not an unhandled integrity failure. Postconditions: Only genuine duplicate identities are collapsed.

- **AC-S2-1:** Given two concurrent requests with the same source and external ID, when both finish, then both return 200 and exactly one event and delivery per route exist.
- **AC-S2-2:** Given two authentic requests without external IDs, when both arrive, then two flagged events exist.
- **AC-S2-3:** Given the same external ID on two sources, when ingested, then two events exist.
- **AC-S2-4:** Given the provider fixtures, when identifiers are extracted, then Stripe body id, Razorpay event header, Shopify webhook header, and GitHub delivery header are selected.

## S3 — Deliver independently to each app

As a store engineer, I want to route each event to independent apps, so that one broken app cannot block another.

Links: FR-5, FR-6, FR-9, NFR-2, NFR-4.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Two routes exist and receiver modes are configured. Main flow: The worker claims eligible deliveries fairly and sends original bytes to each app. Alternate flow: One app fails or times out while the other succeeds. Exception flow: Non-2xx and redirects are recorded as failures without following redirects. Postconditions: Each app has its own state; a stable event ID identifies all attempts.

- **AC-S3-1:** Given Orders fails and Analytics responds in 100 ms, when the 100-event 2 KB burst runs, then every Analytics first request begins within five seconds of its event commit.
- **AC-S3-2:** Given responses 200, 204, 299, 300, 400, 429, 500 and a ten-second timeout, when classified, then only the 2xx responses succeed and redirects are never followed.
- **AC-S3-3:** Given an event with multiple attempts and destinations, when requests are sent, then each body is byte-identical and X-Event-ID remains stable.
- **AC-S3-4:** Given all capacity is occupied, when a request finishes before the next discovery poll, then its free slot is immediately refilled without advancing that poll clock.
- **AC-S3-5:** Given two workers and many apps, when claiming concurrently, then active claims never exceed five per app or 50 total and every eligible app advances.
- **AC-S3-6:** Given the delivery state/event table, when every allowed edge and invalid pair is exercised with its guards, then state fields and lease invariants remain valid.

## S4 — Retry temporary failures

As a store engineer, I want to retry without manual intervention, so that temporary downtime does not require recovery clicks.

Links: FR-7, NFR-3.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: A delivery fails and the app has not paused. Main flow: Schedule retries using the configured delay and bounded jitter. Alternate flow: 429 or 503 supplies Retry-After; six failures exhaust the budget. Exception flow: Invalid Retry-After falls back to the ordinary schedule. Postconditions: A recovered app eventually receives its queued event.

- **AC-S4-1:** Given midpoint jitter and a lone app outage ending at minute 20, when the clock advances, then failed sends occur at minutes 0, 1, and 6 and successful recovery occurs around minute 36 without user input.
- **AC-S4-2:** Given failures one through six, when retry times are calculated, then delays match 60, 300, 1800, 7200 and 21600 seconds within 20 percent and the sixth failure is dead.
- **AC-S4-3:** Given 429 or 503 with seconds or HTTP-date Retry-After, when scheduling, then the effective delay honors that value up to six hours, including failed probes; invalid values use the default.

## S5 — Recover a crashed worker

As a store engineer, I want to reclaim abandoned delivery work, so that worker restarts do not lose accepted notifications.

Links: FR-8, NFR-3, NFR-4, NFR-10.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Durable pending work exists. Main flow: A worker obtains a lease and sends; if it disappears, another worker reclaims after expiry. Alternate flow: The old destination result arrives after a replacement claim. Exception flow: A missing or mismatched lease token cannot change the delivery. Postconditions: The replacement worker owns the current result.

- **AC-S5-1:** Given two workers race for one delivery, when claims commit, then only one valid lease exists.
- **AC-S5-2:** Given a worker is killed during send, when its 30-second lease expires, then another worker reclaims and delivers the event.
- **AC-S5-3:** Given an old worker result and a replacement lease, when the old result is submitted, then delivery, attempt outcome, app streak, and incidents remain unchanged.
- **AC-S5-4:** Given restartable service definitions, when API or worker exits unexpectedly, then its service manager restarts it.

## S6 — Pause and probe a failing app

As a store engineer, I want to hold work while an app is failing, so that recovery is controlled and visible.

Links: FR-10, FR-11, FR-12.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: An app has waiting deliveries. Main flow: Five consecutive failures pause the app; probes send the oldest held item. Alternate flow: A probe succeeds and releases held work; a sixth failure makes the probe dead. Exception flow: Held work expires after its allowed holding duration. Postconditions: The app resumes automatically or its unfinished work becomes visible as dead.

- **AC-S6-1:** Given five consecutive app failures, when the fifth is recorded, then the app pauses, waiting deliveries become held, and new deliveries start held.
- **AC-S6-2:** Given a paused app, when a probe becomes due, then exactly one oldest held delivery is sent and its attempt counts.
- **AC-S6-3:** Given a successful probe, when its result commits, then the app resumes and remaining held deliveries become pending.
- **AC-S6-4:** Given a failed probe, when recorded, then it remains held below six failures and becomes dead on its sixth failure.
- **AC-S6-5:** Given continuous holding, when 24 hours passes, then held deliveries become dead without resetting their holding age on each probe.
- **AC-S6-6:** Given the app state/event table and concurrent result orders, when every transition is walked, then only the current valid result can pause, probe or resume the app.

## S7 — See one incident per app

As a store engineer, I want to see an aggregated outage incident, so that repeated failures do not create alert noise.

Links: FR-13, FR-14.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: An app can produce failures and successes. Main flow: Open once on pause or dead work; update counts; close on an unpaused success. Alternate flow: Dead deliveries remain after incident closure. Exception flow: Concurrent opening triggers still create only one open incident. Postconditions: The incident reflects one app outage and retained dead work remains actionable.

- **AC-S7-1:** Given pause and dead transitions race, when both commit, then only one incident is open and its counts reflect unique affected deliveries.
- **AC-S7-2:** Given an open incident and an unpaused successful delivery, when committed, then the incident closes and unreplayed dead deliveries remain on Home.
- **AC-S7-3:** Given further failures during an open incident, when recorded, then its counts update without another opening notification.
- **AC-S7-4:** Given quiet, open and closed incident states, when every transition and invalid event is exercised, then one-open-incident and unique dead-count invariants hold.

## S8 — Notify through Slack

As a store engineer, I want to receive incident opening and recovery messages, so that failures reach me outside the dashboard.

Links: FR-15.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: A Slack incoming webhook is configured. Main flow: Persist one notification per incident transition; dispatch independently of delivery workers. Alternate flow: A failed post is retried three times and shown in-app. Exception flow: An acknowledgement lost after Slack acceptance may produce a duplicate remote message; the application still owns one durable notification record. Postconditions: Notification status survives process restarts.

- **AC-S8-1:** Given an incident opens and closes, when dispatch succeeds, then exactly one application notification record and one successful HTTP post exist per transition.
- **AC-S8-2:** Given Slack repeatedly fails, when all retry times pass, then four total posts have occurred and failure remains visible in-app.
- **AC-S8-3:** Given a dispatcher restarts with pending notifications, when it resumes, then unsent work is retried without creating duplicate transition records.
- **AC-S8-4:** Given the notification state/event table, when every transition including expired and stale leases is exercised, then dispatch never exceeds its four-attempt budget.

## S9 — Inspect event history

As a store engineer, I want to inspect a notification and each attempt, so that I can diagnose why delivery failed.

Links: FR-16.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: An event has destinations and attempt records. Main flow: Load the original payload and masked headers alongside each destination timeline. Alternate flow: Binary or malformed bodies display in a safe raw representation; expired bodies show their expired state. Exception flow: Unknown event IDs return the standard not-found error. Postconditions: The record explains every recorded send without exposing secrets.

- **AC-S9-1:** Given long response bodies and secret headers, when details load, then responses are capped at 4,096 bytes, truncation is marked, and secrets are masked.
- **AC-S9-2:** Given a replayed delivery, when its history loads, then old attempts remain and attempt numbers continue increasing.
- **AC-S9-3:** Given an expired or non-UTF-8 payload, when details load, then metadata remains and payload encoding or expiry is explicit.

## S10 — Replay selected deliveries

As a store engineer, I want to replay selected failed destinations, so that I can recover work without duplicating healthy destinations.

Links: FR-17, FR-18, FR-19.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Dead or delivered deliveries exist. Main flow: Count selection; confirm delivered items; queue eligible items with retained identity and history. Alternate flow: Queued statuses are skipped; paused apps hold replayed work; bulk reports expired bodies. Exception flow: A single expired target returns 410 payload_expired; unconfirmed delivered replay returns a validation error. Postconditions: Only intended destinations are queued.

- **AC-S10-1:** Given one dead destination and one healthy destination, when the dead delivery is replayed, then only that delivery is reset and its retry count becomes zero.
- **AC-S10-2:** Given pending, sending, retrying, and held items, when bulk replay runs, then all are reported skipped and remain unchanged.
- **AC-S10-3:** Given a delivered target, when confirmation is absent then replay is rejected, and when confirmed then outgoing replay carries X-Replay true without claiming the app reprocesses it.
- **AC-S10-4:** Given one expired target, when single replay runs, then 410 payload_expired is returned; given bulk mixed targets, then expired IDs are skipped with that reason.
- **AC-S10-5:** Given 500 eligible replay targets and a paused app, when accepted, then paused work is held, histories remain, and sends never exceed five per second per app.
- **AC-S10-6:** Given a preview followed by newly matching events or a network retry, when submission repeats with its idempotency key, then changed counts require confirmation and repeated delivery keys or generations cannot duplicate the command.

## S11 — Send saved events to a newly connected app

As a store engineer, I want to create missing deliveries for historical events, so that a new app can receive earlier notifications.

Links: FR-4, FR-37.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Saved bodies and current enabled routes exist. Main flow: Select saved events and enabled destinations; preview; create only missing pairs. Alternate flow: An event previously had no route, or another destination already received it. Exception flow: Expired items are unavailable and disabled or unrelated routes fail validation. Postconditions: New work is queued without resending existing pairs.

- **AC-S11-1:** Given an event ingested without routes, when initially saved then it is flagged and shown on Home, and when a new route is enabled and historical delivery creation runs then one delivery exists and the no-route condition clears.
- **AC-S11-2:** Given an old event and a newly connected app, when backfill is requested twice, then the new app has one delivery and existing app deliveries are untouched.
- **AC-S11-3:** Given expired, disabled-route, and paused-app selections, when validated, then expiry is reported, invalid routes are rejected, and eligible paused work starts held.

## S12 — See affected customers

As a store engineer, I want to group undelivered work by customer, so that I can identify who needs attention.

Links: FR-20, FR-21.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Supported and unsupported event payloads exist. Main flow: Select retrying, held, and dead work and select one normalized customer grouping key. Alternate flow: A selected email or phone key groups equal records across providers; source-scoped order identity handles fallback without transitive links. Exception flow: Unreadable payloads cannot be grouped and are counted separately. Postconditions: Affected customers are grouped without treating delivery duplicates as customers.

- **AC-S12-1:** Given all six delivery statuses, when impact loads, then only events with retrying, held, or dead work are included.
- **AC-S12-2:** Given mixed-case spaced emails and equivalent international phone numbers across providers, when grouped, then matching identities merge; email-bearing records never bridge distinct groups through a shared phone.
- **AC-S12-3:** Given identical order IDs on different sources and customer IDs on different providers, when no email or phone exists, then unrelated customers remain separate.
- **AC-S12-4:** Given GitHub or malformed supported payloads, when impact loads, then unreadable events are counted as ungrouped without discarding them.

## S13 — See undelivered amounts

As a store engineer, I want to see payment and order totals by currency, so that I understand the financial exposure.

Links: FR-22.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Supported payment and order events have undelivered work. Main flow: Extract provider fields and count each provider/payment identity once. Alternate flow: The same payment appears in two sources or many app deliveries. Exception flow: Invalid amounts remain ungrouped for amount reporting; refunds are ignored. Postconditions: Payment risk and order value are separate, currency-safe totals.

- **AC-S13-1:** Given the same provider payment ID in two sources and two failed apps, when totals load, then it contributes once.
- **AC-S13-2:** Given identical payment ID strings from different providers, when totaled, then each provider contributes its own payment.
- **AC-S13-3:** Given USD and INR payments, Shopify decimal orders, and refunds, when totaled, then currencies stay separate, order value is separate, refunds are ignored, and wording says undelivered.
- **AC-S13-4:** Given official provider-shaped fixtures, when parsed, then expected IDs, customer data, amount and currency are extracted without floating-point rounding.

## S14 — Find a customer complaint

As a store engineer, I want to search events and filters, so that I can locate the relevant notification.

Links: FR-23, NFR-5.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: An event history of up to 10,000 records exists. Main flow: Search by customer or reference and apply requested filters with cursor pagination. Alternate flow: No records match and the empty state is shown. Exception flow: Invalid cursor, date range, status, or app returns a field-specific error. Postconditions: Results are stable, paginated, and restricted to the query.

- **AC-S14-1:** Given email, phone, order ID, or payment ID searches and supported filters, when queried, then only matching records appear.
- **AC-S14-2:** Given 10,000 events with equal timestamps, when all pages are traversed, then each expected event appears once using timestamp and ID ordering.
- **AC-S14-3:** Given invalid cursors or dates, when queried, then 422 names the field; given no matches, then an empty result is returned.

## S15 — Configure connections

As a store engineer, I want to manage sources, apps and routes, so that I can connect my providers and destinations.

Links: FR-24, NFR-12.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: The demo user is authenticated. Main flow: Create a source with its actual provider signing secret, add a destination, and enable a route. Alternate flow: Toggle a route or update a destination; existing event/app deliveries keep their identity. Exception flow: Missing fields, duplicate routes, invalid providers or invalid addresses return validation errors. Postconditions: Future events use the updated setup.

- **AC-S15-1:** Given valid setup inputs, when created and listed, then source URLs, masked or explicitly revealed secrets, app health and route toggles are available.
- **AC-S15-2:** Given a duplicate source/app route or invalid setup field, when submitted, then the database rejects duplicates and the API returns a field-specific error.
- **AC-S15-3:** Given a route change and existing events, when the change commits, then only subsequent ingest follows the new route set unless explicit historical delivery creation is requested.

## S16 — Protect outbound destinations

As a store engineer, I want to reject unsafe app addresses, so that the gateway cannot be used to access internal services.

Links: FR-25, NFR-6.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: An app address is submitted or resolved for delivery. Main flow: Validate scheme, address and resolved IPs; connect only to approved public endpoints. Alternate flow: Only built-in receiver IDs resolve through the internal receiver mechanism. Exception flow: Private, metadata, loopback, mixed DNS answers, redirects and rebinding are rejected. Postconditions: The configured URL cannot bypass destination protection.

- **AC-S16-1:** Given private, loopback, link-local, metadata, IPv4-mapped IPv6 or mixed public/private DNS answers, when saved or dispatched, then the destination is rejected.
- **AC-S16-2:** Given a hostname changes resolution after validation, when a send starts, then only the currently validated pinned public address is used.
- **AC-S16-3:** Given a user-crafted built-in flag or redirect to an internal host, when requested, then the exception is denied and redirects are never followed.

## S17 — Generate real-path sample traffic

As a store engineer, I want to send one sample or a burst, so that I can test without a provider account.

Links: FR-26.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Seeded simulator sources exist and the demo user is authenticated. Main flow: Choose provider and count; generate fictional signed requests and submit through ingest. Alternate flow: A burst contains 100 unique events and reports each result. Exception flow: Invalid count/provider is rejected; per-send failure is retained in the result. Postconditions: Sample events are indistinguishable from real-path work except their demo marker.

- **AC-S17-1:** Given each supported provider and count one or 100, when sending, then fictional signed requests pass real ingest and worker processing and every result is reported.
- **AC-S17-2:** Given invalid sample count or a database error during a burst, when sent, then invalid input returns 422 and burst outcomes show the affected failures without false success.

## S18 — Change receiver behavior

As a store engineer, I want to switch simulator receivers between success failure and slow, so that I can demonstrate failures and recovery.

Links: FR-27, FR-28.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Orders and Analytics built-in apps exist. Main flow: Change a receiver mode; its next started request observes that configuration. Alternate flow: Enable fast mode with visible timing information. Exception flow: Slow responses beyond the real ten-second timeout fail; invalid modes and delays return validation errors. Postconditions: The simulator demonstrates actual state changes without bypassing scheduling.

- **AC-S18-1:** Given a receiver mode change, when its next attempt starts, then success, selected 500/503, or selected 1–30 second delay is used.
- **AC-S18-2:** Given fast mode, when durations are read, then only retry, probe and held expiry are divided by 360.
- **AC-S18-3:** Given an unprobed held event in fast mode, when the clock reaches 120 seconds then it remains held, and at 240 seconds then it becomes dead.
- **AC-S18-4:** Given a continuously failing probed event in fast mode, when six failures occur, then it can become dead under two minutes without asserting that timing for all held events.

## S19 — Sign in safely

As a store engineer, I want to use the demo account, so that my management actions are protected.

Links: FR-29, NFR-6.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: A configured password hash exists. Main flow: Obtain a CSRF token; submit valid credentials; establish a secure same-origin session. Alternate flow: Invalid credentials or expired session leave the user signed out. Exception flow: Rate limits and missing CSRF reject unsafe requests. Postconditions: Authenticated actions are protected while provider ingest uses signatures.

- **AC-S19-1:** Given valid credentials, when login completes through the rewrite, then a Secure HttpOnly SameSite session cookie is issued and only a hash is stored.
- **AC-S19-2:** Given invalid credentials, no session, or missing CSRF, when protected actions run, then 401 or 403 is returned without state mutation.
- **AC-S19-3:** Given repeated login or ingest requests above their configured budgets, when limits are exceeded, then 429 is returned while the valid 100-in-ten-seconds workload is admitted.
- **AC-S19-4:** Given session, login and logout states, when every permitted and rejected transition is exercised, then protected mutations require a valid session and CSRF.

## S20 — Reset demo activity

As a store engineer, I want to restore the demo dataset, so that I can repeat the demonstration.

Links: FR-30.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: The user is authenticated and confirms reset. Main flow: Stop accepting new demo mutations during the reset transaction, clear activity, and restore sample configuration. Alternate flow: An old worker result arrives after reset and is ignored. Exception flow: A concurrent send waits or receives a retryable conflict; reset failure rolls back. Postconditions: Seeded sources, routes and receivers are restored without stale side effects.

- **AC-S20-1:** Given demo activity and confirmed reset, when reset commits, then events, attempts, incidents and notifications are cleared and sample setup is restored.
- **AC-S20-2:** Given reset races with ingestion or a worker result, when operations finish, then no stale result recreates cleared activity and failed reset leaves the prior dataset intact.
- **AC-S20-3:** Given simulator send, results, reset and failure states, when every transition and invalid event is walked, then reset cannot interleave stale data into the new generation.

## S21 — See what needs attention

As a store engineer, I want to see prioritized Home information, so that I can act on the most important failures first.

Links: FR-31.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Home has loaded its API result. Main flow: Show incidents, dead work, unrouted events, then recent history. Alternate flow: An empty system suggests sending a sample; a quiet system says nothing needs attention. Exception flow: Fetch failure shows an actionable retry state. Postconditions: Attention-worthy work is visible without opening each event.

- **AC-S21-1:** Given mixed incidents, dead deliveries, unrouted and recent events, when Home renders, then sections appear in the required priority and closed incidents do not hide dead work.
- **AC-S21-2:** Given no events then Home suggests a sample, and given events with nothing actionable then Home says Nothing needs you.

## S22 — Use all screens on phone and keyboard

As a store engineer, I want to navigate and operate all required screens, so that I can recover failures from any supported device.

Links: FR-32, NFR-8, NFR-9.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: The deployed application is reachable with seeded test data. Main flow: Navigate setup, Home, Events, Event detail, Affected and Simulator using keyboard and mobile layouts. Alternate flow: Lists refresh every three seconds; long payloads collapse and scroll; empty states guide the user. Exception flow: Each failed load names the operation and offers retry. Postconditions: Main recovery actions work without relying on color or instructions.

- **AC-S22-1:** Given any required screen, when loading, empty, or failing, then the specified skeleton, empty message, or named retryable error appears.
- **AC-S22-2:** Given a changed list result, when three seconds pass, then the screen refreshes using its data-fetching owner without product useEffect or timer hacks.
- **AC-S22-3:** Given a 360 px viewport and keyboard-only navigation, when main flows run, then every action is reachable, statuses have text, and impact is at most two clicks away.
- **AC-S22-4:** Given long and malformed payloads, when detail is opened, then safe payload rendering can scroll and collapse without executing content.
- **AC-S22-5:** Given loading, ready, empty, refreshing, stale and failed screens, when every query transition is exercised, then stale data and retry ownership remain explicit without boolean state combinations.

## S23 — Expire old bodies safely

As a store engineer, I want to retain history while removing eligible old bodies, so that storage is bounded without breaking unfinished work.

Links: FR-33, NFR-7.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Events have a mixture of terminal and unfinished destinations. Main flow: Track when every destination becomes terminal and remove bodies after 30 complete days. Alternate flow: Replay or adding a historical delivery cancels the deadline; terminal completion restarts it. Exception flow: Expired bodies cannot be replayed; a database failure rolls back cleanup. Postconditions: Metadata remains and unfinished work keeps original bytes.

- **AC-S23-1:** Given one terminal and one unfinished destination, when 30 days pass, then event and attempt bodies remain.
- **AC-S23-2:** Given every delivery becomes terminal at time T, when cleanup runs before T plus 30 days then bodies remain, and at that boundary then event and response bodies are deleted while metadata remains.
- **AC-S23-3:** Given replay or historical work begins before expiry, when cleanup runs, then the old deadline cannot delete bytes; later terminal completion starts a fresh 30-day clock.
- **AC-S23-4:** Given an unrouted event, when cleanup runs, then its body remains available for historical delivery creation.

## S24 — See storage and service health

As a store engineer, I want to know whether the gateway needs operational attention, so that I can react before storage or worker failures cause disruption.

Links: FR-34, FR-35, NFR-7, NFR-10.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Database and worker health can be observed. Main flow: Read worker heartbeat and database reachability; expose storage warning on Home. Alternate flow: A free external monitor observes /health through the public origin. Exception flow: Database failure or heartbeat over 60 seconds yields unhealthy; unwritable ingest returns 503. Postconditions: Operational failure is machine-detectable and user-visible.

- **AC-S24-1:** Given database reachability and heartbeat age 60 seconds then health is healthy, and given unreachable database or age above 60 seconds then health returns 503.
- **AC-S24-2:** Given database size below and at 400,000,000 bytes, when storage is measured, then only the latter raises a warning on Home.
- **AC-S24-3:** Given an unwritable database, when ingest runs, then 503 is returned and no accepted-success result is emitted.

## S25 — Deploy the specified architecture

As a store engineer, I want to run the documented service components, so that the product can be operated with the existing accounts.

Links: FR-36, NFR-11.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Deployment credentials are configured outside version control. Main flow: Deploy Vercel frontend and rewrite, VM API and worker services, and Supabase migrations. Alternate flow: The gateway is unavailable and provider retries or GitHub manual redelivery are needed. Exception flow: Health checks prevent an unhealthy rollout from being treated as successful. Postconditions: The deployment and recovery runbook reflect actual behavior.

- **AC-S25-1:** Given deployment manifests, when contract checks run, then Vercel, async Django API and worker on one VM, Supabase, restart behavior and health configuration are present without Redis, Celery or WebSockets.
- **AC-S25-2:** Given ARCHITECTURE.md and an outage exercise, when the recovery steps are followed, then single-VM limits and GitHub manual redelivery are explicit and accepted-event recovery remains intact.
- **AC-S25-3:** Given dependency and route inventories, when scope checks run, then no tenancy, billing, role management or transform subsystem is introduced.

## S26 — Verify the acceptance demonstration

As a store engineer, I want to repeat a short reliability demonstration, so that I can prove the main product promises.

Links: NFR-1, NFR-2, NFR-3, NFR-13.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: Seeded data and test receivers are ready; fake clocks are available for long failures. Main flow: Measure burst durability and latency, demonstrate independent failure, impact, recovery, and replay. Alternate flow: Fast mode shows one probed dead event and accurately explains four-minute expiry of unprobed held work. Exception flow: A missing required behavior or exceeding a latency target fails acceptance. Postconditions: A recorded run demonstrates the required flow in under five minutes.

- **AC-S26-1:** Given 100 unique 2,048-byte events over ten seconds and a 100 ms receiver, when measured, then all are saved once, p95 acknowledgement is below one second, and every healthy first attempt begins within five seconds of commit.
- **AC-S26-2:** Given the five-step demonstration, when it runs, then history, healthy-app isolation, alerts, impact, held recovery and dead replay are shown in under five minutes with accurate timing claims.

## S27 — Review recovery before submission

As a store engineer, I want to follow an explicit preview and confirmation flow, so that I can recover the intended work without accidental repeats.

Links: FR-17, FR-18, FR-19, FR-37.

**Use case.** Actor: store engineer, with provider and worker participation where applicable. Preconditions: A delivery or historical event selection exists. Main flow: Count the current selection, confirm delivered items, submit, and show queued and skipped outcomes. Alternate flow: Cancel confirmation or choose a different selection after expiry. Exception flow: Invalid state events, changed counts or submission errors cannot silently submit another selection. Postconditions: Only an explicitly reviewed recovery operation can be submitted.

- **AC-S27-1:** Given the recovery state/event table, when every edge and invalid pair is exercised, then choosing, preview, confirmation, submitting, complete, expired and failed states match the design and invalid transitions produce no command.
- **AC-S27-2:** Given confirmation is canceled or a count changes, when the user acts, then no replay request is emitted until an eligible count is reviewed again.

## Non-trivial use-case flows

### Receive, deliver, and recover

```mermaid
sequenceDiagram
  participant Provider
  participant Gateway
  participant Database
  participant Worker
  participant App
  Provider->>Gateway: Signed raw bytes
  Gateway->>Gateway: Verify before parsing
  Gateway->>Database: Commit event and destination work
  Database-->>Gateway: Commit succeeds
  Gateway-->>Provider: 200
  Worker->>Database: Claim due work with lease
  Worker->>App: Original bytes and stable event ID
  alt App accepts
    App-->>Worker: 2xx
    Worker->>Database: Record delivered with current lease
  else App fails
    App-->>Worker: Failure or timeout
    Worker->>Database: Record retry, pause, or dead transition
    Worker->>Worker: Refill freed capacity immediately
    Worker->>App: Due retry or paused-app probe
  end
```

### Explicit replay and historical delivery creation

```mermaid
flowchart TD
  Select[Select saved events or deliveries] --> Preview[Preview current eligibility and count]
  Preview --> Confirm{Delivered replay needs confirmation?}
  Confirm -->|Yes| Consent[Confirm repeat delivery]
  Confirm -->|No| Validate[Validate current records under lock]
  Consent --> Validate
  Validate --> Expired{Body expired?}
  Expired -->|Single target| Gone[410 payload_expired]
  Expired -->|Bulk target| Skip[Report skipped item]
  Expired -->|No| Action{Recovery action}
  Action -->|Replay| Requeue[Reset retry budget, preserve history]
  Action -->|Historical fan-out| Missing[Create only missing event/app pairs]
  Requeue --> Paused{App paused?}
  Missing --> Paused
  Paused -->|Yes| Held[Hold work]
  Paused -->|No| Pending[Queue work]
```

### Incident notifications

```mermaid
sequenceDiagram
  participant Worker
  participant Database
  participant Dispatcher
  participant Slack
  Worker->>Database: Commit app failure and incident opening
  Note over Database: One notification record per transition
  Dispatcher->>Database: Claim due notification
  Dispatcher->>Slack: Post opening message
  alt Acknowledged
    Slack-->>Dispatcher: Success
    Dispatcher->>Database: Mark sent
  else Failed or uncertain
    Dispatcher->>Database: Schedule one of three retries
  end
  Worker->>Database: Commit unpaused success and incident closure
  Dispatcher->>Slack: Post recovery message from durable record
```

## Human usability evidence

In addition to automated AC-S22-1 through AC-S22-4, observe a first-time user on phone and laptop completing setup, investigation, and replay without instructions. Record actual outcomes and friction. A passing browser test does not substitute for that observation.
