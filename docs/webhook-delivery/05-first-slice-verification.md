# First-slice verification

Verified locally on 29 December 2026 using the live Docker Compose API, worker and Postgres 17 services. This is local evidence; VM deployment has not happened.

## Live burst

Twenty consecutive runs passed without retries of failed runs. Each run sent 100 uniquely identified, signed Razorpay events, each exactly 2 KB, over ten seconds. Both internal receivers delayed responses by 100 ms. The worker stayed active throughout; API, worker and database container restart counts were zero. Each run also submitted one duplicate and verified its duplicate acknowledgement and unchanged event count.

Across all runs, all 2,000 events were stored and all 4,000 deliveries completed. There were zero new database deadlocks. The worst per-run ingest p95 was 66.12 ms against the 1,000 ms limit. Every first attempt started within 943.35 ms against the 5,000 ms limit. A retrospective database query checked all 4,000 first attempts succeeded and finished within 1,299.61 ms, providing a stronger bound on actual network dispatch than claim-start timestamps alone.

Ingest duration is measured around the HTTP request and response. First-attempt start uses persisted attempt.started_at minus event.received_at; received_at precedes the transaction commit, making this conservative relative to commit time. First-attempt completion uses attempt.finished_at minus event.received_at. Deadlocks are the difference in pg_stat_database.deadlocks before and after each run; an old deadlock counter is not presented as a new failure.

Raw per-run identifiers and measurements are in [first-slice-bursts.jsonl](first-slice-bursts.jsonl).

| Run | Events | Delivered | Ingest p95 ms | Last first start ms | Last first completion ms | New deadlocks |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 100 | 200 | 59.19 | 749.76 | 1129.98 | 0 |
| 2 | 100 | 200 | 53.22 | 921.38 | 1250.74 | 0 |
| 3 | 100 | 200 | 53.56 | 863.98 | 1190.18 | 0 |
| 4 | 100 | 200 | 47.12 | 927.69 | 1224.37 | 0 |
| 5 | 100 | 200 | 51.42 | 818.19 | 1085.25 | 0 |
| 6 | 100 | 200 | 47.14 | 908.86 | 1150.45 | 0 |
| 7 | 100 | 200 | 49.60 | 829.70 | 1096.88 | 0 |
| 8 | 100 | 200 | 48.77 | 845.64 | 1201.72 | 0 |
| 9 | 100 | 200 | 52.97 | 889.43 | 1234.99 | 0 |
| 10 | 100 | 200 | 53.29 | 923.49 | 1247.37 | 0 |
| 11 | 100 | 200 | 53.03 | 943.35 | 1280.81 | 0 |
| 12 | 100 | 200 | 52.48 | 871.93 | 1165.08 | 0 |
| 13 | 100 | 200 | 52.24 | 811.69 | 1218.49 | 0 |
| 14 | 100 | 200 | 47.16 | 831.71 | 1185.27 | 0 |
| 15 | 100 | 200 | 48.46 | 898.95 | 1187.31 | 0 |
| 16 | 100 | 200 | 50.32 | 830.60 | 1136.10 | 0 |
| 17 | 100 | 200 | 49.17 | 860.07 | 1232.14 | 0 |
| 18 | 100 | 200 | 54.93 | 918.91 | 1193.62 | 0 |
| 19 | 100 | 200 | 45.08 | 933.54 | 1244.45 | 0 |
| 20 | 100 | 200 | 66.12 | 891.51 | 1299.61 | 0 |

## Lock order and measured waiting

Ingest acquires affected app rows in ascending UUID order and never acquires the singleton coordinator. Claim acquires the coordinator, then all planned apps in ascending UUID order, then deliveries and attempts. Fair dispatch order is independent of app lock order. Completion acquires its app, event, delivery and attempt in that order and never acquires the coordinator. Receiver I/O runs after claim commit.

The real-Postgres test starts a claim and holds its first app lock. It concurrently starts ingest and completion, observes both waiting for app locks in pg_stat_activity, holds them for an additional 200 ms, then releases the claim. All three transactions finish and all three events and six deliveries exist. The measured ingest app-lock wait in the focused verification was 226.65 ms. This is a controlled contention measurement, not a claim that app locking is free or a production percentile.

The SQL capture test verifies completion's actual locking query order. The batch claim regression deliberately starts the fair cursor after the first app and proves locks still follow ascending UUID order while dispatch follows the rotated cursor. This prevents the reversed app-order deadlock observed during the earlier development burst.

## Full checks and self-review

After the twenty bursts, make check passed: Ruff lint and formatting, ESLint, Prettier, strict mypy, strict TypeScript and all 144 tests. Django reported no system-check issues and no missing migrations. After extending standard Ruff boundaries to the newly added modules during self-review, make check passed again with all 144 tests.

The review corrected the reversed app-lock order and added a regression that separates lock order from fair dispatch order. It also checked completion's actual SQL order, added concurrent Postgres contention coverage, and extended public-interface restrictions for the worker and operations modules. Source-policy tests found no comments, docstrings or oversized source files; no suppression directives or custom AST/graph checkers were added. No additional existing code weeds were identified within this slice review. Original untracked docs/brd.md and docs/prd.md were preserved outside the commits.

Implementation commits: ff0a6c3 fixes malformed Stripe signature rejection, 13b1c98 extends standard lint boundaries, 9ecd618 implements the durable worker, and 65dd434 adds Docker/Compose and the live runner. Nothing was pushed.

## Scope and next step

Crash testing kills a real worker process after the receiver sees its request, advances the test clock beyond the thirty-second lease, reclaims the work, and verifies the same body and event ID are sent again. Duplicate ingest and stale-result tests exercise real Postgres constraints and transactions. No exactly-once receiver guarantee is claimed.

The next step is VM deployment after SSH access is supplied, followed by pause/probe, then UI. No deployment, pause/probe or UI work is included in this verification.
