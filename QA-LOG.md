# QA-LOG 2026-12-27T09:54:01Z python Python 3.12.3

## csv-cleaner
test_demo_rows (test_csv_cleaner.Clean.test_demo_rows) ... ok
test_empty (test_edge_cases.Edge.test_empty) ... ok
test_formula_injection_escaped (test_edge_cases.Edge.test_formula_injection_escaped) ... ok
test_missing_key_rows_not_deduped (test_edge_cases.Edge.test_missing_key_rows_not_deduped) ... ok
test_nan_inf_price_invalid (test_edge_cases.Edge.test_nan_inf_price_invalid) ... ok
test_none_values_and_extra_cols (test_edge_cases.Edge.test_none_values_and_extra_cols) ... ok
test_zero_price_ok (test_edge_cases.Edge.test_zero_price_ok) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.001s

OK
exit=0

## api-validator
test_demo_config_summary (test_api_validator.TestEndpoints.test_demo_config_summary) ... ok
test_expected_404_passes (test_api_validator.TestEndpoints.test_expected_404_passes) ... ok
test_health_passes (test_api_validator.TestEndpoints.test_health_passes) ... ok
test_post_body_echo (test_api_validator.TestEndpoints.test_post_body_echo) ... ok
test_unreachable_host_fails_not_crashes (test_api_validator.TestEndpoints.test_unreachable_host_fails_not_crashes) ... ok
test_wrong_field_fails (test_api_validator.TestEndpoints.test_wrong_field_fails) ... ok
test_list_index (test_api_validator.TestGetPath.test_list_index) ... ok
test_missing (test_api_validator.TestGetPath.test_missing) ... ok
test_nested_dict (test_api_validator.TestGetPath.test_nested_dict) ... ok
test_bad_config_no_crash (test_edge_cases.Edge.test_bad_config_no_crash) ... ok
test_bool_int_strict (test_edge_cases.Edge.test_bool_int_strict) ... ok
test_file_scheme_refused (test_edge_cases.Edge.test_file_scheme_refused) ... ok
test_get_path_edges (test_edge_cases.Edge.test_get_path_edges) ... ok
test_missing_url_no_crash (test_edge_cases.Edge.test_missing_url_no_crash) ... ok
test_unreachable_host_fails_not_crashes (test_edge_cases.Edge.test_unreachable_host_fails_not_crashes) ... ok

----------------------------------------------------------------------
Ran 15 tests in 0.544s

OK
exit=0

## webhook-tester
test_concurrent_duplicates_processed_once (test_edge_cases.Edge.test_concurrent_duplicates_processed_once) ... ok
test_empty_secret_rejected (test_edge_cases.Edge.test_empty_secret_rejected) ... ok
test_invalid_json_and_empty_body (test_edge_cases.Edge.test_invalid_json_and_empty_body) ... ok
test_non_ascii_signature_no_crash (test_edge_cases.Edge.test_non_ascii_signature_no_crash) ... ok
test_non_dict_payload_no_crash (test_edge_cases.Edge.test_non_dict_payload_no_crash) ... ok
test_unhashable_id_and_string_seq (test_edge_cases.Edge.test_unhashable_id_and_string_seq) ... ok
test_bad_signature_rejected (test_webhook_tester.TestReceiver.test_bad_signature_rejected) ... ok
test_duplicate_acknowledged_not_reprocessed (test_webhook_tester.TestReceiver.test_duplicate_acknowledged_not_reprocessed) ... ok
test_missing_signature_rejected (test_webhook_tester.TestReceiver.test_missing_signature_rejected) ... ok
test_out_of_order_flagged_but_processed (test_webhook_tester.TestReceiver.test_out_of_order_flagged_but_processed) ... ok
test_report_counts (test_webhook_tester.TestReceiver.test_report_counts) ... ok
test_tampered_body_rejected (test_webhook_tester.TestReceiver.test_tampered_body_rejected) ... ok
test_valid_event_processed (test_webhook_tester.TestReceiver.test_valid_event_processed) ... ok

----------------------------------------------------------------------
Ran 13 tests in 0.005s

OK
exit=0

