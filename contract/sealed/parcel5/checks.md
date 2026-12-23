# Sealed checks parcel 5

| ID | Kind | Fixture | Case | Assert |
|---|---|---|---|---|
| P5-001 | constants.table | constants.json | constants.table | candidate constants equal the sealed table |
| P5-002 | errors.taxonomy | errors.json | error.encoding | candidate StorageError code and message match the oracle strings |
| P5-003 | errors.taxonomy | errors.json | error.crypto | candidate StorageError code and message match the oracle strings |
| P5-004 | errors.taxonomy | errors.json | error.counter_exhausted | candidate StorageError code and message match the oracle strings |
| P5-005 | errors.taxonomy | errors.json | error.missing_key | candidate StorageError code and message match the oracle strings |
| P5-006 | keys.prekey_encode | keys.json | prekey.encode | key record codec matches oracle bytes or typed error |
| P5-007 | keys.prekey_decode | keys.json | prekey.decode | key record codec matches oracle bytes or typed error |
| P5-008 | keys.prekey_decode | keys.json | prekey.decode_tagged_public | key record codec matches oracle bytes or typed error |
| P5-009 | keys.prekey_decode_error | keys.json | prekey.decode_missing_private | key record codec matches oracle bytes or typed error |
| P5-010 | keys.prekey_decode_error | keys.json | prekey.decode_short_public | key record codec matches oracle bytes or typed error |
| P5-011 | keys.signed_encode | keys.json | signed.encode | key record codec matches oracle bytes or typed error |
| P5-012 | keys.signed_encode | keys.json | signed.encode_zero_timestamp | key record codec matches oracle bytes or typed error |
| P5-013 | keys.signed_decode | keys.json | signed.decode | key record codec matches oracle bytes or typed error |
| P5-014 | keys.signed_decode | keys.json | signed.decode_no_timestamp | key record codec matches oracle bytes or typed error |
| P5-015 | keys.signed_decode_error | keys.json | signed.decode_varint_timestamp | key record codec matches oracle bytes or typed error |
| P5-016 | keys.signed_decode_error | keys.json | signed.decode_short_signature | key record codec matches oracle bytes or typed error |
| P5-017 | keys.identity_encode | keys.json | identity.encode | key record codec matches oracle bytes or typed error |
| P5-018 | keys.identity_decode | keys.json | identity.decode | key record codec matches oracle bytes or typed error |
| P5-019 | keys.identity_decode | keys.json | identity.decode_raw_public | key record codec matches oracle bytes or typed error |
| P5-020 | keys.identity_decode_error | keys.json | identity.decode_33_wrong_prefix | key record codec matches oracle bytes or typed error |
| P5-021 | message_keys.encode | message_keys.json | mk.encode_seed | message key encode from a constructed value matches the oracle canonical bytes |
| P5-022 | message_keys.encode | message_keys.json | mk.encode_derived | message key encode from a constructed value matches the oracle canonical bytes |
| P5-023 | message_keys.encode | message_keys.json | mk.encode_stored | message key encode from a constructed value matches the oracle canonical bytes |
| P5-024 | message_keys.eq | message_keys.json | mk.eq_seed_derived_expanded | message_key_eq follows canonical material equality |
| P5-025 | message_keys.eq | message_keys.json | mk.eq_seed_stored_valid | message_key_eq follows canonical material equality |
| P5-026 | message_keys.eq | message_keys.json | mk.eq_derived_stored_bad_seed_material | message_key_eq follows canonical material equality |
| P5-027 | message_keys.eq | message_keys.json | mk.eq_seed_different_index | message_key_eq follows canonical material equality |
| P5-028 | chains.encode | chains.json | chain.encode_sender | chain encode matches oracle submessage bytes |
| P5-029 | chains.encode | chains.json | chain.encode_receiver | chain encode matches oracle submessage bytes |
| P5-030 | chains.encode | chains.json | chain.encode_exhausted | chain encode matches oracle submessage bytes |
| P5-031 | chains.decode | chains.json | chain.decode_position_last_values | chain decode matches oracle interpretation or typed error |
| P5-032 | chains.decode_error | chains.json | chain.decode_position_bad_key | chain decode matches oracle interpretation or typed error |
| P5-033 | chains.decode | chains.json | chain.decode_no_position | chain decode matches oracle interpretation or typed error |
| P5-034 | chains.decode | chains.json | chain.decode_index_only_position | chain decode matches oracle interpretation or typed error |
| P5-035 | chains.decode | chains.json | chain.decode_last_position_only | chain decode matches oracle interpretation or typed error |
| P5-036 | chains.decode | chains.json | chain.decode_sender_private_empty | chain decode matches oracle interpretation or typed error |
| P5-037 | chains.decode_error | chains.json | chain.decode_sender_private_short | chain decode matches oracle interpretation or typed error |
| P5-038 | chains.decode | chains.json | chain.decode_receiver_private_ignored | chain decode matches oracle interpretation or typed error |
| P5-039 | chains.decode | chains.json | chain.decode_skipped_and_limit | chain decode matches oracle interpretation or typed error |
| P5-040 | chains.step | chains.json | chain.step | step_chain returns the seed form and advances key and index |
| P5-041 | chains.step | chains.json | chain.step_exhausted | step_chain on an exhausted chain fails with MissingKey |
| P5-042 | chains.step | chains.json | chain.step_counter_exhausted | step_chain at u32 max fails with CounterExhausted |
| P5-043 | sessions.encode | sessions.json | session.encode_full | session state encode matches oracle bytes |
| P5-044 | sessions.encode | sessions.json | session.encode_minimal | session state encode matches oracle bytes |
| P5-045 | sessions.encode | sessions.json | session.encode_alice_raw | session state encode matches oracle bytes |
| P5-046 | sessions.encode | sessions.json | session.encode_no_sender_no_exchange | session state encode matches oracle bytes |
| P5-047 | sessions.decode | sessions.json | session.decode_minimal | session state decode matches oracle fields and canonical re-encode |
| P5-048 | sessions.decode | sessions.json | session.decode_crafted_duplicates_unknown | session state decode matches oracle fields and canonical re-encode |
| P5-049 | sessions.decode | sessions.json | session.decode_alice_raw_tagged_false | session state decode matches oracle fields and canonical re-encode |
| P5-050 | sessions.decode | sessions.json | session.decode_pending_exchange_valid | session state decode matches oracle fields and canonical re-encode |
| P5-051 | sessions.decode_error | sessions.json | session.decode_pending_exchange_invalid | session state decode fails with the oracle typed error |
| P5-052 | sessions.decode | sessions.json | session.decode_pending_negative_signed_id | session state decode matches oracle fields and canonical re-encode |
| P5-053 | sessions.decode_error | sessions.json | session.decode_pending_signed_id_wrong_wire | session state decode fails with the oracle typed error |
| P5-054 | sessions.decode | sessions.json | session.decode_six_receivers | session state decode matches oracle fields and canonical re-encode |
| P5-055 | sessions.decode | sessions.json | session.decode_duplicate_sender_last | session state decode matches oracle fields and canonical re-encode |
| P5-056 | sessions.decode_error | sessions.json | session.error_missing_local | session state decode fails with the oracle typed error |
| P5-057 | sessions.decode_error | sessions.json | session.error_local_wrong_wire | session state decode fails with the oracle typed error |
| P5-058 | sessions.decode_error | sessions.json | session.error_root_short | session state decode fails with the oracle typed error |
| P5-059 | sessions.decode_error | sessions.json | session.error_version_u32_overflow | session state decode fails with the oracle typed error |
| P5-060 | sessions.decode_error | sessions.json | session.error_field_zero | session state decode fails with the oracle typed error |
| P5-061 | sessions.decode_error | sessions.json | session.error_wire_type_3 | session state decode fails with the oracle typed error |
| P5-062 | sessions.decode_error | sessions.json | session.error_truncated_field | session state decode fails with the oracle typed error |
| P5-063 | sessions.decode_error | sessions.json | session.error_varint_overflow | session state decode fails with the oracle typed error |
| P5-064 | sessions.decode_error | sessions.json | session.error_truncated_varint | session state decode fails with the oracle typed error |
| P5-065 | sessions.decode_error | sessions.json | session.error_field_budget | session state decode fails with the oracle typed error |
| P5-066 | records.encode | records.json | record.encode_verbatim_archives | session record encode matches oracle bytes with archives verbatim |
| P5-067 | records.encode | records.json | record.encode_archive_only | session record encode matches oracle bytes with archives verbatim |
| P5-068 | records.encode | records.json | record.encode_incarnation_override | session record encode matches oracle bytes with archives verbatim |
| P5-069 | records.encode | records.json | record.encode_ceiling_zero_omitted | session record encode matches oracle bytes with archives verbatim |
| P5-070 | records.encode | records.json | record.encode_empty | session record encode matches oracle bytes with archives verbatim |
| P5-071 | records.decode | records.json | record.decode_verbatim_archive | session record decode, burn and verbatim archives match the oracle |
| P5-072 | records.decode | records.json | record.decode_empty_input | session record decode, burn and verbatim archives match the oracle |
| P5-073 | records.decode | records.json | record.decode_archive_only | session record decode, burn and verbatim archives match the oracle |
| P5-074 | records.decode | records.json | record.decode_40_archives_bad_41st_ignored | session record decode, burn and verbatim archives match the oracle |
| P5-075 | records.decode_error | records.json | record.decode_retained_bad_archive | session record decode fails with the oracle typed error |
| P5-076 | records.decode | records.json | record.burn_untrusted_gap3 | session record decode, burn and verbatim archives match the oracle |
| P5-077 | records.decode | records.json | record.live_token_no_burn | session record decode, burn and verbatim archives match the oracle |
| P5-078 | records.decode | records.json | record.wrong_live_token_burns | session record decode, burn and verbatim archives match the oracle |
| P5-079 | records.decode | records.json | record.two_tokens_untrusted | session record decode, burn and verbatim archives match the oracle |
| P5-080 | records.decode | records.json | record.short_token_no_ceiling_progress | session record decode, burn and verbatim archives match the oracle |
| P5-081 | records.decode | records.json | record.varint_token_untrusted | session record decode, burn and verbatim archives match the oracle |
| P5-082 | records.decode_error | records.json | record.duplicate_ceiling | session record decode fails with the oracle typed error |
| P5-083 | records.decode_error | records.json | record.burn_gap_too_large | session record decode fails with the oracle typed error |
| P5-084 | records.decode_error | records.json | record.burn_exhausted_missing_key | session record decode fails with the oracle typed error |
| P5-085 | records.decode | records.json | record.live_exhausted_no_burn | session record decode, burn and verbatim archives match the oracle |
| P5-086 | records.decode | records.json | record.ceiling_at_index_clears_incarnation | session record decode, burn and verbatim archives match the oracle |
| P5-087 | records.decode | records.json | record.no_sender_incarnation_kept | session record decode, burn and verbatim archives match the oracle |
| P5-088 | records.decode_error | records.json | record.ceiling_wrong_wire | session record decode fails with the oracle typed error |
| P5-089 | sender_records.encode | sender_records.json | sender.encode_two_states_legacy | sender record encode matches oracle bytes |
| P5-090 | sender_records.encode | sender_records.json | sender.encode_no_private | sender record encode matches oracle bytes |
| P5-091 | sender_records.decode | sender_records.json | sender.decode_two_states | sender record decode and burn match the oracle |
| P5-092 | sender_records.decode | sender_records.json | sender.decode_five_states_bad_sixth_ignored | sender record decode and burn match the oracle |
| P5-093 | sender_records.decode_error | sender_records.json | sender.decode_retained_bad_state | sender record decode fails with the oracle typed error |
| P5-094 | sender_records.decode | sender_records.json | sender.decode_signing_private_short_none | sender record decode and burn match the oracle |
| P5-095 | sender_records.decode_error | sender_records.json | sender.decode_signing_private_varint_none | sender record decode fails with the oracle typed error |
| P5-096 | sender_records.decode | sender_records.json | sender.decode_skipped_key | sender record decode and burn match the oracle |
| P5-097 | sender_records.decode | sender_records.json | sender.decode_legacy_zero | sender record decode and burn match the oracle |
| P5-098 | sender_records.decode_error | sender_records.json | sender.decode_legacy_invalid | sender record decode fails with the oracle typed error |
| P5-099 | sender_records.decode_error | sender_records.json | sender.decode_legacy_duplicate | sender record decode fails with the oracle typed error |
| P5-100 | sender_records.decode | sender_records.json | sender.burn_first_state_only | sender record decode and burn match the oracle |
| P5-101 | sender_records.decode_error | sender_records.json | sender.burn_gap_too_large | sender record decode fails with the oracle typed error |
| P5-102 | sender_records.decode | sender_records.json | sender.live_token_no_burn | sender record decode and burn match the oracle |
| P5-103 | sender_records.decode_error | sender_records.json | sender.duplicate_ceiling | sender record decode fails with the oracle typed error |
| P5-104 | archive.install | archive.json | archive.install_over_current | install archives the old current at the front and resets the reservation chain |
| P5-105 | archive.install | archive.json | archive.install_no_current | install with no current state keeps the archive list |
| P5-106 | archive.install | archive.json | archive.install_at_cap | install at 40 archives drops the oldest entry |
| P5-107 | archive.push_latest | archive.json | archive.push_latest_short | push_latest inserts at the front |
| P5-108 | archive.push_latest | archive.json | archive.push_latest_full | push_latest at 40 entries truncates to 39 then inserts |
| P5-109 | archive.materialize | archive.json | archive.materialize_gap3 | materialize burns the sender chain to the ceiling with next key steps only |
| P5-110 | archive.materialize | archive.json | archive.materialize_exhausted_noop | materialize burns the sender chain to the ceiling with next key steps only |
| P5-111 | archive.materialize | archive.json | archive.materialize_no_ceiling | materialize burns the sender chain to the ceiling with next key steps only |
| P5-112 | archive.materialize | archive.json | archive.materialize_no_sender | materialize burns the sender chain to the ceiling with next key steps only |
| P5-113 | archive.materialize | archive.json | archive.materialize_gap_too_large | materialize over a 2000 gap fails with the burn limit error |
| P5-114 | archive.promote | archive.json | archive.promote_middle | promote materializes, removes the archive and installs the candidate |
| P5-115 | archive.promote | archive.json | archive.promote_no_current | promote materializes, removes the archive and installs the candidate |
| P5-116 | archive.promote | archive.json | archive.promote_burn_error_first | promote materializes, removes the archive and installs the candidate |
| P5-117 | archive.promote | archive.json | archive.promote_index_out_of_range | promote materializes, removes the archive and installs the candidate |
| P5-118 | archive.matching_session | archive.json | archive.matching_current | matching_session returns the current state first |
| P5-119 | archive.matching_session | archive.json | archive.matching_archived_index1 | matching_session returns the first matching archive index |
| P5-120 | archive.matching_session | archive.json | archive.matching_none | matching_session returns none when no state matches |
| P5-121 | archive.matching_session | archive.json | archive.matching_decode_error_aborts | matching_session fails on an archive decode error before any match |
| P5-122 | archive.prekey_existing | archive.json | archive.prekey_current_short_circuit | prekey_existing returns the current match without decoding archives |
| P5-123 | archive.prekey_existing | archive.json | archive.prekey_archived_remote_match | prekey_existing needs version, base key and remote identity |
| P5-124 | archive.archive_candidates | archive.json | archive.candidates_with_selection | archive_candidates returns matching archive indexes in order |
| P5-125 | archive.archive_candidates | archive.json | archive.candidates_no_selection | archive_candidates with no selection returns every archive index |
| P5-126 | archive.matches_selection | archive.json | archive.selection_none_always_true | matches_selection follows the version and base key rule |
| P5-127 | archive.matches_selection | archive.json | archive.selection_match | matches_selection follows the version and base key rule |
| P5-128 | archive.matches_selection | archive.json | archive.selection_version_mismatch | matches_selection follows the version and base key rule |
| P5-129 | archive.matches_selection | archive.json | archive.selection_absent_base_false | matches_selection follows the version and base key rule |
| P5-130 | sender_names.from_parts | sender_names.json | names.from_parts_basic | sender_key_name joins the group and sender with a colon |
| P5-131 | sender_names.from_parts | sender_names.json | names.from_parts_empty | sender_key_name joins the group and sender with a colon |
| P5-132 | sender_names.from_parts | sender_names.json | names.from_parts_colon_in_sender | sender_key_name joins the group and sender with a colon |
| P5-133 | sender_names.split_at | sender_names.json | names.split_valid | sender_key_split_at validates the boundary and colon |
| P5-134 | sender_names.split_at | sender_names.json | names.split_wrong_byte | sender_key_split_at validates the boundary and colon |
| P5-135 | sender_names.split_at | sender_names.json | names.split_past_end | sender_key_split_at validates the boundary and colon |
| P5-136 | sender_names.split_at | sender_names.json | names.split_empty_group | sender_key_split_at validates the boundary and colon |
| P5-137 | sender_names.split_at | sender_names.json | names.split_empty_sender | sender_key_split_at validates the boundary and colon |
| P5-138 | sender_names.split_at | sender_names.json | names.split_no_colon | sender_key_split_at validates the boundary and colon |
| P5-139 | sender_names.split_at | sender_names.json | names.split_unicode_boundary | sender_key_split_at validates the boundary and colon |
| P5-140 | sender_names.split_at | sender_names.json | names.split_unicode_mid_char | sender_key_split_at validates the boundary and colon |
| P5-141 | storage.effect | storage.json | storage.session_absent | storage effect load and store helpers round trip through the memory layer |
| P5-142 | storage.effect | storage.json | storage.session_store_load | storage effect load and store helpers round trip through the memory layer |
| P5-143 | storage.effect | storage.json | storage.session_live_vs_plain | storage effect load and store helpers round trip through the memory layer |
| P5-144 | storage.effect | storage.json | storage.sender_store_load | storage effect load and store helpers round trip through the memory layer |
| P5-145 | storage.effect | storage.json | storage.prekey_load | storage effect load and store helpers round trip through the memory layer |
| P5-146 | storage.effect | storage.json | storage.prekey_absent | storage effect load and store helpers round trip through the memory layer |
| P5-147 | storage.effect | storage.json | storage.signed_load | storage effect load and store helpers round trip through the memory layer |
| P5-148 | storage.effect | storage.json | storage.signed_absent | storage effect load and store helpers round trip through the memory layer |
| P5-149 | storage.effect | storage.json | storage.identity_load | storage effect load and store helpers round trip through the memory layer |
| P5-150 | storage.effect | storage.json | storage.delete_session | storage effect load and store helpers round trip through the memory layer |
| P5-151 | storage.effect | storage.json | storage.kind_isolation | storage effect load and store helpers round trip through the memory layer |
| P5-152 | clock.timestamp_seconds | clock.json | clock.negative_small | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-153 | clock.timestamp_seconds | clock.json | clock.negative_seconds | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-154 | clock.timestamp_seconds | clock.json | clock.zero | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-155 | clock.timestamp_seconds | clock.json | clock.sub_second | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-156 | clock.timestamp_seconds | clock.json | clock.one_and_half | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-157 | clock.timestamp_seconds | clock.json | clock.epoch_example | signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds |
| P5-158 | invariant.random_never_traps | sessions.json | - | random and mutated stored bytes fed to every decoder produce a typed error or a decoded value, never a trap |
| P5-159 | invariant.recode_fixed_point | sessions.json | - | encode then decode then encode reaches a fixed point for a generated sample of every record kind |
| P5-160 | invariant.burn_equals_chain_step | records.json | - | the untrusted reload burn equals repeated next-key HMAC steps on the sender chain |
| P5-161 | invariant.archive_cap_order | archive.json | - | 45 push_latest inserts keep the newest 40 archives, newest first |
| P5-162 | invariant.seed_expansion_hkdf | message_keys.json | - | seed expansion equals HKDF-SHA256 with zero salt and the WhisperMessageKeys info, computed independently in the harness |
| P5-163 | invariant.clock_fixed_timestamp | clock.json | - | new_signed_pre_key under the fixed clock stamps the signed prekey record with timestamp 0 |
