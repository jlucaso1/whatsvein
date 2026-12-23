# Checks selados — parcela 0 (gerado de checks.json; não editar à mão)

Total: **420 checks**. Veredito: 100% verdes, sem exceção.

| # | id | kind | fixture/case | assert |
|---|---|---|---|---|
| 1 | P0-001 | tokens.table | tokens.json | single_byte[0..235] and double_byte[4][256] tables, dict_version and special_tags exactly as fixture; every non-empty token looks up to its own (single index | dict,index); empty/unknown lookups as fixture |
| 2 | P0-002 | tokens.consts | tokens.json | WA_CONN_HEADER, Noise pattern names (XX/IK padded 32B, XXfallback 36B) and format bytes exactly as fixture consts |
| 3 | P0-003 | binary.encode | binary_nodes.json :: node.bare_token_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 4 | P0-004 | binary.decode | binary_nodes.json :: node.bare_token_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 5 | P0-005 | binary.reencode | binary_nodes.json :: node.bare_token_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 6 | P0-006 | binary.encode | binary_nodes.json :: node.bare_unknown_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 7 | P0-007 | binary.decode | binary_nodes.json :: node.bare_unknown_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 8 | P0-008 | binary.reencode | binary_nodes.json :: node.bare_unknown_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 9 | P0-009 | binary.encode | binary_nodes.json :: node.empty_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 10 | P0-010 | binary.decode | binary_nodes.json :: node.empty_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 11 | P0-011 | binary.reencode | binary_nodes.json :: node.empty_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 12 | P0-012 | binary.encode | binary_nodes.json :: node.child_ping | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 13 | P0-013 | binary.decode | binary_nodes.json :: node.child_ping | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 14 | P0-014 | binary.reencode | binary_nodes.json :: node.child_ping | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 15 | P0-015 | binary.encode | binary_nodes.json :: node.text_token_content | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 16 | P0-016 | binary.decode | binary_nodes.json :: node.text_token_content | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 17 | P0-017 | binary.reencode | binary_nodes.json :: node.text_token_content | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 18 | P0-018 | binary.encode | binary_nodes.json :: node.text_raw_content | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 19 | P0-019 | binary.decode | binary_nodes.json :: node.text_raw_content | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 20 | P0-020 | binary.reencode | binary_nodes.json :: node.text_raw_content | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 21 | P0-021 | binary.encode | binary_nodes.json :: node.text_empty_content | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 22 | P0-022 | binary.decode | binary_nodes.json :: node.text_empty_content | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 23 | P0-023 | binary.reencode | binary_nodes.json :: node.text_empty_content | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 24 | P0-024 | binary.encode | binary_nodes.json :: node.bytes_empty_content | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 25 | P0-025 | binary.decode | binary_nodes.json :: node.bytes_empty_content | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 26 | P0-026 | binary.reencode | binary_nodes.json :: node.bytes_empty_content | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 27 | P0-027 | binary.encode | binary_nodes.json :: node.bytes_content | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 28 | P0-028 | binary.decode | binary_nodes.json :: node.bytes_content | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 29 | P0-029 | binary.reencode | binary_nodes.json :: node.bytes_content | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 30 | P0-030 | binary.encode | binary_nodes.json :: node.children_empty | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 31 | P0-031 | binary.decode | binary_nodes.json :: node.children_empty | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 32 | P0-032 | binary.reencode | binary_nodes.json :: node.children_empty | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=False as fixture |
| 33 | P0-033 | binary.encode | binary_nodes.json :: node.nested3 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 34 | P0-034 | binary.decode | binary_nodes.json :: node.nested3 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 35 | P0-035 | binary.reencode | binary_nodes.json :: node.nested3 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 36 | P0-036 | binary.encode | binary_nodes.json :: node.attr_order | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 37 | P0-037 | binary.decode | binary_nodes.json :: node.attr_order | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 38 | P0-038 | binary.reencode | binary_nodes.json :: node.attr_order | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 39 | P0-039 | binary.encode | binary_nodes.json :: node.attr_duplicate_keys | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 40 | P0-040 | binary.decode | binary_nodes.json :: node.attr_duplicate_keys | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 41 | P0-041 | binary.reencode | binary_nodes.json :: node.attr_duplicate_keys | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 42 | P0-042 | binary.encode | binary_nodes.json :: node.attr_empty_value | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 43 | P0-043 | binary.decode | binary_nodes.json :: node.attr_empty_value | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 44 | P0-044 | binary.reencode | binary_nodes.json :: node.attr_empty_value | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 45 | P0-045 | binary.encode | binary_nodes.json :: node.attr_empty_key | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 46 | P0-046 | binary.decode | binary_nodes.json :: node.attr_empty_key | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 47 | P0-047 | binary.reencode | binary_nodes.json :: node.attr_empty_key | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 48 | P0-048 | binary.encode | binary_nodes.json :: node.attr_token_values | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 49 | P0-049 | binary.decode | binary_nodes.json :: node.attr_token_values | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 50 | P0-050 | binary.reencode | binary_nodes.json :: node.attr_token_values | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 51 | P0-051 | binary.encode | binary_nodes.json :: node.unicode | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 52 | P0-052 | binary.decode | binary_nodes.json :: node.unicode | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 53 | P0-053 | binary.reencode | binary_nodes.json :: node.unicode | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 54 | P0-054 | binary.encode | binary_nodes.json :: str.nibble_even | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 55 | P0-055 | binary.decode | binary_nodes.json :: str.nibble_even | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 56 | P0-056 | binary.reencode | binary_nodes.json :: str.nibble_even | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 57 | P0-057 | binary.encode | binary_nodes.json :: str.nibble_odd | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 58 | P0-058 | binary.decode | binary_nodes.json :: str.nibble_odd | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 59 | P0-059 | binary.reencode | binary_nodes.json :: str.nibble_odd | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 60 | P0-060 | binary.encode | binary_nodes.json :: str.nibble_punct | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 61 | P0-061 | binary.decode | binary_nodes.json :: str.nibble_punct | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 62 | P0-062 | binary.reencode | binary_nodes.json :: str.nibble_punct | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 63 | P0-063 | binary.encode | binary_nodes.json :: str.nibble_single | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 64 | P0-064 | binary.decode | binary_nodes.json :: str.nibble_single | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 65 | P0-065 | binary.reencode | binary_nodes.json :: str.nibble_single | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 66 | P0-066 | binary.encode | binary_nodes.json :: str.hex_even | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 67 | P0-067 | binary.decode | binary_nodes.json :: str.hex_even | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 68 | P0-068 | binary.reencode | binary_nodes.json :: str.hex_even | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 69 | P0-069 | binary.encode | binary_nodes.json :: str.hex_odd | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 70 | P0-070 | binary.decode | binary_nodes.json :: str.hex_odd | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 71 | P0-071 | binary.reencode | binary_nodes.json :: str.hex_odd | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 72 | P0-072 | binary.encode | binary_nodes.json :: str.hex_lowercase_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 73 | P0-073 | binary.decode | binary_nodes.json :: str.hex_lowercase_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 74 | P0-074 | binary.reencode | binary_nodes.json :: str.hex_lowercase_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 75 | P0-075 | binary.encode | binary_nodes.json :: str.hex_mixed_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 76 | P0-076 | binary.decode | binary_nodes.json :: str.hex_mixed_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 77 | P0-077 | binary.reencode | binary_nodes.json :: str.hex_mixed_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 78 | P0-078 | binary.encode | binary_nodes.json :: str.digits_token_first | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 79 | P0-079 | binary.decode | binary_nodes.json :: str.digits_token_first | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 80 | P0-080 | binary.reencode | binary_nodes.json :: str.digits_token_first | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 81 | P0-081 | binary.encode | binary_nodes.json :: str.digits_nibble | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 82 | P0-082 | binary.decode | binary_nodes.json :: str.digits_nibble | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 83 | P0-083 | binary.reencode | binary_nodes.json :: str.digits_nibble | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 84 | P0-084 | binary.encode | binary_nodes.json :: str.plus_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 85 | P0-085 | binary.decode | binary_nodes.json :: str.plus_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 86 | P0-086 | binary.reencode | binary_nodes.json :: str.plus_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 87 | P0-087 | binary.encode | binary_nodes.json :: str.space_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 88 | P0-088 | binary.decode | binary_nodes.json :: str.space_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 89 | P0-089 | binary.reencode | binary_nodes.json :: str.space_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 90 | P0-090 | binary.encode | binary_nodes.json :: str.nibble_127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 91 | P0-091 | binary.decode | binary_nodes.json :: str.nibble_127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 92 | P0-092 | binary.reencode | binary_nodes.json :: str.nibble_127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 93 | P0-093 | binary.encode | binary_nodes.json :: str.nibble_128_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 94 | P0-094 | binary.decode | binary_nodes.json :: str.nibble_128_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 95 | P0-095 | binary.reencode | binary_nodes.json :: str.nibble_128_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 96 | P0-096 | binary.encode | binary_nodes.json :: str.hex_127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 97 | P0-097 | binary.decode | binary_nodes.json :: str.hex_127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 98 | P0-098 | binary.reencode | binary_nodes.json :: str.hex_127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 99 | P0-099 | binary.encode | binary_nodes.json :: str.long_200_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 100 | P0-100 | binary.decode | binary_nodes.json :: str.long_200_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 101 | P0-101 | binary.reencode | binary_nodes.json :: str.long_200_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 102 | P0-102 | binary.encode | binary_nodes.json :: str.len_255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 103 | P0-103 | binary.decode | binary_nodes.json :: str.len_255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 104 | P0-104 | binary.reencode | binary_nodes.json :: str.len_255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 105 | P0-105 | binary.encode | binary_nodes.json :: str.len_256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 106 | P0-106 | binary.decode | binary_nodes.json :: str.len_256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 107 | P0-107 | binary.reencode | binary_nodes.json :: str.len_256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 108 | P0-108 | binary.encode | binary_nodes.json :: bytes.len_255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 109 | P0-109 | binary.decode | binary_nodes.json :: bytes.len_255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 110 | P0-110 | binary.reencode | binary_nodes.json :: bytes.len_255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 111 | P0-111 | binary.encode | binary_nodes.json :: bytes.len_256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 112 | P0-112 | binary.decode | binary_nodes.json :: bytes.len_256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 113 | P0-113 | binary.reencode | binary_nodes.json :: bytes.len_256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 114 | P0-114 | binary.encode | binary_nodes.json :: bytes.len_512_pattern | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 115 | P0-115 | binary.decode | binary_nodes.json :: bytes.len_512_pattern | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 116 | P0-116 | binary.reencode | binary_nodes.json :: bytes.len_512_pattern | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 117 | P0-117 | binary.encode | binary_nodes.json :: bytes.len_1mib_minus1 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 118 | P0-118 | binary.decode | binary_nodes.json :: bytes.len_1mib_minus1 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 119 | P0-119 | binary.reencode | binary_nodes.json :: bytes.len_1mib_minus1 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 120 | P0-120 | binary.encode | binary_nodes.json :: bytes.len_1mib | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 121 | P0-121 | binary.decode | binary_nodes.json :: bytes.len_1mib | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 122 | P0-122 | binary.reencode | binary_nodes.json :: bytes.len_1mib | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 123 | P0-123 | binary.encode | binary_nodes.json :: children.254 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 124 | P0-124 | binary.decode | binary_nodes.json :: children.254 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 125 | P0-125 | binary.reencode | binary_nodes.json :: children.254 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 126 | P0-126 | binary.encode | binary_nodes.json :: children.255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 127 | P0-127 | binary.decode | binary_nodes.json :: children.255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 128 | P0-128 | binary.reencode | binary_nodes.json :: children.255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 129 | P0-129 | binary.encode | binary_nodes.json :: children.256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 130 | P0-130 | binary.decode | binary_nodes.json :: children.256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 131 | P0-131 | binary.reencode | binary_nodes.json :: children.256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 132 | P0-132 | binary.encode | binary_nodes.json :: attrs.127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 133 | P0-133 | binary.decode | binary_nodes.json :: attrs.127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 134 | P0-134 | binary.reencode | binary_nodes.json :: attrs.127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 135 | P0-135 | binary.encode | binary_nodes.json :: attrs.128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 136 | P0-136 | binary.decode | binary_nodes.json :: attrs.128 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 137 | P0-137 | binary.reencode | binary_nodes.json :: attrs.128 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 138 | P0-138 | binary.encode | binary_nodes.json :: depth.20 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 139 | P0-139 | binary.decode | binary_nodes.json :: depth.20 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 140 | P0-140 | binary.reencode | binary_nodes.json :: depth.20 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 141 | P0-141 | binary.encode | binary_nodes.json :: depth.127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 142 | P0-142 | binary.decode | binary_nodes.json :: depth.127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 143 | P0-143 | binary.reencode | binary_nodes.json :: depth.127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 144 | P0-144 | binary.encode | binary_nodes.json :: depth.128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 145 | P0-145 | binary.decode | binary_nodes.json :: depth.128 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value); decode_error as fixture |
| 146 | P0-146 | binary.reencode | binary_nodes.json :: depth.128 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=False as fixture |
| 147 | P0-147 | binary.encode | binary_nodes.json :: stanza.receipt | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 148 | P0-148 | binary.decode | binary_nodes.json :: stanza.receipt | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 149 | P0-149 | binary.reencode | binary_nodes.json :: stanza.receipt | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=False, roundtrip_bytes_stable=True as fixture |
| 150 | P0-150 | binary.encode | binary_nodes.json :: stanza.presence | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 151 | P0-151 | binary.decode | binary_nodes.json :: stanza.presence | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 152 | P0-152 | binary.reencode | binary_nodes.json :: stanza.presence | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 153 | P0-153 | binary.encode | binary_nodes.json :: stanza.chatstate | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 154 | P0-154 | binary.decode | binary_nodes.json :: stanza.chatstate | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 155 | P0-155 | binary.reencode | binary_nodes.json :: stanza.chatstate | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 156 | P0-156 | binary.encode | binary_nodes.json :: stanza.enc_fanout | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 157 | P0-157 | binary.decode | binary_nodes.json :: stanza.enc_fanout | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 158 | P0-158 | binary.reencode | binary_nodes.json :: stanza.enc_fanout | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 159 | P0-159 | binary.encode | binary_nodes.json :: node.attr_key_jid_like | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 160 | P0-160 | binary.decode | binary_nodes.json :: node.attr_key_jid_like | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 161 | P0-161 | binary.reencode | binary_nodes.json :: node.attr_key_jid_like | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 162 | P0-162 | binary.encode | binary_nodes.json :: node.tag_jid_like | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 163 | P0-163 | binary.decode | binary_nodes.json :: node.tag_jid_like | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 164 | P0-164 | binary.reencode | binary_nodes.json :: node.tag_jid_like | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 165 | P0-165 | binary.encode | binary_nodes.json :: node.content_jid_like | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 166 | P0-166 | binary.decode | binary_nodes.json :: node.content_jid_like | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 167 | P0-167 | binary.reencode | binary_nodes.json :: node.content_jid_like | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 168 | P0-168 | binary.encode | binary_nodes.json :: node.content_packed_hex | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 169 | P0-169 | binary.decode | binary_nodes.json :: node.content_packed_hex | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 170 | P0-170 | binary.reencode | binary_nodes.json :: node.content_packed_hex | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 171 | P0-171 | binary.encode | binary_nodes.json :: node.content_double_token | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 172 | P0-172 | binary.decode | binary_nodes.json :: node.content_double_token | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 173 | P0-173 | binary.reencode | binary_nodes.json :: node.content_double_token | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip_node_equal=True, roundtrip_bytes_stable=True as fixture |
| 174 | P0-174 | binary.decode_wire | binary_decode_only.json :: wire.list16_small | decode(node_bytes) == decoded exactly |
| 175 | P0-175 | binary.reencode_wire | binary_decode_only.json :: wire.list16_small | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 176 | P0-176 | binary.decode_wire | binary_decode_only.json :: wire.binary20_small_attr | decode(node_bytes) == decoded exactly |
| 177 | P0-177 | binary.reencode_wire | binary_decode_only.json :: wire.binary20_small_attr | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 178 | P0-178 | binary.decode_wire | binary_decode_only.json :: wire.binary32_small_attr | decode(node_bytes) == decoded exactly |
| 179 | P0-179 | binary.reencode_wire | binary_decode_only.json :: wire.binary32_small_attr | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 180 | P0-180 | binary.decode_wire | binary_decode_only.json :: wire.binary20_content_is_bytes | decode(node_bytes) == decoded exactly |
| 181 | P0-181 | binary.reencode_wire | binary_decode_only.json :: wire.binary20_content_is_bytes | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 182 | P0-182 | binary.decode_error | binary_decode_only.json :: wire.token0_tag | decode(node_bytes) fails with {'code': 'InvalidNode'} |
| 183 | P0-183 | binary.decode_wire | binary_decode_only.json :: wire.token0_attr_value | decode(node_bytes) == decoded exactly |
| 184 | P0-184 | binary.reencode_wire | binary_decode_only.json :: wire.token0_attr_value | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 185 | P0-185 | binary.decode_wire | binary_decode_only.json :: wire.token0_content | decode(node_bytes) == decoded exactly |
| 186 | P0-186 | binary.reencode_wire | binary_decode_only.json :: wire.token0_content | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 187 | P0-187 | binary.decode_wire | binary_decode_only.json :: wire.list_empty_attr_value | decode(node_bytes) == decoded exactly |
| 188 | P0-188 | binary.reencode_wire | binary_decode_only.json :: wire.list_empty_attr_value | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 189 | P0-189 | binary.decode_wire | binary_decode_only.json :: wire.list_empty_content | decode(node_bytes) == decoded exactly |
| 190 | P0-190 | binary.reencode_wire | binary_decode_only.json :: wire.list_empty_content | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 191 | P0-191 | binary.decode_wire | binary_decode_only.json :: wire.list8_zero_content | decode(node_bytes) == decoded exactly |
| 192 | P0-192 | binary.reencode_wire | binary_decode_only.json :: wire.list8_zero_content | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 193 | P0-193 | binary.decode_wire | binary_decode_only.json :: wire.jid_pair_empty_user | decode(node_bytes) == decoded exactly |
| 194 | P0-194 | binary.reencode_wire | binary_decode_only.json :: wire.jid_pair_empty_user | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 195 | P0-195 | binary.decode_error | binary_decode_only.json :: wire.jid_pair_unknown_server_err | decode(node_bytes) fails with {'code': 'AttrParse', 'message': 'JID_PAIR unknown server (14 bytes)'} |
| 196 | P0-196 | binary.decode_wire | binary_decode_only.json :: wire.jid_pair_legacy_server | decode(node_bytes) == decoded exactly |
| 197 | P0-197 | binary.reencode_wire | binary_decode_only.json :: wire.jid_pair_legacy_server | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 198 | P0-198 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_0_pn | decode(node_bytes) == decoded exactly |
| 199 | P0-199 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_0_pn | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 200 | P0-200 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_1_lid | decode(node_bytes) == decoded exactly |
| 201 | P0-201 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_1_lid | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 202 | P0-202 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_128_hosted | decode(node_bytes) == decoded exactly |
| 203 | P0-203 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_128_hosted | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 204 | P0-204 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_129_hosted_lid | decode(node_bytes) == decoded exactly |
| 205 | P0-205 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_129_hosted_lid | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 206 | P0-206 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_130_hosted | decode(node_bytes) == decoded exactly |
| 207 | P0-207 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_130_hosted | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 208 | P0-208 | binary.decode_wire | binary_decode_only.json :: wire.ad_domain_254_hosted | decode(node_bytes) == decoded exactly |
| 209 | P0-209 | binary.reencode_wire | binary_decode_only.json :: wire.ad_domain_254_hosted | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 210 | P0-210 | binary.decode_error | binary_decode_only.json :: wire.ad_domain_2_err | decode(node_bytes) fails with {'code': 'AttrParse', 'message': 'read_ad_jid - Invalid domain type encoding 2'} |
| 211 | P0-211 | binary.decode_error | binary_decode_only.json :: wire.ad_domain_131_err | decode(node_bytes) fails with {'code': 'AttrParse', 'message': 'read_ad_jid - Invalid domain type encoding 131'} |
| 212 | P0-212 | binary.decode_error | binary_decode_only.json :: wire.ad_domain_255_err | decode(node_bytes) fails with {'code': 'AttrParse', 'message': 'read_ad_jid - Invalid domain type encoding 255'} |
| 213 | P0-213 | binary.decode_wire | binary_decode_only.json :: wire.ad_device_zero | decode(node_bytes) == decoded exactly |
| 214 | P0-214 | binary.reencode_wire | binary_decode_only.json :: wire.ad_device_zero | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 215 | P0-215 | binary.decode_wire | binary_decode_only.json :: wire.fb_jid | decode(node_bytes) == decoded exactly |
| 216 | P0-216 | binary.reencode_wire | binary_decode_only.json :: wire.fb_jid | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 217 | P0-217 | binary.decode_error | binary_decode_only.json :: wire.fb_jid_wrong_server_err | decode(node_bytes) fails with {'code': 'InvalidNode'} |
| 218 | P0-218 | binary.decode_wire | binary_decode_only.json :: wire.interop_jid_inbound | decode(node_bytes) == decoded exactly |
| 219 | P0-219 | binary.reencode_wire | binary_decode_only.json :: wire.interop_jid_inbound | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 220 | P0-220 | binary.decode_error | binary_decode_only.json :: wire.interop_jid_wrong_server_err | decode(node_bytes) fails with {'code': 'InvalidNode'} |
| 221 | P0-221 | binary.decode_wire | binary_decode_only.json :: wire.hex_odd_pad | decode(node_bytes) == decoded exactly |
| 222 | P0-222 | binary.reencode_wire | binary_decode_only.json :: wire.hex_odd_pad | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 223 | P0-223 | binary.decode_wire | binary_decode_only.json :: wire.hex_even | decode(node_bytes) == decoded exactly |
| 224 | P0-224 | binary.reencode_wire | binary_decode_only.json :: wire.hex_even | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 225 | P0-225 | binary.decode_wire | binary_decode_only.json :: wire.hex_len0 | decode(node_bytes) == decoded exactly |
| 226 | P0-226 | binary.reencode_wire | binary_decode_only.json :: wire.hex_len0 | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 227 | P0-227 | binary.decode_wire | binary_decode_only.json :: wire.hex_len0_half | decode(node_bytes) == decoded exactly |
| 228 | P0-228 | binary.reencode_wire | binary_decode_only.json :: wire.hex_len0_half | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 229 | P0-229 | binary.decode_wire | binary_decode_only.json :: wire.nibble_odd_pad | decode(node_bytes) == decoded exactly |
| 230 | P0-230 | binary.reencode_wire | binary_decode_only.json :: wire.nibble_odd_pad | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 231 | P0-231 | binary.decode_wire | binary_decode_only.json :: wire.nibble_punct | decode(node_bytes) == decoded exactly |
| 232 | P0-232 | binary.reencode_wire | binary_decode_only.json :: wire.nibble_punct | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 233 | P0-233 | binary.decode_wire | binary_decode_only.json :: wire.nibble_pad_mid | decode(node_bytes) == decoded exactly |
| 234 | P0-234 | binary.reencode_wire | binary_decode_only.json :: wire.nibble_pad_mid | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 235 | P0-235 | binary.decode_error | binary_decode_only.json :: wire.nibble_invalid_12_hi | decode(node_bytes) fails with {'code': 'InvalidToken', 'token': 12} |
| 236 | P0-236 | binary.decode_error | binary_decode_only.json :: wire.nibble_invalid_13_lo | decode(node_bytes) fails with {'code': 'InvalidToken', 'token': 13} |
| 237 | P0-237 | binary.decode_error | binary_decode_only.json :: wire.nibble_invalid_14 | decode(node_bytes) fails with {'code': 'InvalidToken', 'token': 14} |
| 238 | P0-238 | binary.decode_wire | binary_decode_only.json :: wire.jid_pair_content | decode(node_bytes) == decoded exactly |
| 239 | P0-239 | binary.reencode_wire | binary_decode_only.json :: wire.jid_pair_content | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 240 | P0-240 | binary.decode_wire | binary_decode_only.json :: wire.ad_jid_content | decode(node_bytes) == decoded exactly |
| 241 | P0-241 | binary.reencode_wire | binary_decode_only.json :: wire.ad_jid_content | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 242 | P0-242 | binary.decode_wire | binary_decode_only.json :: wire.dict0_tag | decode(node_bytes) == decoded exactly |
| 243 | P0-243 | binary.reencode_wire | binary_decode_only.json :: wire.dict0_tag | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 244 | P0-244 | binary.decode_wire | binary_decode_only.json :: wire.dict1_tag | decode(node_bytes) == decoded exactly |
| 245 | P0-245 | binary.reencode_wire | binary_decode_only.json :: wire.dict1_tag | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 246 | P0-246 | binary.decode_wire | binary_decode_only.json :: wire.dict2_tag | decode(node_bytes) == decoded exactly |
| 247 | P0-247 | binary.reencode_wire | binary_decode_only.json :: wire.dict2_tag | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 248 | P0-248 | binary.decode_wire | binary_decode_only.json :: wire.dict3_tag | decode(node_bytes) == decoded exactly |
| 249 | P0-249 | binary.reencode_wire | binary_decode_only.json :: wire.dict3_tag | marshal(decoded) == reencode_packed byte-a-byte (canonical form, may differ from input wire) |
| 250 | P0-250 | binary.entrypoint_error | binary_errors.json :: err.empty_node_bytes | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 251 | P0-251 | binary.entrypoint_error | binary_errors.json :: err.list_empty_node | unmarshal_ref(input) fails with {'code': 'InvalidNode'} |
| 252 | P0-252 | binary.entrypoint_error | binary_errors.json :: err.list8_truncated_size | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 253 | P0-253 | binary.entrypoint_error | binary_errors.json :: err.list16_truncated_size | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 254 | P0-254 | binary.entrypoint_error | binary_errors.json :: err.list_size_no_tag | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 255 | P0-255 | binary.entrypoint_error | binary_errors.json :: err.list_empty_tag | unmarshal_ref(input) fails with {'code': 'InvalidNode'} |
| 256 | P0-256 | binary.entrypoint_error | binary_errors.json :: err.invalid_token_240_tag | unmarshal_ref(input) fails with {'code': 'InvalidToken', 'token': 240} |
| 257 | P0-257 | binary.entrypoint_error | binary_errors.json :: err.invalid_token_244_attr_value | unmarshal_ref(input) fails with {'code': 'InvalidToken', 'token': 244} |
| 258 | P0-258 | binary.entrypoint_error | binary_errors.json :: err.non_string_key | unmarshal_ref(input) fails with {'code': 'NonStringKey'} |
| 259 | P0-259 | binary.entrypoint_error | binary_errors.json :: err.attr_truncated_after_key | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 260 | P0-260 | binary.entrypoint_error | binary_errors.json :: err.attr_count_overlong | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 261 | P0-261 | binary.entrypoint_error | binary_errors.json :: err.binary8_len_exceeds | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 262 | P0-262 | binary.entrypoint_error | binary_errors.json :: err.binary20_len_exceeds | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 263 | P0-263 | binary.entrypoint_error | binary_errors.json :: err.binary32_len_exceeds | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 264 | P0-264 | binary.entrypoint_error | binary_errors.json :: err.binary20_truncated_len | unmarshal_ref(input) fails with {'code': 'UnexpectedEof'} |
| 265 | P0-265 | binary.entrypoint_error | binary_errors.json :: err.invalid_utf8_attr | unmarshal_ref(input) fails with {'code': 'InvalidUtf8', 'error_len': 1, 'valid_up_to': 0} |
| 266 | P0-266 | binary.entrypoint_error | binary_errors.json :: err.invalid_utf8_tag | unmarshal_ref(input) fails with {'code': 'InvalidUtf8', 'error_len': 1, 'valid_up_to': 0} |
| 267 | P0-267 | binary.entrypoint_error | binary_errors.json :: err.leftover_one | unmarshal_ref(input) fails with {'bytes': 1, 'code': 'LeftoverData'} |
| 268 | P0-268 | binary.entrypoint_error | binary_errors.json :: err.leftover_many | unmarshal_ref(input) fails with {'bytes': 4, 'code': 'LeftoverData'} |
| 269 | P0-269 | binary.entrypoint_error | binary_errors.json :: err.packed_with_format_byte_as_node_bytes | unmarshal_ref(input) fails with {'code': 'InvalidNode'} |
| 270 | P0-270 | binary.entrypoint_error | binary_errors.json :: err.depth_129 | unmarshal_ref(input) fails with {'code': 'MaxDepthExceeded'} |
| 271 | P0-271 | binary.entrypoint_error | binary_errors.json :: err.packed_empty | unmarshal_packed_ref(input) fails with {'code': 'EmptyData'} |
| 272 | P0-272 | binary.entrypoint_error | binary_errors.json :: err.packed_format_only | unmarshal_packed_ref(input) fails with {'code': 'EmptyData'} |
| 273 | P0-273 | binary.entrypoint_error | binary_errors.json :: err.packed_compressed_format | unmarshal_packed_ref(input) fails with {'byte': 2, 'code': 'UnexpectedFormatByte'} |
| 274 | P0-274 | binary.entrypoint_error | binary_errors.json :: err.packed_format_1 | unmarshal_packed_ref(input) fails with {'byte': 1, 'code': 'UnexpectedFormatByte'} |
| 275 | P0-275 | binary.entrypoint_ok | binary_errors.json :: ok.packed_plain | unmarshal_packed_ref(input) succeeds with output as fixture |
| 276 | P0-276 | binary.entrypoint_error | binary_errors.json :: err.check_plain_empty | check_plain_payload(input) fails with {'code': 'EmptyData'} |
| 277 | P0-277 | binary.entrypoint_error | binary_errors.json :: err.check_plain_format_only | check_plain_payload(input) fails with {'code': 'EmptyData'} |
| 278 | P0-278 | binary.entrypoint_error | binary_errors.json :: err.check_plain_compressed | check_plain_payload(input) fails with {'byte': 2, 'code': 'UnexpectedFormatByte'} |
| 279 | P0-279 | binary.entrypoint_ok | binary_errors.json :: ok.check_plain | check_plain_payload(input) succeeds with output as fixture |
| 280 | P0-280 | binary.entrypoint_ok | binary_errors.json :: ok.unpack_plain | unpack(input) succeeds with output as fixture |
| 281 | P0-281 | binary.entrypoint_ok | binary_errors.json :: ok.unpack_format_1_is_plain | unpack(input) succeeds with output as fixture |
| 282 | P0-282 | binary.entrypoint_error | binary_errors.json :: err.unpack_empty | unpack(input) fails with {'code': 'EmptyData'} |
| 283 | P0-283 | binary.entrypoint_ok | binary_errors.json :: ok.unpack_format_only_plain | unpack(input) succeeds with output as fixture |
| 284 | P0-284 | binary.entrypoint_ok | binary_errors.json :: ok.unpack_zlib | unpack(input) succeeds with output as fixture |
| 285 | P0-285 | binary.entrypoint_ok | binary_errors.json :: ok.unpack_format_3_is_compressed | unpack(input) succeeds with output as fixture |
| 286 | P0-286 | binary.entrypoint_error | binary_errors.json :: err.unpack_zlib_corrupt | unpack(input) fails with {'code': 'Zlib', 'message': 'data error'} |
| 287 | P0-287 | binary.entrypoint_error | binary_errors.json :: err.unpack_zlib_truncated | unpack(input) fails with {'code': 'Zlib', 'message': 'zlib stream truncated (no progress)'} |
| 288 | P0-288 | binary.entrypoint_error | binary_errors.json :: err.encode_children_65536 | marshal(input) fails with {'code': 'InvalidNode'} |
| 289 | P0-289 | binary.entrypoint_ok | binary_errors.json :: ok.encode_children_65535 | marshal(input) succeeds with output as fixture |
| 290 | P0-290 | jid.wire | jids.json :: jid.typed.pn | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 291 | P0-291 | jid.wire | jids.json :: jid.typed.pn_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 292 | P0-292 | jid.wire | jids.json :: jid.typed.pn_device_255 | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 293 | P0-293 | jid.encode_error | jids.json :: jid.typed.pn_device_256_err | marshal node with this JID attr fails with {'code': 'AttrParse', 'message': 'AD_JID device id out of range: 256'} |
| 294 | P0-294 | jid.wire | jids.json :: jid.typed.pn_agent_inert | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 295 | P0-295 | jid.wire | jids.json :: jid.typed.lid | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 296 | P0-296 | jid.wire | jids.json :: jid.typed.lid_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 297 | P0-297 | jid.wire | jids.json :: jid.typed.hosted | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 298 | P0-298 | jid.wire | jids.json :: jid.typed.hosted_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 299 | P0-299 | jid.wire | jids.json :: jid.typed.hosted_lid_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 300 | P0-300 | jid.wire | jids.json :: jid.typed.group | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 301 | P0-301 | jid.wire | jids.json :: jid.typed.group_legacy | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 302 | P0-302 | jid.wire | jids.json :: jid.typed.group_device_dropped | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 303 | P0-303 | jid.wire | jids.json :: jid.typed.broadcast_status | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 304 | P0-304 | jid.wire | jids.json :: jid.typed.broadcast_list | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 305 | P0-305 | jid.wire | jids.json :: jid.typed.newsletter | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 306 | P0-306 | jid.wire | jids.json :: jid.typed.bot | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 307 | P0-307 | jid.wire | jids.json :: jid.typed.bot_agent_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 308 | P0-308 | jid.wire | jids.json :: jid.typed.call | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 309 | P0-309 | jid.wire | jids.json :: jid.typed.msgr_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 310 | P0-310 | jid.wire | jids.json :: jid.typed.interop_no_integrator | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 311 | P0-311 | jid.wire | jids.json :: jid.typed.interop_integrator | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 312 | P0-312 | jid.wire | jids.json :: jid.typed.empty_user_pn | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 313 | P0-313 | jid.wire | jids.json :: jid.typed.psa | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 314 | P0-314 | jid.wire | jids.json :: jid.str.pn | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 315 | P0-315 | jid.wire | jids.json :: jid.str.pn_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 316 | P0-316 | jid.wire | jids.json :: jid.str.legacy_cus | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 317 | P0-317 | jid.wire | jids.json :: jid.str.legacy_cus_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 318 | P0-318 | jid.wire | jids.json :: jid.str.pn_agent_dropped | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 319 | P0-319 | jid.wire | jids.json :: jid.str.pn_agent_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 320 | P0-320 | jid.wire | jids.json :: jid.str.lid_dotted_user | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 321 | P0-321 | jid.wire | jids.json :: jid.str.lid_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 322 | P0-322 | jid.wire | jids.json :: jid.str.hosted_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 323 | P0-323 | jid.wire | jids.json :: jid.str.group_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 324 | P0-324 | jid.wire | jids.json :: jid.str.unknown_server | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 325 | P0-325 | jid.wire | jids.json :: jid.str.unknown_server_device | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 326 | P0-326 | jid.wire | jids.json :: jid.str.device_256 | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 327 | P0-327 | jid.wire | jids.json :: jid.str.device_alpha | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 328 | P0-328 | jid.wire | jids.json :: jid.str.underscore_agent | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 329 | P0-329 | jid.wire | jids.json :: jid.str.empty_user | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 330 | P0-330 | jid.wire | jids.json :: jid.str.empty_server | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 331 | P0-331 | jid.wire | jids.json :: jid.str.at_only | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 332 | P0-332 | jid.wire | jids.json :: jid.str.multi_at | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 333 | P0-333 | jid.wire | jids.json :: jid.str.status_broadcast | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 334 | P0-334 | jid.wire | jids.json :: jid.str.server_only | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 335 | P0-335 | jid.wire | jids.json :: jid.str.long_over_48 | marshal(input_node) == packed byte-a-byte and decode(packed) == decode_of_packed (typed vs string JID paths pinned separately) |
| 336 | P0-336 | jid.parse_display | jids.json :: jid.parse.pn | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 337 | P0-337 | jid.parse_display | jids.json :: jid.parse.legacy | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 338 | P0-338 | jid.parse_display | jids.json :: jid.parse.pn_device | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 339 | P0-339 | jid.parse_display | jids.json :: jid.parse.pn_agent | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 340 | P0-340 | jid.parse_display | jids.json :: jid.parse.pn_agent_device | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 341 | P0-341 | jid.parse_display | jids.json :: jid.parse.lid_dotted | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 342 | P0-342 | jid.parse_display | jids.json :: jid.parse.lid_device | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 343 | P0-343 | jid.parse_display | jids.json :: jid.parse.group | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 344 | P0-344 | jid.parse_display | jids.json :: jid.parse.status | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 345 | P0-345 | jid.parse_display | jids.json :: jid.parse.server_only | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 346 | P0-346 | jid.parse_display | jids.json :: jid.parse.empty_user | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 347 | P0-347 | jid.parse_display | jids.json :: jid.parse.bot_agent | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 348 | P0-348 | jid.parse_display | jids.json :: jid.parse.device_zero | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 349 | P0-349 | jid.parse_display | jids.json :: jid.parse.device_plus | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 350 | P0-350 | jid.parse_display | jids.json :: jid.parse.device_huge | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 351 | P0-351 | jid.parse_display | jids.json :: jid.parse.agent_huge | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 352 | P0-352 | jid.parse_error | jids.json :: jid.parse.unknown_server | parse_jid(input) fails: Invalid JID format: unknown server (14 bytes) |
| 353 | P0-353 | jid.parse_error | jids.json :: jid.parse.no_at_unknown | parse_jid(input) fails: Invalid JID format: unknown server (14 bytes) |
| 354 | P0-354 | jid.parse_error | jids.json :: jid.parse.empty | parse_jid(input) fails: Invalid JID format: unknown server (0 bytes) |
| 355 | P0-355 | jid.parse_display | jids.json :: jid.parse.device_alpha | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 356 | P0-356 | jid.parse_display | jids.json :: jid.parse.interop | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 357 | P0-357 | jid.parse_display | jids.json :: jid.parse.hosted_lid | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 358 | P0-358 | jid.parse_display | jids.json :: jid.parse.msgr | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 359 | P0-359 | jid.parse_display | jids.json :: jid.parse.newsletter | parse_jid(input) == parsed fields; display(parsed) == parsed.display; display round-trip flag as fixture |
| 360 | P0-360 | noise.state | noise_state.json :: noise.iv | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 361 | P0-361 | noise.state | noise_state.json :: noise.x25519_agreement | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 362 | P0-362 | noise.state | noise_state.json :: noise.init.xx_padded | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 363 | P0-363 | noise.state | noise_state.json :: noise.init.xx_unpadded | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 364 | P0-364 | noise.state | noise_state.json :: noise.init.ik | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 365 | P0-365 | noise.state | noise_state.json :: noise.init.xxfallback | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 366 | P0-366 | noise.state | noise_state.json :: noise.init.empty_pattern | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 367 | P0-367 | noise.state | noise_state.json :: noise.init.short_pattern | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 368 | P0-368 | noise.state | noise_state.json :: noise.init.long_pattern_33 | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 369 | P0-369 | noise.state | noise_state.json :: noise.init.xx_empty_prologue | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 370 | P0-370 | noise.state | noise_state.json :: noise.state_trace | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 371 | P0-371 | noise.state | noise_state.json :: noise.state_trace_decrypt_mirror | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 372 | P0-372 | noise.state | noise_state.json :: noise.state_errors | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 373 | P0-373 | noise.state | noise_state.json :: noise.cipher | replay case inputs; every recorded output/hash/salt/ciphertext/error matches fixture byte-a-byte |
| 374 | P0-374 | noise.xx.keys | noise_xx.json | X25519 public keys derived from fixed private keys match fixture keys |
| 375 | P0-375 | noise.xx.step | noise_xx.json :: step[0] | client: init XX prologue=WA_CONN_HEADER -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 376 | P0-376 | noise.xx.step | noise_xx.json :: step[1] | client: authenticate(client_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 377 | P0-377 | noise.xx.step | noise_xx.json :: step[2] | server: authenticate(client_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 378 | P0-378 | noise.xx.step | noise_xx.json :: step[3] | server: authenticate(server_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 379 | P0-379 | noise.xx.step | noise_xx.json :: step[4] | server: mix ee DH(server_eph, client_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 380 | P0-380 | noise.xx.step | noise_xx.json :: step[5] | server: encrypt(server_static_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 381 | P0-381 | noise.xx.step | noise_xx.json :: step[6] | server: mix es DH(server_static, client_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 382 | P0-382 | noise.xx.step | noise_xx.json :: step[7] | server: encrypt(cert_chain) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 383 | P0-383 | noise.xx.step | noise_xx.json :: step[8] | client: authenticate(server_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 384 | P0-384 | noise.xx.step | noise_xx.json :: step[9] | client: mix ee DH(client_eph, server_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 385 | P0-385 | noise.xx.step | noise_xx.json :: step[10] | client: decrypt(server_static) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 386 | P0-386 | noise.xx.step | noise_xx.json :: step[11] | client: mix es DH(client_eph, server_static_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 387 | P0-387 | noise.xx.step | noise_xx.json :: step[12] | client: decrypt(cert_chain) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 388 | P0-388 | noise.xx.step | noise_xx.json :: step[13] | client: encrypt(client_static_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 389 | P0-389 | noise.xx.step | noise_xx.json :: step[14] | client: mix se DH(client_static, server_eph_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 390 | P0-390 | noise.xx.step | noise_xx.json :: step[15] | client: encrypt(payload) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 391 | P0-391 | noise.xx.step | noise_xx.json :: step[16] | server: decrypt(client_static) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 392 | P0-392 | noise.xx.step | noise_xx.json :: step[17] | server: mix se DH(server_eph, client_static_pub) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 393 | P0-393 | noise.xx.step | noise_xx.json :: step[18] | server: decrypt(payload) -> hash/salt after op and output (when present) match fixture byte-a-byte |
| 394 | P0-394 | noise.xx.messages | noise_xx.json | client_hello, server_hello, client_finish protobuf bytes match fixture byte-a-byte; cert_chain plaintext and client payload as fixture |
| 395 | P0-395 | noise.xx.cert_strict | noise_xx.json | strict verify of zero-signed cert chain fails as fixture (signature check itself is parcel 2; spike must not report trusted); structural leaf.key == decrypted server static holds |
| 396 | P0-396 | noise.xx.transport | noise_xx.json :: client_to_server counter 0 | encrypt_with_counter(plaintext) == ciphertext byte-a-byte; peer decrypt returns plaintext; frame bytes match when present |
| 397 | P0-397 | noise.xx.transport | noise_xx.json :: client_to_server counter 1 | encrypt_with_counter(plaintext) == ciphertext byte-a-byte; peer decrypt returns plaintext; frame bytes match when present |
| 398 | P0-398 | noise.xx.transport | noise_xx.json :: client_to_server counter 2 | encrypt_with_counter(plaintext) == ciphertext byte-a-byte; peer decrypt returns plaintext; frame bytes match when present |
| 399 | P0-399 | noise.xx.transport | noise_xx.json :: server_to_client counter 0 | encrypt_with_counter(plaintext) == ciphertext byte-a-byte; peer decrypt returns plaintext; frame bytes match when present |
| 400 | P0-400 | noise.xx.transport | noise_xx.json :: server_to_client counter 1 | encrypt_with_counter(plaintext) == ciphertext byte-a-byte; peer decrypt returns plaintext; frame bytes match when present |
| 401 | P0-401 | noise.xx.error | noise_xx.json :: parse_server_hello_empty | fails with: Handshake response is missing required parts |
| 402 | P0-402 | noise.xx.error | noise_xx.json :: parse_server_hello_garbage | fails with: Protobuf decoding error: unexpected end of buffer |
| 403 | P0-403 | noise.xx.error | noise_xx.json :: parse_server_hello_no_server_hello | fails with: Handshake response is missing required parts |
| 404 | P0-404 | noise.xx.error | noise_xx.json :: parse_server_hello_short_ephemeral | fails with: Unexpected data length: expected 32, got 3 for server ephemeral key |
| 405 | P0-405 | noise.xx.error | noise_xx.json :: tampered_encrypted_cert | fails with: Noise protocol error: AES-GCM decryption failed |
| 406 | P0-406 | noise.xx.error | noise_xx.json :: tampered_encrypted_static | fails with: Noise protocol error: AES-GCM decryption failed |
| 407 | P0-407 | framing | framing.json :: frame.empty_no_header | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 408 | P0-408 | framing | framing.json :: frame.small_no_header | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 409 | P0-409 | framing | framing.json :: frame.small_wa_header | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 410 | P0-410 | framing | framing.json :: frame.len_256 | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 411 | P0-411 | framing | framing.json :: frame.len_0x010203 | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 412 | P0-412 | framing | framing.json :: frame.too_large | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 413 | P0-413 | framing | framing.json :: frame.decoder_fragmented | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 414 | P0-414 | framing | framing.json :: frame.decoder_coalesced | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 415 | P0-415 | framing | framing.json :: edge_routing.headers | replay case; framed bytes / decoder events (pending length, decoded frames in order) / header+used flag / error match fixture |
| 416 | P0-416 | invariant.roundtrip_generated | - | xorshift64* seed 0x9E3779B97F4A7C15, 1000 generated nodes (tags/attr keys/values from token table + raw/nibble/hex/JID-looking/unicode strings, content none|string|bytes|nodes, depth<=6, attrs<=6 incl. duplicate keys): marshal succeeds, decode(marshal(n)) re-encodes to identical packed bytes, second decode equals first decode |
| 417 | P0-417 | invariant.decode_prefixes_never_trap | - | for every binary_nodes/binary_decode_only packed/node_bytes fixture <=4096B: every strict prefix fed to decode returns Ok or typed error, never trap/panic/hang |
| 418 | P0-418 | invariant.decode_bitflips_never_trap | - | for every such fixture: each single-byte 0xFF flip fed to decode returns Ok or typed error, never trap/panic/hang; Ok results must re-encode and re-decode to themselves |
| 419 | P0-419 | invariant.noise_tamper_always_rejected | - | flipping any single byte of any noise_xx transport ciphertext or of encrypted static/cert/payload in server_hello/client_finish makes the receiving decrypt fail (AEAD), never produce plaintext |
| 420 | P0-420 | invariant.frame_decoder_splits | - | concatenated frames from framing fixtures fed at every split point yield the same decoded frame sequence as fed whole |
