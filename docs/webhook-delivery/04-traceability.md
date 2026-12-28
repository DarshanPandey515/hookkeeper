# Requirements traceability

Status: proposed for the combined approval gate. Derived from stories and the technical design. Paths are planned implementation locations; no test is claimed to exist or pass yet.

Each row is one directly automatable acceptance criterion. Referenced requirements and FR/NFR rules may share a test where the same behavior satisfies them. The named test is a behavior within the named file. Every source requirement, FR, and NFR has coverage; enforcement has separate deliberate-violation tests below.

| R | FR/NFR | Story | Acceptance criterion | Module | Test file and behavior |
| --- | --- | --- | --- | --- | --- |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-1 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::commits_event_and_destinations_before_acknowledging |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-2 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::rolls_back_before_returning_unavailable |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-3 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::rejects_invalid_signatures |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-4 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::enforces_exact_payload_byte_boundary |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-5 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::accepts_and_flags_authentic_unreadable_payloads |
| R1, R2, R24, R25 | FR-1, FR-2, NFR-1, NFR-6 | S1 | AC-S1-6 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_durable_acceptance.py::walks_ingest_transitions_and_rejects_invalid_events |
| R3, R32 | FR-3, NFR-12 | S2 | AC-S2-1 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_provider_identity.py::deduplicates_concurrent_provider_requests |
| R3, R32 | FR-3, NFR-12 | S2 | AC-S2-2 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_provider_identity.py::preserves_events_without_external_identifiers |
| R3, R32 | FR-3, NFR-12 | S2 | AC-S2-3 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_provider_identity.py::scopes_event_identity_to_source |
| R3, R32 | FR-3, NFR-12 | S2 | AC-S2-4 | backend/features/webhook_ingest | backend/features/webhook_ingest/tests/test_provider_identity.py::uses_documented_provider_identifiers |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-1 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::keeps_healthy_first_attempts_within_five_seconds |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-2 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::classifies_every_response_boundary |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-3 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::preserves_original_body_and_event_identity |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-4 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::refills_a_free_slot_on_completion |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-5 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::enforces_fair_shared_concurrency |
| R4, R5, R8, R24 | FR-5, FR-6, FR-9, NFR-2, NFR-4 | S3 | AC-S3-6 | backend/features/delivery | backend/features/delivery/tests/test_independent_delivery.py::walks_delivery_transitions_and_checks_invariants |
| R6, R34 | FR-7, NFR-3 | S4 | AC-S4-1 | backend/features/delivery | backend/features/delivery/tests/test_retry_schedule.py::recovers_a_lone_event_at_the_next_scheduled_retry |
| R6, R34 | FR-7, NFR-3 | S4 | AC-S4-2 | backend/features/delivery | backend/features/delivery/tests/test_retry_schedule.py::bounds_jitter_and_exhausts_six_failures |
| R6, R34 | FR-7, NFR-3 | S4 | AC-S4-3 | backend/features/delivery | backend/features/delivery/tests/test_retry_schedule.py::honors_retry_after_without_exceeding_six_hours |
| R7, R32, R34 | FR-8, NFR-3, NFR-4, NFR-10 | S5 | AC-S5-1 | backend/features/delivery | backend/features/delivery/tests/test_delivery_leases.py::claims_once_within_a_lease |
| R7, R32, R34 | FR-8, NFR-3, NFR-4, NFR-10 | S5 | AC-S5-2 | backend/features/delivery | backend/features/delivery/tests/test_delivery_leases.py::reclaims_work_after_worker_termination |
| R7, R32, R34 | FR-8, NFR-3, NFR-4, NFR-10 | S5 | AC-S5-3 | backend/features/delivery | backend/features/delivery/tests/test_delivery_leases.py::rejects_every_stale_result_side_effect |
| R7, R32, R34 | FR-8, NFR-3, NFR-4, NFR-10 | S5 | AC-S5-4 | backend/features/delivery | backend/features/delivery/tests/test_delivery_leases.py::restarts_failed_services |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-1 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::pauses_after_five_consecutive_failures |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-2 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::probes_the_oldest_held_delivery_once |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-3 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::resumes_and_releases_held_work |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-4 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::applies_probe_attempt_budget |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-5 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::expires_continuously_held_deliveries |
| R9 | FR-10, FR-11, FR-12 | S6 | AC-S6-6 | backend/features/delivery | backend/features/delivery/tests/test_app_recovery.py::walks_app_transitions_with_concurrent_result_ordering |
| R10, R21, R32 | FR-13, FR-14 | S7 | AC-S7-1 | backend/features/incidents | backend/features/incidents/tests/test_incident_lifecycle.py::opens_one_incident_for_concurrent_failures |
| R10, R21, R32 | FR-13, FR-14 | S7 | AC-S7-2 | backend/features/incidents | backend/features/incidents/tests/test_incident_lifecycle.py::closes_without_hiding_dead_work |
| R10, R21, R32 | FR-13, FR-14 | S7 | AC-S7-3 | backend/features/incidents | backend/features/incidents/tests/test_incident_lifecycle.py::updates_an_existing_incident |
| R10, R21, R32 | FR-13, FR-14 | S7 | AC-S7-4 | backend/features/incidents | backend/features/incidents/tests/test_incident_lifecycle.py::walks_incident_transitions_and_unique_dead_membership |
| R11 | FR-15 | S8 | AC-S8-1 | backend/features/incidents | backend/features/incidents/tests/test_slack_notifications.py::dispatches_one_notification_per_transition |
| R11 | FR-15 | S8 | AC-S8-2 | backend/features/incidents | backend/features/incidents/tests/test_slack_notifications.py::retries_three_times_then_reports_failure |
| R11 | FR-15 | S8 | AC-S8-3 | backend/features/incidents | backend/features/incidents/tests/test_slack_notifications.py::recovers_durable_notification_work |
| R11 | FR-15 | S8 | AC-S8-4 | backend/features/incidents | backend/features/incidents/tests/test_slack_notifications.py::walks_notification_transitions_and_retry_bounds |
| R12, R27, R28 | FR-16 | S9 | AC-S9-1 | backend/features/event_history | backend/features/event_history/tests/test_event_details.py::shows_capped_history_without_secret_headers |
| R12, R27, R28 | FR-16 | S9 | AC-S9-2 | backend/features/event_history | backend/features/event_history/tests/test_event_details.py::preserves_attempt_numbers_across_replay |
| R12, R27, R28 | FR-16 | S9 | AC-S9-3 | backend/features/event_history | backend/features/event_history/tests/test_event_details.py::represents_binary_and_expired_bodies |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-1 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::replays_only_selected_destinations |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-2 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::skips_already_queued_deliveries |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-3 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::requires_confirmation_and_marks_delivered_replay |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-4 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::reports_expired_payloads_in_single_and_bulk_replay |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-5 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::queues_five_hundred_with_per_app_pacing |
| R13, R5 | FR-17, FR-18, FR-19 | S10 | AC-S10-6 | backend/features/recovery | backend/features/recovery/tests/test_delivery_replay.py::binds_preview_and_retries_to_one_recovery_operation |
| R4, R13, R35 | FR-4, FR-37 | S11 | AC-S11-1 | backend/features/recovery | backend/features/recovery/tests/test_historical_deliveries.py::creates_work_for_previously_unrouted_events |
| R4, R13, R35 | FR-4, FR-37 | S11 | AC-S11-2 | backend/features/recovery | backend/features/recovery/tests/test_historical_deliveries.py::adds_a_new_app_without_duplicating_existing_pairs |
| R4, R13, R35 | FR-4, FR-37 | S11 | AC-S11-3 | backend/features/recovery | backend/features/recovery/tests/test_historical_deliveries.py::validates_historical_delivery_targets |
| R14 | FR-20, FR-21 | S12 | AC-S12-1 | backend/features/customer_impact | backend/features/customer_impact/tests/test_customer_groups.py::includes_only_undelivered_statuses |
| R14 | FR-20, FR-21 | S12 | AC-S12-2 | backend/features/customer_impact | backend/features/customer_impact/tests/test_customer_groups.py::merges_normalized_email_and_phone |
| R14 | FR-20, FR-21 | S12 | AC-S12-3 | backend/features/customer_impact | backend/features/customer_impact/tests/test_customer_groups.py::scopes_fallback_customer_identifiers |
| R14 | FR-20, FR-21 | S12 | AC-S12-4 | backend/features/customer_impact | backend/features/customer_impact/tests/test_customer_groups.py::counts_unsupported_events_as_ungrouped |
| R15 | FR-22 | S13 | AC-S13-1 | backend/features/customer_impact | backend/features/customer_impact/tests/test_impact_totals.py::deduplicates_payments_within_provider |
| R15 | FR-22 | S13 | AC-S13-2 | backend/features/customer_impact | backend/features/customer_impact/tests/test_impact_totals.py::keeps_different_provider_payments_distinct |
| R15 | FR-22 | S13 | AC-S13-3 | backend/features/customer_impact | backend/features/customer_impact/tests/test_impact_totals.py::separates_currency_order_value_and_refunds |
| R15 | FR-22 | S13 | AC-S13-4 | backend/features/customer_impact | backend/features/customer_impact/tests/test_impact_totals.py::extracts_verified_provider_fields |
| R16, R24 | FR-23, NFR-5 | S14 | AC-S14-1 | backend/features/event_history | backend/features/event_history/tests/test_event_search.py::searches_supported_identifiers_and_filters |
| R16, R24 | FR-23, NFR-5 | S14 | AC-S14-2 | backend/features/event_history | backend/features/event_history/tests/test_event_search.py::paginates_ten_thousand_events_stably |
| R16, R24 | FR-23, NFR-5 | S14 | AC-S14-3 | backend/features/event_history | backend/features/event_history/tests/test_event_search.py::validates_search_and_returns_empty_results |
| R17, R32 | FR-24, NFR-12 | S15 | AC-S15-1 | backend/features/connections | backend/features/connections/tests/test_connection_setup.py::creates_and_lists_connections |
| R17, R32 | FR-24, NFR-12 | S15 | AC-S15-2 | backend/features/connections | backend/features/connections/tests/test_connection_setup.py::validates_connections_and_route_uniqueness |
| R17, R32 | FR-24, NFR-12 | S15 | AC-S15-3 | backend/features/connections | backend/features/connections/tests/test_connection_setup.py::applies_route_changes_only_to_future_ingest |
| R26 | FR-25, NFR-6 | S16 | AC-S16-1 | backend/features/connections | backend/features/connections/tests/test_destination_security.py::rejects_prohibited_address_forms |
| R26 | FR-25, NFR-6 | S16 | AC-S16-2 | backend/features/connections | backend/features/connections/tests/test_destination_security.py::pins_validated_destination_resolution |
| R26 | FR-25, NFR-6 | S16 | AC-S16-3 | backend/features/connections | backend/features/connections/tests/test_destination_security.py::restricts_builtin_exceptions_to_seeded_receivers |
| R18 | FR-26 | S17 | AC-S17-1 | backend/features/simulator | backend/features/simulator/tests/test_sample_events.py::sends_all_provider_samples_through_real_ingest |
| R18 | FR-26 | S17 | AC-S17-2 | backend/features/simulator | backend/features/simulator/tests/test_sample_events.py::reports_sample_validation_and_partial_failure |
| R19, R5 | FR-27, FR-28 | S18 | AC-S18-1 | backend/features/simulator | backend/features/simulator/tests/test_receiver_modes.py::applies_receiver_changes_on_the_next_attempt |
| R19, R5 | FR-27, FR-28 | S18 | AC-S18-2 | backend/features/simulator | backend/features/simulator/tests/test_receiver_modes.py::scales_only_the_confirmed_demo_clocks |
| R19, R5 | FR-27, FR-28 | S18 | AC-S18-3 | backend/features/simulator | backend/features/simulator/tests/test_receiver_modes.py::expires_unprobed_fast_mode_work_at_four_minutes |
| R19, R5 | FR-27, FR-28 | S18 | AC-S18-4 | backend/features/simulator | backend/features/simulator/tests/test_receiver_modes.py::demonstrates_a_fast_dead_delivery_without_a_global_claim |
| R20, R25 | FR-29, NFR-6 | S19 | AC-S19-1 | backend/features/demo_access | backend/features/demo_access/tests/test_demo_sessions.py::establishes_a_secure_demo_session |
| R20, R25 | FR-29, NFR-6 | S19 | AC-S19-2 | backend/features/demo_access | backend/features/demo_access/tests/test_demo_sessions.py::rejects_invalid_sessions_and_csrf |
| R20, R25 | FR-29, NFR-6 | S19 | AC-S19-3 | backend/features/demo_access | backend/features/demo_access/tests/test_demo_sessions.py::enforces_limits_without_blocking_acceptance_load |
| R20, R25 | FR-29, NFR-6 | S19 | AC-S19-4 | backend/features/demo_access | backend/features/demo_access/tests/test_demo_sessions.py::walks_session_transitions_and_rejects_invalid_sequences |
| R20 | FR-30 | S20 | AC-S20-1 | backend/features/simulator | backend/features/simulator/tests/test_demo_reset.py::restores_sample_setup_and_clears_activity |
| R20 | FR-30 | S20 | AC-S20-2 | backend/features/simulator | backend/features/simulator/tests/test_demo_reset.py::serializes_reset_against_active_work |
| R20 | FR-30 | S20 | AC-S20-3 | backend/features/simulator | backend/features/simulator/tests/test_demo_reset.py::walks_simulator_transitions_and_reset_guards |
| R21 | FR-31 | S21 | AC-S21-1 | frontend/src/features/attention | frontend/src/features/attention/tests/home.behavior.test.tsx::prioritizes_attention_and_preserves_dead_work |
| R21 | FR-31 | S21 | AC-S21-2 | frontend/src/features/attention | frontend/src/features/attention/tests/home.behavior.test.tsx::shows_the_correct_home_empty_state |
| R22, R23, R34 | FR-32, NFR-8, NFR-9 | S22 | AC-S22-1 | frontend/src/features | frontend/tests/main-flows.spec.ts::renders_loading_empty_and_error_states |
| R22, R23, R34 | FR-32, NFR-8, NFR-9 | S22 | AC-S22-2 | frontend/src/features | frontend/tests/main-flows.spec.ts::refreshes_lists_through_query_ownership |
| R22, R23, R34 | FR-32, NFR-8, NFR-9 | S22 | AC-S22-3 | frontend/src/features | frontend/tests/main-flows.spec.ts::supports_phone_keyboard_and_two_click_impact |
| R22, R23, R34 | FR-32, NFR-8, NFR-9 | S22 | AC-S22-4 | frontend/src/features | frontend/tests/main-flows.spec.ts::renders_long_payloads_safely |
| R22, R23, R34 | FR-32, NFR-8, NFR-9 | S22 | AC-S22-5 | frontend/src/features | frontend/tests/main-flows.spec.ts::walks_screen_query_transitions |
| R27 | FR-33, NFR-7 | S23 | AC-S23-1 | backend/features/retention | backend/features/retention/tests/test_body_retention.py::preserves_bodies_until_every_delivery_is_terminal |
| R27 | FR-33, NFR-7 | S23 | AC-S23-2 | backend/features/retention | backend/features/retention/tests/test_body_retention.py::expires_bodies_thirty_days_after_all_terminal |
| R27 | FR-33, NFR-7 | S23 | AC-S23-3 | backend/features/retention | backend/features/retention/tests/test_body_retention.py::restarts_retention_after_reopened_work |
| R27 | FR-33, NFR-7 | S23 | AC-S23-4 | backend/features/retention | backend/features/retention/tests/test_body_retention.py::preserves_unrouted_event_bodies |
| R28, R29 | FR-34, FR-35, NFR-7, NFR-10 | S24 | AC-S24-1 | backend/features/operations | backend/features/operations/tests/test_service_health.py::reports_database_and_worker_health_boundaries |
| R28, R29 | FR-34, FR-35, NFR-7, NFR-10 | S24 | AC-S24-2 | backend/features/operations | backend/features/operations/tests/test_service_health.py::warns_at_the_storage_threshold |
| R28, R29 | FR-34, FR-35, NFR-7, NFR-10 | S24 | AC-S24-3 | backend/features/operations | backend/features/operations/tests/test_service_health.py::refuses_acknowledgement_when_storage_cannot_write |
| R30, R31, R33 | FR-36, NFR-11 | S25 | AC-S25-1 | deployment | deployment/tests/test_deployment_contract.py::uses_only_the_specified_runtime_architecture |
| R30, R31, R33 | FR-36, NFR-11 | S25 | AC-S25-2 | deployment | deployment/tests/test_deployment_contract.py::documents_and_exercises_gateway_outage_recovery |
| R30, R31, R33 | FR-36, NFR-11 | S25 | AC-S25-3 | deployment | deployment/tests/test_deployment_contract.py::keeps_the_approved_single_store_scope |
| R24, R34 | NFR-1, NFR-2, NFR-3, NFR-13 | S26 | AC-S26-1 | acceptance | acceptance/tests/test_reliability_demonstration.py::measures_the_confirmed_burst_workload |
| R24, R34 | NFR-1, NFR-2, NFR-3, NFR-13 | S26 | AC-S26-2 | acceptance | acceptance/tests/test_reliability_demonstration.py::completes_the_reliability_demo_under_five_minutes |
| R13, R35 | FR-17, FR-18, FR-19, FR-37 | S27 | AC-S27-1 | frontend/src/features/recovery | frontend/src/features/recovery/state/tests/recoveryMachine.test.ts::walks_every_recovery_transition_and_rejects_invalid_commands |
| R13, R35 | FR-17, FR-18, FR-19, FR-37 | S27 | AC-S27-2 | frontend/src/features/recovery | frontend/src/features/recovery/state/tests/recoveryMachine.test.ts::requires_review_after_cancel_or_expired_preview |

