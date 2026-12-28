# Webhook delivery technical design

Status: proposed for the combined approval gate. Derived from [02-stories.md](02-stories.md); coverage is in [04-traceability.md](04-traceability.md). No implementation is authorized until approval. Engineering choices below are submitted as design decisions, not additional business scope.

## 1. Decisions and operating limits

Use React with strict TypeScript on Vercel, an async Django service and a separate asynchronous worker process on one GCP VM, and Supabase Postgres. Postgres is both the durable event store and work queue. Redis, Celery, WebSockets, ordered delivery, tenancy and billing are excluded.

Keep the specified retry delays. With midpoint jitter and negligible request duration, a lone event fails at minutes 0, 1 and 6, then retries at minute 36. If the app recovers at minute 20, delivery waits about sixteen more minutes. With jitter and network duration the times vary. Recovery without clicks is promised; detection at the moment of recovery is not. Do not add a fifteen-minute retry.

The one-second worker poll discovers new or newly due work. It is not a throughput throttle. Completion of any request wakes scheduling immediately and the worker claims replacement work while capacity exists. Five slots at a 100 ms receiver can drain approximately 50 requests per second before database and network overhead. The acceptance benchmark must prove the actual five-second target for every event, not infer it from this estimate.

Fast mode scales retry, probe and held-expiry durations only. Unprobed held work expires after 240 seconds. A repeatedly probed item may become dead in under two minutes; the product must not claim that every held event does.

The brief still states five days and 10–12 hours. Preserve scope and record actual effort; do not silently weaken requirements to fit that estimate. Exact submission date does not block engineering.

## 2. Folder structure and public interfaces

```text
backend/
  configuration/
    settings.py
    routes.py
    asynchronous_gateway.py
  core/
    database/
    clock/
    http_contracts/
  features/
    connections/
      __init__.py
      models/
      services/
      selectors/
      schemas/
      views/
      state/
      tests/
    webhook_ingest/
      __init__.py
      providers/
      services/
      schemas/
      views/
      state/
      tests/
    delivery/
      __init__.py
      models/
      services/
      selectors/
      transport/
      state/
      worker/
      tests/
    incidents/
      __init__.py
      models/
      services/
      selectors/
      state/
      notifications/
      tests/
    recovery/
      __init__.py
      services/
      schemas/
      views/
      state/
      tests/
    event_history/
      __init__.py
      selectors/
      schemas/
      views/
      tests/
    customer_impact/
      __init__.py
      providers/
      services/
      selectors/
      schemas/
      views/
      tests/
    demo_access/
      __init__.py
      services/
      schemas/
      views/
      state/
      tests/
    simulator/
      __init__.py
      models/
      services/
      schemas/
      views/
      state/
      tests/
    retention/
      __init__.py
      services/
      tests/
    operations/
      __init__.py
      models/
      selectors/
      services/
      views/
      tests/
frontend/
  src/
    application/
    features/
      connections/
      attention/
      event_history/
      customer_impact/
      recovery/
      simulator/
      demo_access/
    shared/
      hooks/
      http/
      components/
  tests/
    main-flows.spec.ts
acceptance/
  tests/
deployment/
  services/
  tests/
tooling/
  policies/
  tests/
```

Each frontend feature has index.ts and only the needed api/, components/, hooks/, state/, types/, and tests/ folders. Each machine lives in its feature's state/. Create folders when they have real code, not as empty placeholders. Each Python feature exposes typed commands, read-only queries and types through __init__.py. Cross-feature code imports that public interface only. Models, internal selectors and transport implementations are not public exports.

| Feature | Public interface | Allowed feature dependencies |
| --- | --- | --- |
| connections | getSourceForIngest, getEnabledDestinations, validateDestination, createSource, createApp, changeRoute | None |
| webhook_ingest | acceptProviderEvent, getStoredEvent, queryStoredEvents, updateEventCompletion, expireEventBodies | connections, delivery |
| delivery | createMissingDeliveries, claimAvailableDeliveries, finishAttempt, queueReplay, getDeliveryHistory, getUndeliveredEvents, appDeliveryHealth, coordinateRecovery | connections |
| incidents | applyAppTransition, getAttention, claimNotification, finishNotification | delivery, webhook_ingest through read-only queries |
| recovery | previewRecovery, replayDeliveries, createHistoricalDeliveries | connections, webhook_ingest, delivery |
| event_history | searchEvents, getEventDetail | webhook_ingest, delivery |
| customer_impact | extractImpactFields, getAffectedCustomers | webhook_ingest, delivery, connections |
| demo_access | authenticateDemoUser, requireDemoSession | None |
| simulator | sendSamples, changeReceiver, readReceiverMode, resetDemo | connections, webhook_ingest, delivery, incidents |
| retention | expireEligibleBodies | webhook_ingest, delivery |
| operations | getHealth, getStorageWarning, recordWorkerHeartbeat | None |

Names in this table describe public operations; Python implementations use full snake_case equivalents. Application composition injects customer_impact.extractImpactFields into ingest, incidents.applyAppTransition and webhook_ingest.updateEventCompletion into result handling, and simulator.readReceiverMode into built-in transport. Features do not import the composition root. This avoids dependency cycles and prevents delivery from importing ingest or simulator internals. The import policy checks both static edges and string-based dynamic imports. Django foreign-key references use model labels; they do not grant access to a sibling feature's Python internals.

The backend core contains only infrastructure consumed by at least two features: transaction coordination, injected clocks, and HTTP envelopes. Frontend shared modules need at least two actual feature consumers; otherwise they stay in their owner feature. The policy counts transitive reachability through public exports so a shared utility cannot hide a single consumer behind an index file.

## 3. Persistence and transaction rules