## schema-validator
test_circular_ref_no_hang (test_edge_cases.Edge.test_circular_ref_no_hang) ... ok
test_deep_nesting_no_crash (test_edge_cases.Edge.test_deep_nesting_no_crash) ... ok
test_empty_and_null (test_edge_cases.Edge.test_empty_and_null) ... ok
test_enum_bool_int_distinct (test_edge_cases.Edge.test_enum_bool_int_distinct) ... ok
test_invalid_pattern_reported_not_crash (test_edge_cases.Edge.test_invalid_pattern_reported_not_crash) ... ok
test_ipv4_range (test_edge_cases.Edge.test_ipv4_range) ... ok
test_multiple_of_zero (test_edge_cases.Edge.test_multiple_of_zero) ... ok
test_unresolvable_ref (test_edge_cases.Edge.test_unresolvable_ref) ... ok
test_unsupported_keyword_flagged_not_silent (test_edge_cases.Unsupported.test_unsupported_keyword_flagged_not_silent) ... ok
test_combinators_and_ref (test_schema_validator.TestValidator.test_combinators_and_ref) ... ok
test_enum_minimum_additional (test_schema_validator.TestValidator.test_enum_minimum_additional) ... ok
test_missing_required_and_path (test_schema_validator.TestValidator.test_missing_required_and_path) ... ok
test_nested_array_and_format_paths (test_schema_validator.TestValidator.test_nested_array_and_format_paths) ... ok
test_type_union_and_bool_not_int (test_schema_validator.TestValidator.test_type_union_and_bool_not_int) ... ok
test_valid (test_schema_validator.TestValidator.test_valid) ... ok

----------------------------------------------------------------------
Ran 15 tests in 0.005s

OK
exit=0

## docs-auditor
test_clean_scores_100 (test_docs_auditor.TestAuditor.test_clean_scores_100) ... ok
test_code_block_content_ignored (test_docs_auditor.TestAuditor.test_code_block_content_ignored) ... ok
test_dirty_findings (test_docs_auditor.TestAuditor.test_dirty_findings) ... ok
test_existing_relative_link_ok (test_docs_auditor.TestAuditor.test_existing_relative_link_ok) ... ok
test_unclosed_fence_and_missing_h1 (test_docs_auditor.TestAuditor.test_unclosed_fence_and_missing_h1) ... ok
test_empty_doc (test_edge_cases.Edge.test_empty_doc) ... ok
test_fence_with_info_string (test_edge_cases.Edge.test_fence_with_info_string) ... ok
test_inline_code_no_false_positive (test_edge_cases.Edge.test_inline_code_no_false_positive) ... ok
test_missing_file_exit_2 (test_edge_cases.Edge.test_missing_file_exit_2) ... error: cannot audit /nonexistent/x.md: [Errno 2] No such file or directory: '/nonexistent/x.md'
ok
test_unclosed_fence_and_score_floor (test_edge_cases.Edge.test_unclosed_fence_and_score_floor) ... ok
test_url_encoded_link (test_edge_cases.Edge.test_url_encoded_link) ... ok

----------------------------------------------------------------------
Ran 11 tests in 0.002s

OK
exit=0

## demos
}

SELFTEST PASSED

4/5 endpoints passed, 1 failed
{"input_rows": 5, "issues": {"duplicate": 1, "missing:name": 1, "invalid_price": 2, "formula_escaped": 1}, "flagged": [{"row": 3, "issue": "duplicate of row 2 (key=A1)"}, {"row": 4, "issue": "missing name"}, {"row": 4, "issue": "invalid price '-3'"}, {"row": 5, "issue": "invalid price 'abc'"}], "output_rows": 4}
INVALID: 5 error(s)
  $.id: 'not-a-uuid' does not match pattern '^[0-9a-f-]{36}$' [pattern]
  $.title: length 2 < minLength 3 [minLength]
  $.budgetUsdc: -5 < minimum 0 [minimum]
  $.status: must be one of ['open', 'assigned', 'done'], got 'bogus' [enum]
  $.extra: additional property 'extra' not allowed [additionalProperties]
schema demo exit=1 (1=invalid as designed)
== docs-auditor/demo.md: score 67/100, 6 finding(s)
  [WARNING] line 3: heading level jumps from H1 to H3 (heading-skip)
  [ERROR] line 5: relative target 'nope.md' does not exist (broken-link)
  [WARNING] line 5: image 'diagram.png' has no alt text (img-alt)
  [ERROR] line 5: relative target 'diagram.png' does not exist (broken-link)
  [WARNING] line 7: fenced code block without language tag (code-lang)
  [INFO] line 11: leftover marker: 'TODO: write the rest.' (todo)
docs demo exit=1 (1=errors as designed)