## Enforcement traceability

| Constraint | Deliberate violation | Check and test file |
| --- | --- | --- |
| No source comments or docstrings | Add each comment form to a temporary fixture | tooling/tests/test_source_comment_policy.py |
| No suppression directives | Add eslint-disable, noqa, type-ignore and equivalent bypasses | tooling/tests/test_suppression_policy.py |
| Product useEffect restriction | Direct, aliased, namespace and re-exported imports outside shared/hooks | tooling/tests/test_frontend_api_policy.py |
| No frontend scheduling workarounds | setTimeout, setInterval, requestAnimationFrame or requestIdleCallback, including aliases and globals | tooling/tests/test_frontend_api_policy.py |
| Public feature interfaces only | Import a sibling internal module directly or dynamically | tooling/tests/test_feature_boundaries.py |
| Shared has at least two feature consumers | Create an orphan or single-consumer shared/core module | tooling/tests/test_shared_consumers.py |
| Small files and simple functions | Exceed 300 lines or cyclomatic complexity eight | tooling/tests/test_structure_limits.py |
| Strict types | Add an implicit any or untyped Python function | tooling/tests/test_strict_type_configuration.py |
| CI runs all checks | Remove lint, format, types, tests, or policy self-tests from the workflow | tooling/tests/test_continuous_integration_contract.py |
| State transitions are exhaustive | Add an unhandled state/event or omit a specified transition test | backend/features/delivery/tests/test_transition_coverage.py and frontend/src/features/recovery/state/tests/recoveryMachine.test.ts |

## Additional evidence and implementation order

- Automated usability evidence: S22. Human evidence: observed first-use session described in 02-stories.md; recorded at acceptance, not fabricated in advance.
- External monitor evidence: deployed monitor configuration and an intentionally unhealthy /health exercise, in addition to AC-S24-1.
- First product slices after approval and enforcement: S1–S2 ingest, then S3–S6 delivery and worker recovery. Incident hooks needed by transitions follow S7–S8. Remaining stories retain their full scope.
- The final check must compare this matrix with actual discovered test identifiers. A planned path does not satisfy the definition of done. Missing implementation or test coverage blocks completion.