```mermaid
erDiagram
  SOURCE ||--o{ ROUTE : connects
  APP ||--o{ ROUTE : receives_from
  SOURCE ||--o{ EVENT : receives
  EVENT ||--o{ DELIVERY : fans_out
  APP ||--o{ DELIVERY : receives
  DELIVERY ||--o{ ATTEMPT : records
  APP ||--o{ INCIDENT : experiences
  INCIDENT ||--o{ NOTIFICATION : announces
  INCIDENT ||--o{ INCIDENT_DEAD_DELIVERY : counts_once
  DELIVERY ||--o{ INCIDENT_DEAD_DELIVERY : contributes
  APP ||--o| RECEIVER_MODE : simulates
  RECOVERY_PREVIEW ||--o| RECOVERY_RESULT : submits
  SOURCE {
    uuid id PK
    string name
    string provider
    string signing_secret
    bool demo
  }
  APP {
    uuid id PK
    string name
    string destination_url
    string builtin_receiver
    string operating_state
    int failure_streak
    datetime paused_at
    datetime next_probe_at
    datetime probe_scheduled_at
    datetime next_recovery_send_at
  }
  ROUTE {
    uuid id PK
    uuid source_id FK
    uuid app_id FK
    bool enabled
  }
  EVENT {
    uuid id PK
    uuid source_id FK
    string external_id
    bytes raw_body
    string content_type
    json masked_headers
    string event_type
    array flags
    string email
    string phone
    string customer_reference
    string order_reference
    string payment_reference
    bigint amount_minor
    string currency
    datetime received_at
    datetime all_terminal_at
    datetime bodies_expired_at
  }
  DELIVERY {
    uuid id PK
    uuid event_id FK
    uuid app_id FK
    string status
    int retry_failures
    int last_attempt_number
    int generation
    bool replay_marker
    datetime next_attempt_at
    datetime retry_scheduled_at
    datetime held_since
    datetime terminal_at
    datetime lease_until
    uuid lease_token
  }
  ATTEMPT {
    uuid id PK
    uuid delivery_id FK
    int attempt_number
    int generation
    uuid lease_token
    string outcome
    int status_code
    int latency_milliseconds
    bytes response_body
    bool response_truncated
    string failure_code
    datetime started_at
    datetime finished_at
  }
  INCIDENT {
    uuid id PK
    uuid app_id FK
    datetime opened_at
    datetime closed_at
    int dead_count
    int affected_delivery_count
  }
  INCIDENT_DEAD_DELIVERY {
    uuid incident_id FK
    uuid delivery_id FK
    datetime first_dead_at
  }
  NOTIFICATION {
    uuid id PK
    uuid incident_id FK
    string transition
    string state
    int send_count
    datetime next_attempt_at
    uuid lease_token
    datetime lease_until
  }
  RECEIVER_MODE {
    uuid app_id PK
    string behavior
    int failure_status
    int delay_seconds
  }
  COORDINATOR {
    int id PK
    uuid last_claimed_app
    int reset_generation
    bool fast_mode
  }
  RECOVERY_PREVIEW {
    uuid id PK
    string session_key
    string action
    json selection_snapshot
    string request_fingerprint
    datetime expires_at
    int reset_generation
  }
  RECOVERY_RESULT {
    uuid idempotency_key PK
    uuid preview_id FK
    string session_key
    string request_fingerprint
    json outcome
    datetime expires_at
  }
  WORKER_HEARTBEAT {
    uuid worker_id PK
    datetime last_seen_at
  }
```

The extra fields express approved behavior rather than new product capabilities. A replay generation separates current retry budget from permanent attempt numbers. all_terminal_at defines retention. Notification records make retries durable. The coordinator enforces global concurrency across worker processes. Default record IDs are UUIDs; all timestamps are timezone-aware UTC. IDs in JSON are strings, including Shopify numeric identifiers, to avoid JavaScript precision loss.

Constraints:

- Unique event(source_id, external_id) when external_id is non-null; missing/empty IDs are normalized to null.
- Unique delivery(event_id, app_id), route(source_id, app_id), attempt(delivery_id, attempt_number), notification(incident_id, transition), incident_dead_delivery(incident_id, delivery_id), and an open incident per app using a partial unique constraint.
- Database enum/check constraints restrict delivery, app, attempt and notification states; counters are nonnegative. Amount fields, when present, are nonnegative integers. Source providers are stripe, razorpay, shopify, github.
- A sending delivery must have lease token, lease expiry and an active attempt. Other delivery states have no lease. Retrying has next_attempt_at. Held has held_since. Terminal states have terminal_at. These conditions are database checks where local to one record and transition-service checks where they span records.
- App paused state requires paused_at and next_probe_at; active state clears both. Built-in identity is either null, orders, or analytics and cannot be set through an API request.
- Event indexes: received_at/id, normalized email, normalized phone, order_reference, payment_reference. Delivery indexes: status/next_attempt_at, app_id/status, held_since. Index all_terminal_at for cleanup and notification(state, next_attempt_at) for dispatch.

All delivery-changing transactions acquire the singleton coordinator row first, then source/app rows in UUID order, event rows in UUID order, delivery rows in UUID order, and incident rows last. Reset, route changes, ingest, replay, backfill, claim, result finalization and retention follow the same order for the records they need. No network request occurs under these locks. This makes global capacity accounting, retention protection and reset mutually consistent. It trades write concurrency for correctness at the stated ten-event-per-second ingest target; the benchmark must measure the resulting transaction latency.

Use Django's transaction.atomic in short synchronous service functions invoked through the supported sync-to-async adapter from async endpoints and worker orchestration. Do not await inside a transaction or call blocking database operations directly on the async loop. Configure bounded connection pools for VM processes and test against real Postgres, not SQLite.

On accepted ingest, event and initial deliveries commit together. Duplicate conflicts load the previously committed event without rerouting it. Authentic but unreadable bytes still produce normal routed deliveries. Set flags malformed_payload, unsupported_event, missing_external_id or invalid_impact_fields as applicable. Provider authenticity never depends on JSON success. Domain parse failures are returned as data, not raised past the ingest transaction.

The event's all_terminal_at becomes the transition time when it has at least one delivery and no pending, sending, retrying or held delivery. Any replay or new historical delivery clears it. When all work terminates again, start a fresh clock. Events with no deliveries retain bodies for explicit future recovery. Cleanup removes the event raw bytes and all of its attempt response bodies together at all_terminal_at plus 30 days; metadata remains. Locking prevents a replay/backfill race from deleting active bytes. No product maximum for metadata retention is invented.

## 4. HTTP contracts

Use typed runtime-validated request/response schemas and generate OpenAPI from them. TypeScript types are generated from that contract and checked for drift in CI. JSON uses snake_case. Request unknown fields are rejected with 422. All application errors have this shape:

```typescript
type ErrorResponse = {
  error: {
    code: string
    message: string
    fields?: Record<string, string>
  }
}
type Page<T> = { items: T[]; next_cursor: string | null }
type DeliveryStatus = 'pending' | 'sending' | 'delivered' | 'retrying' | 'held' | 'dead'
type Provider = 'stripe' | 'razorpay' | 'shopify' | 'github'
type EventSelection =
  | { event_ids: string[]; filter?: never }
  | { filter: EventFilter; event_ids?: never }
type DeliverySelection =
  | { delivery_ids: string[]; filter?: never }
  | { filter: EventFilter; delivery_ids?: never }
type EventFilter = {
  q?: string
  status?: DeliveryStatus
  source?: string
  app?: string
  from?: string
  to?: string
}
type RecoveryOutcome = {
  queued_ids: string[]
  skipped: { id: string; reason: 'already_queued' | 'already_exists' | 'payload_expired' }[]
}
```

Selections are exclusive unions: supply IDs or a filter, never both. Explicit lists contain 1–500 distinct UUIDs; larger or duplicate lists return 422. Filters selecting more than 500 items return 422 selection_too_large rather than silently taking a partial set. Preview captures the resolved IDs and destination pairs in a session-bound snapshot valid for five minutes. Submit requires that preview token and the original selection, whose fingerprint must match; it revalidates eligibility only within that fixed snapshot. New matching events cannot silently enter the operation. Expired or reset-invalidated previews return 409 preview_expired. Submit results are authoritative for items that became ineligible. Unknown explicit IDs return 404 and roll back the selection. Invalid destinations or missing delivered confirmation return 422 without partial writes; ordinary skips are reported within a successful transaction.

| Method and route | Input and validation | Success | Errors |
| --- | --- | --- | --- |
| POST /in/{source_id} | Raw bytes, known source, provider signature; streamed limit 262,144 bytes regardless of Content-Length | 200 {event_id, duplicate, flags}; event_id is the existing ID for duplicates | 404 source_not_found; 401 invalid_signature; 413 payload_too_large; 429 rate_limited; 503 storage_unavailable |
| GET /api/session | No body; bootstrap CSRF cookie and report current session | 200 {authenticated} | 503 service_unavailable |
| POST /api/login | {password}; string length 1–1024; CSRF required | 200 {authenticated:true} and session cookie | 401 invalid_credentials; 403 csrf_failed; 422 validation_failed; 429 rate_limited |
| POST /api/logout | No body; session and CSRF | 200 {authenticated:false}; invalidate session | 401 authentication_required; 403 csrf_failed |
| GET /api/sources | Optional cursor, limit 1–100 default 50 | Page of {id,name,provider,ingest_url,secret_masked} | Shared errors |
| POST /api/sources | {name,provider,secret}; trimmed name 1–100; nonempty signing secret at most 4,096 characters | 201 source summary | 422 invalid setup |
| PATCH /api/sources/{id} | Nonempty subset of {name,secret}; provider immutable | 200 updated summary | 404 or 422 |
| GET /api/sources/{id}/secret | Session required; no shared caches | 200 {secret}; Cache-Control no-store | 404 |
| GET /api/apps | Optional cursor and limit | Page of {id,name,url,builtin_receiver,operating_state,failure_streak} | Shared errors |
| POST /api/apps | {name,url}; name 1–100; HTTPS URL at most 2,048 characters, no credentials or fragment, safe address | 201 app summary | 422 unsafe_destination or validation_failed |
| PATCH /api/apps/{id} | Subset {name,url}; built-in URL immutable | 200 summary; queued work uses current validated URL when dispatched | 404 or 422 |
| GET /api/routes | Optional source, app and cursor | Page of {id,source_id,app_id,enabled} | 422 invalid filter |
| POST /api/routes | {source_id,app_id,enabled}; existing IDs | 201 route | 404; 409 route_exists |
| PATCH /api/routes/{id} | {enabled:boolean} | 200 route | 404; 422 |
| GET /api/events | EventFilter, cursor, limit 1–100 default 50 | Page of event summaries with per-app states and flags | 422 invalid field or cursor |
| GET /api/events/{id} | UUID | 200 event detail with payload representation, masked headers and destination/attempt lists | 404 event_not_found |
| POST /api/replays/preview | DeliverySelection | 200 {preview_token,expires_at,selected_count,eligible_count,confirmation_required,skipped} | 404; 422 selection_too_large |
| POST /api/replays | DeliverySelection plus preview_token, confirm_delivered boolean default false; Idempotency-Key UUID header required | 200 RecoveryOutcome | 410 payload_expired for one expired target; 422 confirmation_required; other shared selection errors |
| POST /api/historical-deliveries/preview | EventSelection plus app_ids of current enabled destinations | 200 {preview_token,expires_at,selected_event_count,missing_pair_count,skipped} | 404; 422 invalid_route or selection_too_large |
| POST /api/historical-deliveries | Same selection plus preview_token and Idempotency-Key UUID header; at most 500 new event/app pairs per operation | 200 RecoveryOutcome with newly created delivery IDs | 410 payload_expired for one expired event; 422 invalid_route or selection_too_large |
| GET /api/alerts | Optional cursor; includes incident notification state | Page of open and recent incidents | Shared errors |
| GET /api/home | No body | 200 {incidents,dead_deliveries,unrouted_events,recent_events,storage_warning}; each list has its own next cursor | Shared errors |
| GET /api/affected | Optional cursor and limit for groups; totals cover the full eligible set | 200 {groups,next_cursor,payment_totals,order_totals,ungrouped_count,identity_conflicts} | Shared errors |
| POST /api/simulator/send | {provider,count}; count is 1 or 100 | 200 {results:[{sample_id,status,event_id,error_code}]} | 422 invalid count/provider; individual failures remain in results |
| PATCH /api/simulator/receivers/{id} | Discriminated union success, failure with status 500/503, or slow with delay_seconds integer 1–30 | 200 receiver state | 404 receiver_not_found; 422 validation_failed |
| PATCH /api/simulator/settings | {fast_retries:boolean} | 200 {fast_retries,held_expiry_seconds,probe_interval_seconds} | Shared errors |
| POST /api/simulator/reset | {confirm:true} | 200 {reset_generation}; restores sample configuration | 422 confirmation_required; 503 on rollback |
| GET /health | Public; database reachability and maximum worker heartbeat | 200 {status:'healthy'} | 503 {status:'unhealthy',database_reachable,worker_fresh} |

All /api routes other than session bootstrap and login require a session; mutation routes also require CSRF. Missing session is 401, failed CSRF is 403, unknown resource is 404, duplicate unique setup state is 409, invalid schema is 422, exceeded rate budget is 429 with Retry-After, and unavailable persistence is 503. Neither provider ingest nor /health requires a session. Internal receiver routes are not exposed by Vercel; they require the private built-in dispatch capability and cannot be invoked as arbitrary internal URLs.

Single target means the resolved selection has exactly one item, including a filter resolving to one item. For mixed bulk selection, expired items are skipped with payload_expired and valid items proceed. Historical pairs already present are skipped with already_exists; this action never requeues them. Zero enabled destination IDs or a route not enabled for any selected event makes historical submission invalid. Existing pairs do not count toward the 500-new-pair cap. Historical bulk sends use the same five-per-second per-app pacing as replay.

Event detail represents payload as {state:'available',encoding:'utf8'|'base64',content:string} or {state:'expired',expired_at:string}. Response bodies use the same encoding convention and a truncated boolean. Source secrets are masked by default and revealed only through the authenticated no-store endpoint; a provider's secret must be entered from its configuration rather than assumed to match a randomly generated gateway secret.

Search trims input. Email matching uses normalized case-insensitive substring, phone uses normalized digit substring, and order/payment IDs use literal case-sensitive substring. Source/app/status filters match deliveries using an exists query so rows do not multiply. Dates are RFC3339 UTC bounds with inclusive from and exclusive to; from must precede to. Sort newest first by (received_at,id); opaque signed cursors bind that ordering and filter fingerprint. No total-count scan is required for Events pagination. Affected totals cover all matches, not only the visible page.

### Response schemas and command validation

The following typed shapes complete the response contracts. UUID and timestamp values are validated string formats in the generated OpenAPI; amount_minor is serialized as a decimal integer string to avoid JavaScript precision loss. Every nested collection in event detail is ordered; attempt history is ascending and large histories expose a next cursor through a same-origin history query.

```typescript
type PayloadRepresentation =
  | { state: 'available'; encoding: 'utf8' | 'base64'; content: string }
  | { state: 'expired'; expired_at: string }
type EventSummary = {
  id: string
  source_id: string
  event_type: string | null
  received_at: string
  flags: string[]
  email: string | null
  phone: string | null
  order_reference: string | null
  payment_reference: string | null
  destinations: { delivery_id: string; app_id: string; status: DeliveryStatus }[]
}
type AttemptSummary = {
  id: string
  attempt_number: number
  generation: number
  outcome: 'sending' | 'succeeded' | 'failed' | 'abandoned'
  status_code: number | null
  latency_milliseconds: number | null
  response: PayloadRepresentation | null
  response_truncated: boolean
  failure_code: string | null
  started_at: string
  finished_at: string | null
}
type EventDetail = EventSummary & {
  payload: PayloadRepresentation
  headers: Record<string, string>
  deliveries: {
    id: string
    app_id: string
    status: DeliveryStatus
    retry_failures: number
    next_attempt_at: string | null
    attempts: Page<AttemptSummary>
  }[]
}
type IncidentSummary = {
  id: string
  app_id: string
  opened_at: string
  closed_at: string | null
  dead_count: number
  affected_delivery_count: number
  notifications: {
    transition: 'opened' | 'closed'
    state: 'queued' | 'sending' | 'waiting' | 'sent' | 'failed'
    send_count: number
  }[]
}
type CurrencyTotal = { currency: string; amount_minor: string }
type AffectedCustomer = {
  customer_key: string
  email: string | null
  phone: string | null
  event_ids: string[]
  delivery_ids: string[]
  payment_totals: CurrencyTotal[]
  order_totals: CurrencyTotal[]
  identity_conflict: boolean
}
type ReceiverInput =
  | { behavior: 'success' }
  | { behavior: 'failure'; failure_status: 500 | 503 }
  | { behavior: 'slow'; delay_seconds: number }
```

GET /api/events/{id}/deliveries/{delivery_id}/attempts?cursor=&limit= continues an attempt page with the same authentication and pagination rules; the delivery must belong to the event or return 404. Source, app and route list objects are exactly the shapes declared in their endpoint rows. Home returns those same typed summaries, plus no-route event summaries and storage_warning as null or {measured_bytes:string,threshold_bytes:'400000000',measured_at:string}. Affected returns customer groups with next_cursor, global CurrencyTotal arrays and identity_conflicts as a count. Event summary destinations and affected IDs must not silently truncate; if their size exceeds a page, the schema exposes continuation rather than pretending completeness.

Reset confirmation must be literal true. Receiver delay is an integer in 1–30, not an arbitrary number. Names and input secrets are validated before persistence; source secret changes affect subsequent authenticity checks, and automatic old-secret rotation support is not claimed. Mode changes do not mutate an already-started receiver request. Recovery and historical create return 200 because their transactions immediately queue durable work; outbound delivery remains asynchronous.

## 5. Provider contracts and customer impact

Verify signatures on the bounded raw bytes using maintained provider verification helpers where they allow authenticity to be checked separately from JSON parsing, or established standard-library MAC and constant-time comparison functions. Do not build new cryptographic primitives. Stripe authentication must be separated from JSON decoding so a correctly signed malformed body follows the approved 200-and-flag rule. The default Stripe timestamp tolerance is 300 seconds and uses the unscaled clock.

| Source | Authenticity | External ID | Impact fields |
| --- | --- | --- | --- |
| Stripe | Stripe-Signature timestamp and v1 signature over exact bytes | Top-level id when JSON permits extraction | payment_intent.succeeded: data.object.id, metadata.order_id, amount, currency, receipt_email, customer |
| Razorpay | X-Razorpay-Signature over exact body | X-Razorpay-Event-Id | payment.captured: payload.payment.entity id, order_id, amount, currency, email, contact, customer_id |
| Shopify classic webhook | X-Shopify-Hmac-Sha256 over exact bytes using configured client secret | X-Shopify-Webhook-Id | orders/paid from X-Shopify-Topic: id, total_price, currency, email, phone, customer.id |
| GitHub | X-Hub-Signature-256 over exact bytes | X-GitHub-Delivery | No customer amount parser; event type from X-GitHub-Event |

Provider conclusions were checked against official sources on 2026-12-28: [Stripe webhook verification](https://docs.stripe.com/webhooks), [Stripe PaymentIntent fields](https://docs.stripe.com/api/payment_intents/object), [Razorpay validation and identity](https://razorpay.com/docs/webhooks/validate-test), [Razorpay payment payloads](https://razorpay.com/docs/webhooks/payments), [Shopify verification and duplicate handling](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries), [Shopify webhook payload reference](https://shopify.dev/docs/api/webhooks/latest), [GitHub signature verification](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries), and [GitHub redelivery identity](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

Shopify distinguishes a delivery identifier from an event correlation identifier. Choose X-Shopify-Webhook-Id for source-level retry deduplication. GitHub redelivery reuses X-GitHub-Delivery. Razorpay automatic retries retain their ID; its documented downtime simulator manual retry can issue a new ID. Preserve those distinctions in fixtures. Shopify's documentation suggests rejecting malformed JSON, but this product's approved Q4 policy deliberately accepts an authentic malformed body and flags it; authenticity is still checked first.

Only the three PRD impact event types receive amount extraction. Other authenticated event types are retained, delivered, and marked unsupported for impact. Thin Stripe events without the specified snapshot fields remain ungrouped; do not fetch provider APIs to fill missing data. Unknown provider names cannot be configured through source setup.

Normalize email by trimming and casefolding; do not remove plus tags or dots. Normalize internationally explicit phone numbers to E.164 using a maintained parser; accept a leading 00 as an international prefix. Do not guess a country for local-format numbers. Keep original values for display only where part of retained payload; store normalized searchable values separately.

For eligible supported events, create identity links for each normalized email and valid normalized phone. Connected components merge transitively through either identifier; e.g. a record containing both email and phone can connect earlier email-only and phone-only records. Show the lexicographically first normalized email as the display key, otherwise the first phone, then provider/customer ID, then source/order ID. Multiple different emails in a component sharing a phone are merged under the approved email-or-phone rule and exposed as an identity conflict so the screen does not imply certainty beyond the data. Provider customer IDs are provider-scoped fallback keys and order IDs are source-scoped fallback keys; fallback identifiers do not join otherwise conflicting email/phone groups.

Payment uniqueness is (provider,payment_id), not source or destination. Where duplicate snapshots disagree on amount/currency, use the earliest successfully parsed snapshot as the canonical amount and expose an identity/data conflict rather than double-counting. Payment totals and Shopify order totals remain separate. Shopify order uniqueness is (source,order_id). Use integer minor units for payment amounts and decimal parsing plus the currency exponent for order amounts; never use binary floating-point arithmetic. Unsupported currency exponents or invalid numeric fields flag impact extraction instead of guessing a conversion.

## 6. Statecharts and invariants

The user waived the Statechart skill dependency. These Mermaid diagrams define named events, guards and actions; implementation uses typed state/event unions, exhaustive transition functions, persistence checks, and transition-walk tests. Guards appear in brackets; actions follow a slash. An unlisted transition is rejected without mutation.

### Ingest and parsing

```mermaid
stateDiagram-v2
  [*] --> receiving
  receiving --> rejected: size_exceeded / return_413
  receiving --> rejected: unknown_source / return_404
  receiving --> verifying: bytes_complete
  verifying --> rejected: invalid_signature / return_401
  verifying --> classifying: authentic
  classifying --> persisting: readable / extract_fields
  classifying --> persisting: unreadable_or_unsupported / retain_bytes_and_flag
  persisting --> accepted: commit_succeeded / return_200
  persisting --> accepted: duplicate_found / return_existing_200
  persisting --> unavailable: commit_failed / return_503
  rejected --> [*]
  accepted --> [*]
  unavailable --> [*]
```

Rate-limit rejection occurs before the transaction and returns 429. Body rejection occurs while streaming without allocating more than the cap. Missing IDs are a flag, not an authenticity failure. Flags form a typed set, not a mixture of loading/error booleans.

### Delivery and attempt result

```mermaid
stateDiagram-v2
  [*] --> pending: work_created [app_active]
  [*] --> held: work_created [app_paused]
  pending --> sending: claim [capacity_and_due] / begin_attempt_and_lease
  retrying --> sending: claim [capacity_and_due] / begin_attempt_and_lease
  sending --> delivered: current_result [2xx] / finish_and_clear_lease
  sending --> retrying: current_failure [budget_left_and_app_active] / schedule_retry
  sending --> held: current_failure [budget_left_and_app_paused] / retain_hold_age
  sending --> dead: current_failure [six_failures] / finish_terminal
  sending --> pending: lease_expired [app_active] / abandon_attempt
  sending --> held: lease_expired [app_paused] / abandon_attempt
  sending --> sending: stale_result / ignore
  pending --> held: app_paused / set_hold_age
  retrying --> held: app_paused / set_hold_age
  held --> sending: probe_due [oldest_and_probe_available] / begin_probe_attempt
  held --> pending: app_resumed / clear_hold_age
  held --> dead: hold_expired / finish_terminal
  dead --> pending: replay [body_available_and_app_active] / new_generation
  dead --> held: replay [body_available_and_app_paused] / new_generation
  delivered --> pending: confirmed_replay [body_available_and_app_active] / new_generation_and_replay_header
  delivered --> held: confirmed_replay [body_available_and_app_paused] / new_generation_and_replay_header
```

A stale result is a no-op on delivery, attempts, app streak, incidents, and event completion. A started attempt abandoned after lease expiry remains in history as abandoned with unknown remote outcome; it is not fabricated as an HTTP failure. A new lease starts the next permanent attempt number. Abandonment does not consume a completed-failure retry budget, but it does not erase an earlier actual failure. The six-failure rule counts completed failed sends in the current generation. The probe's held_since survives failed probes; a replay generation starts a new held period. Success resets the app's consecutive failure streak.

### App circuit breaker

```mermaid
stateDiagram-v2
  [*] --> active
  active --> active: current_success / reset_failure_streak
  active --> active: current_failure [streak_below_five] / increment_streak
  active --> paused: current_failure [fifth_consecutive] / hold_waiting_and_open_incident
  paused --> probing: probe_due [held_exists] / reserve_one_probe
  probing --> active: current_success / release_held_and_close_incident
  probing --> paused: current_failure / next_probe_due
  paused --> active: current_inflight_success / release_held_and_close_incident
  probing --> active: other_current_inflight_success / release_held_and_close_incident
  active --> active: stale_result / ignore
  paused --> paused: stale_result / ignore
  probing --> probing: stale_result / ignore
```

Probing is a derived state: paused app plus one active probe lease, not an additional contradictory boolean. All current results serialize under coordination; commit order determines consecutive completion results. An already-started successful request can resume a paused app. A paused app with no held work stays paused; new deliveries become held and can be probed. One probe is globally reserved per app across worker processes. Probe reservation and next_probe_at advance atomically; failure then honors any valid Retry-After before the next probe.

### Incident and notification dispatch

```mermaid
stateDiagram-v2
  [*] --> quiet
  quiet --> open: app_paused_or_delivery_dead / create_incident_and_open_notification
  open --> open: further_failure / update_unique_delivery_counts
  open --> closed: unpaused_success / create_close_notification
  closed --> open: new_failure / create_new_incident
```

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> sending: notification_due / reserve_lease
  sending --> sent: acknowledged / record_success
  sending --> waiting: failed [send_count_below_four] / schedule_retry
  waiting --> sending: retry_due / reserve_lease
  sending --> failed: failed [send_count_equals_four] / expose_failure
  sending --> waiting: lease_expired [send_count_below_four] / retain_uncertain_attempt
  sending --> failed: lease_expired [send_count_equals_four] / expose_uncertainty
  sending --> sending: stale_result / ignore
```

One durable notification record exists per incident/transition. The opening and closing records are ordered per incident; close is attempted after open is sent or permanently failed. Slack has no transactional acknowledgement with our database, so a remote success followed by a lost acknowledgement can cause duplicate Slack messages when retried. Do not claim end-to-end exactly-once messaging. Include incident ID and transition in each message. Attempt at most four HTTP posts total with retries after 5, 30 and 120 seconds and a ten-second request timeout. These notification clocks are not changed by simulator fast mode. For failed probes, a valid Retry-After takes precedence over the default one-minute minimum probe interval, capped at six hours. This preserves provider backpressure rather than probing earlier than requested. The held expiry clock still advances. Each incident counts unique deliveries that became dead during it, not failed attempts; a unique incident/dead-delivery membership records that fact even if the delivery is subsequently replayed; affected count is the current unique retrying/held/dead deliveries for that app.

### Recovery selection, replay and historical fan-out

```mermaid
stateDiagram-v2
  [*] --> choosing
  choosing --> previewing: selection_submitted
  previewing --> reviewing: preview_succeeded / display_counts
  previewing --> failed: preview_failed / show_retry
  reviewing --> confirming: submit [delivered_items_present]
  reviewing --> submitting: submit [no_confirmation_needed]
  confirming --> submitting: confirmed
  confirming --> reviewing: canceled
  submitting --> complete: transaction_succeeded / show_queued_and_skipped
  submitting --> expired: single_body_missing / show_410
  submitting --> failed: validation_or_storage_failure / show_error
  expired --> choosing: change_selection
  failed --> previewing: retry_preview
  failed --> submitting: retry_submit [prior_selection_valid]
  complete --> choosing: new_selection
```

The server independently validates confirmation and eligibility; UI state never grants authority. A recovery preview freezes IDs/pairs for five minutes and binds them to the authenticated session, action and reset generation. Submission cannot broaden that selection. A matching request with an unknown or expired preview returns 409 before mutation. Already queued replay targets skip; existing historical pairs skip through their unique constraint. Delivered replay must not be silently retried after a fresh delivery completes: the client uses a request idempotency key, recorded transactionally with the recovery result until the session expires (eight hours maximum). Repeating the same key and same request returns the saved result; reusing a key with another request returns 409. A matching idempotency result is checked before preview expiry, so a repeated network request can retrieve its committed result after the preview expires. These operational records are owned by recovery and purged after session expiry; they have no product UI.

### Simulator send and reset

```mermaid
stateDiagram-v2
  [*] --> ready
  ready --> sending: send_samples / capture_configuration
  sending --> results: all_requests_finished / report_each_outcome
  sending --> failed: operation_failed / keep_known_outcomes
  results --> ready: new_send
  failed --> ready: retry_selection
  ready --> reset_confirmation: reset_requested
  results --> reset_confirmation: reset_requested
  failed --> reset_confirmation: reset_requested
  reset_confirmation --> ready: canceled
  reset_confirmation --> resetting: confirmed
  resetting --> ready: reset_committed / reload_seeded_state
  resetting --> failed: reset_rolled_back
```

Receiver configuration is a discriminated union success, failure(status), slow(seconds), not several independent flags. Each request snapshots that receiver mode at its start. Fast mode is a persisted configuration value. Changing it recomputes due times for waiting retries/probes from their scheduling origin and adjusts held expiry from held_since; already sending attempts keep their timeout and lease. Tests assert switching does not shorten the unscaled network timeout or invalidate leases. Reset increments reset_generation and invalidates current claims and recovery keys while clearing activity under the coordinator lock; late results cannot reinsert cleared data. Demo source secrets are preserved so in-flight signed samples cannot accidentally authenticate to a different secret after reset; sample app modes and routes return to defaults.

### Demo session and read-only screens

```mermaid
stateDiagram-v2
  [*] --> checking_session
  checking_session --> signed_out: session_absent
  checking_session --> signed_in: session_valid
  signed_out --> authenticating: credentials_submitted
  authenticating --> signed_in: login_succeeded
  authenticating --> signed_out: login_failed / show_error
  signed_in --> signed_out: expired_or_logout
```

```mermaid
stateDiagram-v2
  [*] --> loading
  loading --> empty: query_succeeded [no_data]
  loading --> ready: query_succeeded [data]
  loading --> failed: query_failed
  ready --> refreshing: refresh_due
  empty --> refreshing: refresh_due
  refreshing --> ready: query_succeeded [data]
  refreshing --> empty: query_succeeded [no_data]
  refreshing --> stale: query_failed [previous_data]
  failed --> loading: retry
  stale --> refreshing: retry_or_next_refresh
```

Each read-only feature uses the query library's typed states and refresh ownership. Retain previous data with a named stale error on refresh failure; do not erase a useful incident view. Product code does not implement its own polling timers or useEffect. Setup forms use the same submitting/succeeded/failed command pattern, with server field errors bound to names; forms needing confirmation use the recovery confirmation machine rather than flag combinations.

## 7. Worker scheduling, retries and partial failure

The scheduler loops through eligible apps using the coordinator's last_claimed_app cursor. It picks one eligible delivery for the next app with capacity, advances the cursor, and repeats until no capacity or no due work remains. App eligibility considers pending/retrying work, paused probe reservation, replay pacing and global slots. Within an active app, choose due work by next_attempt_at then creation ID; within paused work choose held_since then ID. A failed probe does not move held_since forward. This deliberately permits some other held work to wait until expiry; the fast-mode claim reflects that.

Claims start an attempt record before sending and reserve both app and global capacity through sending leases. Dispatch begins immediately after each claim batch commits; do not create an additional in-memory queue of claimed work awaiting slots. A result transaction finalizes the attempt and delivery, updates app state, applies incident transitions through injected public services, and updates event all-terminal status atomically. Completion, including timeout and lease rejection, signals the scheduling loop immediately. Every process still polls at least once per second to discover work produced elsewhere; an empty pass waits on a completion signal or the next discovery deadline, so an idle or capacity-blocked worker does not spin. When replay pacing is the only barrier, wake at its next due time without waiting for a whole poll tick.

Replay and historical bulk sends enforce at least 200 ms between starts per app using a persisted next_recovery_send_at value updated during claiming. Ordinary ingest work does not consume that recovery-only budget. Live valid leases, not process-local semaphore counts alone, enforce cross-process concurrency. Each send has a ten-second total deadline including connect/read; a resumed worker checks current lease and reset generation before opening a connection. A destination can continue its own processing after our timeout, which is why receiver deduplication remains mandatory.

For ordinary retry delay, sample a uniform multiplier from 0.8 to 1.2 using an injected random source. Apply simulator scaling to that scheduled duration. For valid Retry-After on 429/503, parse nonnegative seconds or an HTTP-date against the unscaled wall clock; use the greater of the default jittered duration and the provider delay, capped at six hours. Scale the provider delay in fast mode because it is part of retry timing. Ignore invalid values, treat past dates as zero, and never treat redirects as success. Timeout, DNS failure, unsafe destination, and connection errors have typed failure codes and null HTTP status.

Never hold a database lock while waiting for a receiver or Slack. A database failure after remote success leaves the claim uncertain until expiry; a later resend is allowed under at-least-once delivery. An expired lease cannot authorize updates to any related state. Claiming and state decisions are synchronous transactions wrapped at the async boundary; actual HTTP and orchestration remain asynchronous.

Ingest errors are independent of Slack or worker liveness: if the event can be saved, ingest may acknowledge even while a worker is unhealthy, and health reports that backlog risk. Affected-customer data is derived from stored events and delivery states, not remote payment API calls. A parser failure never rolls back valid saved bytes. Refund events are excluded from financial impact rather than treated as payment risk; unsupported non-refund events remain in the ungrouped count.

## 8. Security and limits

Use Django password hashing and secure HttpOnly SameSite=Lax session cookies. Bootstrap the CSRF cookie on /api/session and require its header on login and all authenticated mutations. Limit session duration to eight hours and invalidate on logout. Vercel rewrites /api, /in and /health to the API origin while preserving method, raw body and relevant headers; verify the proxy does not mutate signed bytes. Configure trusted origins and proxy headers narrowly for the deployment domains.

Login permits five attempts per client address per minute. Ingest permits 120 requests per source per ten seconds and a larger gateway protection limit of 1,000 per ten seconds. Use atomic Postgres window counters, not independent process memory. The 100-event benchmark remains below these limits. Derive client address only from the known trusted proxy path. Validate actual transport limits at both VM proxy and application; oversized ingest must produce the documented 413 rather than an HTML proxy error. Do not store request bodies before size and authenticity checks. Cap retained request headers at 16 KiB and individual header values at 4 KiB; preserve safe selected headers and flag truncation rather than rejecting authentic events solely for inspectable header volume.

Mask Authorization, Cookie, Set-Cookie, all provider signature headers, and names containing secret, token, api-key or api_key before persistence. Forward original body and a small safe header allowlist: Content-Type, provider event/topic identifiers, X-Event-ID and X-Replay when applicable. Do not forward cookies, credentials, Host, forwarding headers or obsolete provider signatures. The destination integrates with the gateway identity rather than expecting a fresh provider signature on a delayed replay.

Destination validation permits HTTPS only, no embedded credentials/fragments, public addresses only, and port 443. Resolve and check every A/AAAA answer before each connection, including IPv4-mapped IPv6, and pin the approved address in the HTTP transport while retaining original hostname for TLS and certificate validation. Disable environment HTTP proxies for outgoing requests. Do not let HTTP connection pooling resolve an unchecked address. Revalidate on URL change and each send. Built-in receivers use server-owned IDs through a private transport, not caller-provided URLs or exemption flags. An integration test exercises actual address pinning rather than only mocking the validator.

Use environment-provided secrets and least-privilege database access; no secrets in Git or logs. Logs contain IDs, states, latency and error codes, never payloads, email/phone, signing secrets or Slack URLs. Escape all payload rendering, disallow HTML execution, and return no-store for authenticated sensitive reads. Store response bytes up to 4,096 and mark truncation; stop reading at the cap and close the stream. Database storage warning uses pg_database_size and triggers at 400,000,000 bytes. The managed plan's actual capacity is verified at deployment rather than inferred from a package name.

## 9. Deterministic enforcement before product code

Enforcement is the first implementation phase after this approval. Create temporary deliberate-violation fixtures, show each check fails with its actionable error, remove the violation, and show the same command passes. Fixtures live outside product source scanning. Do not use suppression directives to make checks pass.

| Rule | Deterministic mechanism | Failure message root-cause guidance |
| --- | --- | --- |
| No source comments or docstrings | Python tokenizer plus AST; TypeScript parser comment ranges; scanners for shell/config comments in authored executable/configuration files | Comments hide intent outside the program structure. Instead: use descriptive names, small functions and explicit types. Do not work around this rule. |
| No suppression bypass | Token-aware policy rejects eslint-disable, noqa, type-ignore, ts-ignore, ts-expect-error, lint suppression configuration and equivalent per-line bypasses | Suppression bypasses a required check. Instead: correct the implementation or propose a rule change. Do not work around this rule. |
| useEffect only in designated wrappers | Resolve restricted React exports, aliases, namespace members, re-exports and dynamic imports through the TypeScript compiler graph; only shared/hooks wrapper implementation files have the configured exception | useEffect is banned in product code because it causes synchronization and timing bugs. Instead: derive state, use event handlers, query ownership, or shared/hooks wrappers. Do not work around this rule. |
| No frontend timing workarounds | Restrict setTimeout, setInterval, requestAnimationFrame and requestIdleCallback, including global/alias access, in frontend product code; reject eval and Function construction used to bypass analysis | Browser scheduling APIs obscure lifecycle ownership. Instead: use query-library scheduling or explicit state transitions. Do not work around this rule. |
| Public feature boundaries | Resolved TypeScript import graph and Python import graph allow only sibling index.ts or __init__.py; reject nonliteral dynamic imports outside the composition root | A sibling internal import couples feature implementations. Instead: expose a typed operation at that feature’s public interface. Do not work around this rule. |
| Shared ownership | Graph check requires two distinct feature consumers for shared/core modules | This shared module has fewer than two feature consumers. Instead: move it into its owning feature until real reuse exists. Do not work around this rule. |
| Maximum file size | 300 physical lines for source, including tests; generated contract artifacts validated by the generator, not manually edited | This file mixes too much code. Instead: split responsibilities into focused modules. Do not work around this rule. |
| Maximum function complexity | Cyclomatic complexity at most eight, using Python and TypeScript AST-based checks, including nested branch paths | This function has too many decision paths. Instead: extract named domain decisions or an explicit transition table. Do not work around this rule. |
| Strict types | TypeScript strict plus noUncheckedIndexedAccess and exactOptionalPropertyTypes; mypy strict with Django support and no global ignore-missing-imports | The type contract is incomplete. Instead: define the real input/output shape and validate unknown data at the boundary. Do not work around this rule. |
| Explicit state transitions | Exhaustive tagged unions and transition tables; database state checks; tests walk every listed edge and reject invalid edges | This state/event pair is not modeled. Instead: add a valid transition and its behavior test or reject it explicitly. Do not work around this rule. |
| Pipeline completeness | CI contract test requires lint, format, types, tests, migration drift, generated schema drift and policy self-tests | A required gate is missing. Instead: restore that command and make it pass. Do not work around this rule. |

The extra proposed bans are setInterval in frontend product code and dynamic eval/Function construction that defeats deterministic import/API enforcement; they are submitted in this design, not introduced secretly during implementation. Backend asyncio waits implement genuine scheduling and are not React timing workarounds. No blanket backend timer ban is imposed.

Use one root policy command wrapping ESLint, Python lint/AST checks and graph checks so custom actionable errors appear consistently. Standard type-checker diagnostics retain their precise file/type details; the runner adds the root-cause guidance, not a suppression. No blanket ignore lists for authored source. Tool-generated migrations are generated without headers and still pass the comment scan; generated frontend contracts are checked for reproducibility and use compiler settings rather than suppressions. Only unavoidable shebang/tool syntax is allowlisted by exact form; type-ignore and lint-disable directives remain prohibited.

CI runs policy self-tests, lint, format check, strict types, unit/transition tests, real-Postgres integration tests, schema/migration drift checks, and browser acceptance tests. The performance benchmark records p95 and per-event first-start time rather than averaging away slow events. Comments are prohibited in source; these specification documents and operational prose are outside that source-code ban.

## 10. Observability, deployment and migration

Structured logs identify request/event/delivery/attempt/app/incident and lease generation, state transition, latency and error code. Aggregate counters cover accepted/rejected ingest, duplicate count, oldest due age, active slots, retries, dead work, held expiry, stale result rejection and Slack failures. Worker heartbeat is persisted every ten seconds using unscaled wall time, including while requests are active. /health probes database reachability and the most recent running worker heartbeat with a two-second database probe deadline; missing heartbeat or age above 60 seconds is unhealthy. The healthy boundary includes exactly 60 seconds.

Record storage size once a minute and expose warning on Home; run body cleanup hourly in bounded batches of 100 events. Failed maintenance retries on its next schedule and emits structured failure events. Retention deletion is transactional per batch. Unbounded retained metadata is an explicit long-term storage risk; do not silently delete it under the body-retention rule.

Deploy schema migrations first, verify constraints/indexes with integration tests, seed the demo login hash and four provider sources with two receiver apps and routes, start API and worker as separate restartable VM services, then configure Vercel rewrite and cookies. Supply actual provider secrets at configuration time; demo signing secrets remain separate and generated outside Git. Configure Slack and a free external monitor at deployment. Verify external /health failure and recovery notifications, protected management routes and raw-byte signature transit through Vercel.

Rollout begins with simulator-only traffic. Pass burst, crash/reclaim, stale worker, SSRF and retention acceptance before routing real provider events. A migration that fails leaves the previous application/schema intact. Prefer additive migrations and a compatible rollback binary; never reverse a migration that deletes production bodies. Before destructive schema operations, take and verify a database backup. No public push or deployment is performed without the user's authorization.

ARCHITECTURE.md will record the actual services, commands, configuration names, single-VM limitation, GitHub manual redelivery steps, retry lag, retained-metadata policy, and simulator timing limits. CI checks the deployed service definitions and runs an outage exercise; prose alone is not accepted as recovery evidence.

## 11. What changes at ten times load

At 100 incoming events per second, the single coordinator and remote database transaction latency may saturate. Measure lock wait and oldest-due age. Splitting coordination into per-app claims plus an explicitly correct global permit pool is the first capacity redesign; do not relax the concurrency invariants or bypass the benchmark.

An app remains capped at five concurrent requests. A 100 ms receiver has a theoretical ceiling near 50 sends per second, so 100 per second to that one app grows backlog even before retries. The current five-second target is for the approved 100-in-ten-seconds workload, not arbitrary sustained tenfold traffic. Raising per-app limits changes the product contract and requires approval.

One VM remains a failure point. More worker processes do not repair ingress availability. Event body storage and retained metadata grow with traffic; existing caps and retention reduce growth but cannot make a 500 MB database unlimited. Impact aggregation across all eligible events and normalized identity components becomes more expensive; measure query plans before adding cached projections. These are capacity findings, not permission to add Redis or change hosting silently.

## 12. Alternatives considered

| Alternative | Decision |
| --- | --- |
| Acknowledge before persistence | Rejected: an accepted event could disappear on crash. |
| One-second batch of five claims per app | Rejected: 100 events require around twenty discovery cycles even with a fast receiver. Refill on completion. |
| Add a fifteen-minute retry | Rejected for this version: retain the PRD schedule and document lone-event recovery lag. |
| Redis/Celery or a managed external queue | Rejected: outside the explicit stack/scope. |
| Process-local concurrency only | Rejected: two workers could exceed limits and race app probes. |
| Body hashing for missing event identity | Rejected: identical valid notifications may be different real events. |
| Replay an entire event automatically | Rejected: it could resend already healthy destinations. |
| Treat new routes as automatic historical subscriptions | Rejected: historical fan-out is explicit and previews its impact. |
| Infer customer identity from order IDs globally | Rejected: approved order identity is source-scoped. |
| Promise exactly-once webhook/Slack effects | Rejected: remote success and local acknowledgement cannot commit atomically. |
| Replace state machines with independent boolean flags | Rejected: invalid combinations would remain representable. |
| Product useEffect and ad hoc refresh timers | Rejected: query ownership and typed workflow transitions meet the refresh behavior. |

## 13. Open questions and approval boundary

There are no remaining Q1–Q8 product blockers. Approval of this document decides the proposed technical details, including customer identity conflict handling, historical selection limits, operational idempotency, shared transaction coordination, strict lint limits and the extra proposed API bans. The user’s custom UI skill is still required before visual implementation, not before ingest or worker work. Deployment credentials are intentionally configured at deployment time.

ASSUMPTION: none added. Proposed engineering choices remain reviewable decisions in this design.

After combined approval: implement and demonstrate enforcement first, then ingest and worker slices with tests, lint and types after each slice. Keep commits small and specific; do not push. Stories, design, and traceability are one approval gate as requested.
