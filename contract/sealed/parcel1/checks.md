# Checks selados — parcela 1 (gerado de checks.json; não editar à mão)

Total: **938 checks**. Veredito: 100% verdes, sem exceção.

| # | id | kind | fixture/case | assert |
|---|---|---|---|---|
| 1 | P1-001 | tokens.table | tokens.json | single_byte[0..255] and double_byte[4][256] exactly as fixture (null = no token); every non-empty token looks up to its own index; get_single/get_double out-of-range = none |
| 2 | P1-002 | tokens.lookups | tokens.json | index_of_token(probe) == lookup for every probe (near-miss/empty/overlong) |
| 3 | P1-003 | tokens.consts | tokens.json | dict_version, special_tags, WA header/magic, Noise pattern names, format bytes exactly as fixture |
| 4 | P1-004 | binary.encode | nodes.json :: node.bare_token_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 5 | P1-005 | binary.decode | nodes.json :: node.bare_token_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 6 | P1-006 | binary.reencode | nodes.json :: node.bare_token_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 7 | P1-007 | binary.encode | nodes.json :: node.bare_unknown_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 8 | P1-008 | binary.decode | nodes.json :: node.bare_unknown_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 9 | P1-009 | binary.reencode | nodes.json :: node.bare_unknown_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 10 | P1-010 | binary.encode | nodes.json :: node.empty_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 11 | P1-011 | binary.decode | nodes.json :: node.empty_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 12 | P1-012 | binary.reencode | nodes.json :: node.empty_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 13 | P1-013 | binary.encode | nodes.json :: node.double_token_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 14 | P1-014 | binary.decode | nodes.json :: node.double_token_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 15 | P1-015 | binary.reencode | nodes.json :: node.double_token_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 16 | P1-016 | binary.encode | nodes.json :: node.numeric_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 17 | P1-017 | binary.decode | nodes.json :: node.numeric_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 18 | P1-018 | binary.reencode | nodes.json :: node.numeric_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 19 | P1-019 | binary.encode | nodes.json :: node.hex_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 20 | P1-020 | binary.decode | nodes.json :: node.hex_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 21 | P1-021 | binary.reencode | nodes.json :: node.hex_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 22 | P1-022 | binary.encode | nodes.json :: node.jid_like_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 23 | P1-023 | binary.decode | nodes.json :: node.jid_like_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 24 | P1-024 | binary.reencode | nodes.json :: node.jid_like_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 25 | P1-025 | binary.encode | nodes.json :: node.unicode_tag | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 26 | P1-026 | binary.decode | nodes.json :: node.unicode_tag | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 27 | P1-027 | binary.reencode | nodes.json :: node.unicode_tag | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 28 | P1-028 | binary.encode | nodes.json :: node.child_ping | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 29 | P1-029 | binary.decode | nodes.json :: node.child_ping | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 30 | P1-030 | binary.reencode | nodes.json :: node.child_ping | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 31 | P1-031 | binary.encode | nodes.json :: node.nested3 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 32 | P1-032 | binary.decode | nodes.json :: node.nested3 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 33 | P1-033 | binary.reencode | nodes.json :: node.nested3 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 34 | P1-034 | binary.encode | nodes.json :: node.children_empty | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 35 | P1-035 | binary.decode | nodes.json :: node.children_empty | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 36 | P1-036 | binary.reencode | nodes.json :: node.children_empty | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 37 | P1-037 | binary.encode | nodes.json :: node.children_mixed | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 38 | P1-038 | binary.decode | nodes.json :: node.children_mixed | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 39 | P1-039 | binary.reencode | nodes.json :: node.children_mixed | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 40 | P1-040 | binary.encode | nodes.json :: content.text_token | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 41 | P1-041 | binary.decode | nodes.json :: content.text_token | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 42 | P1-042 | binary.reencode | nodes.json :: content.text_token | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 43 | P1-043 | binary.encode | nodes.json :: content.text_raw | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 44 | P1-044 | binary.decode | nodes.json :: content.text_raw | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 45 | P1-045 | binary.reencode | nodes.json :: content.text_raw | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 46 | P1-046 | binary.encode | nodes.json :: content.text_empty | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 47 | P1-047 | binary.decode | nodes.json :: content.text_empty | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 48 | P1-048 | binary.reencode | nodes.json :: content.text_empty | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 49 | P1-049 | binary.encode | nodes.json :: content.text_nibble | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 50 | P1-050 | binary.decode | nodes.json :: content.text_nibble | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 51 | P1-051 | binary.reencode | nodes.json :: content.text_nibble | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 52 | P1-052 | binary.encode | nodes.json :: content.text_hex | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 53 | P1-053 | binary.decode | nodes.json :: content.text_hex | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 54 | P1-054 | binary.reencode | nodes.json :: content.text_hex | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 55 | P1-055 | binary.encode | nodes.json :: content.text_hex_lower | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 56 | P1-056 | binary.decode | nodes.json :: content.text_hex_lower | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 57 | P1-057 | binary.reencode | nodes.json :: content.text_hex_lower | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 58 | P1-058 | binary.encode | nodes.json :: content.text_jid_like | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 59 | P1-059 | binary.decode | nodes.json :: content.text_jid_like | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 60 | P1-060 | binary.reencode | nodes.json :: content.text_jid_like | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 61 | P1-061 | binary.encode | nodes.json :: content.text_unicode | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 62 | P1-062 | binary.decode | nodes.json :: content.text_unicode | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 63 | P1-063 | binary.reencode | nodes.json :: content.text_unicode | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 64 | P1-064 | binary.encode | nodes.json :: content.bytes_empty | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 65 | P1-065 | binary.decode | nodes.json :: content.bytes_empty | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 66 | P1-066 | binary.reencode | nodes.json :: content.bytes_empty | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 67 | P1-067 | binary.encode | nodes.json :: content.bytes_all_values | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 68 | P1-068 | binary.decode | nodes.json :: content.bytes_all_values | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 69 | P1-069 | binary.reencode | nodes.json :: content.bytes_all_values | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 70 | P1-070 | binary.encode | nodes.json :: content.bytes_255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 71 | P1-071 | binary.decode | nodes.json :: content.bytes_255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 72 | P1-072 | binary.reencode | nodes.json :: content.bytes_255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 73 | P1-073 | binary.encode | nodes.json :: content.bytes_256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 74 | P1-074 | binary.decode | nodes.json :: content.bytes_256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 75 | P1-075 | binary.reencode | nodes.json :: content.bytes_256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 76 | P1-076 | binary.encode | nodes.json :: content.bytes_1m_minus1 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 77 | P1-077 | binary.decode | nodes.json :: content.bytes_1m_minus1 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 78 | P1-078 | binary.reencode | nodes.json :: content.bytes_1m_minus1 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 79 | P1-079 | binary.encode | nodes.json :: content.bytes_1m | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 80 | P1-080 | binary.decode | nodes.json :: content.bytes_1m | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 81 | P1-081 | binary.reencode | nodes.json :: content.bytes_1m | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 82 | P1-082 | binary.encode | nodes.json :: content.bytes_pattern_100k | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 83 | P1-083 | binary.decode | nodes.json :: content.bytes_pattern_100k | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 84 | P1-084 | binary.reencode | nodes.json :: content.bytes_pattern_100k | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 85 | P1-085 | binary.encode | nodes.json :: attrs.order | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 86 | P1-086 | binary.decode | nodes.json :: attrs.order | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 87 | P1-087 | binary.reencode | nodes.json :: attrs.order | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 88 | P1-088 | binary.encode | nodes.json :: attrs.duplicates | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 89 | P1-089 | binary.decode | nodes.json :: attrs.duplicates | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 90 | P1-090 | binary.reencode | nodes.json :: attrs.duplicates | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 91 | P1-091 | binary.encode | nodes.json :: attrs.empty_value | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 92 | P1-092 | binary.decode | nodes.json :: attrs.empty_value | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 93 | P1-093 | binary.reencode | nodes.json :: attrs.empty_value | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 94 | P1-094 | binary.encode | nodes.json :: attrs.empty_key | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 95 | P1-095 | binary.decode | nodes.json :: attrs.empty_key | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 96 | P1-096 | binary.reencode | nodes.json :: attrs.empty_key | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 97 | P1-097 | binary.encode | nodes.json :: attrs.token_values | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 98 | P1-098 | binary.decode | nodes.json :: attrs.token_values | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 99 | P1-099 | binary.reencode | nodes.json :: attrs.token_values | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 100 | P1-100 | binary.encode | nodes.json :: attrs.numeric_values | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 101 | P1-101 | binary.decode | nodes.json :: attrs.numeric_values | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 102 | P1-102 | binary.reencode | nodes.json :: attrs.numeric_values | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 103 | P1-103 | binary.encode | nodes.json :: attrs.unicode | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 104 | P1-104 | binary.decode | nodes.json :: attrs.unicode | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 105 | P1-105 | binary.reencode | nodes.json :: attrs.unicode | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 106 | P1-106 | binary.encode | nodes.json :: attrs.many_24 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 107 | P1-107 | binary.decode | nodes.json :: attrs.many_24 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 108 | P1-108 | binary.reencode | nodes.json :: attrs.many_24 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 109 | P1-109 | binary.encode | nodes.json :: attrs.many_127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 110 | P1-110 | binary.decode | nodes.json :: attrs.many_127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 111 | P1-111 | binary.reencode | nodes.json :: attrs.many_127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 112 | P1-112 | binary.encode | nodes.json :: attrs.many_128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 113 | P1-113 | binary.decode | nodes.json :: attrs.many_128 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 114 | P1-114 | binary.reencode | nodes.json :: attrs.many_128 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 115 | P1-115 | binary.encode | nodes.json :: attrs.max_32767 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 116 | P1-116 | binary.decode | nodes.json :: attrs.max_32767 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 117 | P1-117 | binary.reencode | nodes.json :: attrs.max_32767 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 118 | P1-118 | binary.encode_error | nodes.json :: attrs.over_32768 | marshal(input_node) fails with encode_error exactly (code + payload) |
| 119 | P1-119 | binary.encode_error | nodes.json :: attrs.max_plus_content | marshal(input_node) fails with encode_error exactly (code + payload) |
| 120 | P1-120 | binary.encode | nodes.json :: children.254 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 121 | P1-121 | binary.decode | nodes.json :: children.254 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 122 | P1-122 | binary.reencode | nodes.json :: children.254 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 123 | P1-123 | binary.encode | nodes.json :: children.255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 124 | P1-124 | binary.decode | nodes.json :: children.255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 125 | P1-125 | binary.reencode | nodes.json :: children.255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 126 | P1-126 | binary.encode | nodes.json :: children.256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 127 | P1-127 | binary.decode | nodes.json :: children.256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 128 | P1-128 | binary.reencode | nodes.json :: children.256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 129 | P1-129 | binary.encode | nodes.json :: children.65535 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 130 | P1-130 | binary.decode | nodes.json :: children.65535 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 131 | P1-131 | binary.reencode | nodes.json :: children.65535 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 132 | P1-132 | binary.encode_error | nodes.json :: children.65536 | marshal(input_node) fails with encode_error exactly (code + payload) |
| 133 | P1-133 | binary.encode | nodes.json :: str.nibble_even | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 134 | P1-134 | binary.decode | nodes.json :: str.nibble_even | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 135 | P1-135 | binary.reencode | nodes.json :: str.nibble_even | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 136 | P1-136 | binary.encode | nodes.json :: str.nibble_odd | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 137 | P1-137 | binary.decode | nodes.json :: str.nibble_odd | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 138 | P1-138 | binary.reencode | nodes.json :: str.nibble_odd | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 139 | P1-139 | binary.encode | nodes.json :: str.nibble_dash_dot | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 140 | P1-140 | binary.decode | nodes.json :: str.nibble_dash_dot | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 141 | P1-141 | binary.reencode | nodes.json :: str.nibble_dash_dot | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 142 | P1-142 | binary.encode | nodes.json :: str.nibble_127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 143 | P1-143 | binary.decode | nodes.json :: str.nibble_127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 144 | P1-144 | binary.reencode | nodes.json :: str.nibble_127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 145 | P1-145 | binary.encode | nodes.json :: str.nibble_128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 146 | P1-146 | binary.decode | nodes.json :: str.nibble_128 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 147 | P1-147 | binary.reencode | nodes.json :: str.nibble_128 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 148 | P1-148 | binary.encode | nodes.json :: str.hex_127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 149 | P1-149 | binary.decode | nodes.json :: str.hex_127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 150 | P1-150 | binary.reencode | nodes.json :: str.hex_127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 151 | P1-151 | binary.encode | nodes.json :: str.hex_128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 152 | P1-152 | binary.decode | nodes.json :: str.hex_128 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 153 | P1-153 | binary.reencode | nodes.json :: str.hex_128 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 154 | P1-154 | binary.encode | nodes.json :: str.hex_mixed_digits | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 155 | P1-155 | binary.decode | nodes.json :: str.hex_mixed_digits | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 156 | P1-156 | binary.reencode | nodes.json :: str.hex_mixed_digits | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 157 | P1-157 | binary.encode | nodes.json :: str.digits_are_nibble | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 158 | P1-158 | binary.decode | nodes.json :: str.digits_are_nibble | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 159 | P1-159 | binary.reencode | nodes.json :: str.digits_are_nibble | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 160 | P1-160 | binary.encode | nodes.json :: str.raw_255 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 161 | P1-161 | binary.decode | nodes.json :: str.raw_255 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 162 | P1-162 | binary.reencode | nodes.json :: str.raw_255 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 163 | P1-163 | binary.encode | nodes.json :: str.raw_256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 164 | P1-164 | binary.decode | nodes.json :: str.raw_256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 165 | P1-165 | binary.reencode | nodes.json :: str.raw_256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 166 | P1-166 | binary.encode | nodes.json :: str.raw_1m | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 167 | P1-167 | binary.decode | nodes.json :: str.raw_1m | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 168 | P1-168 | binary.reencode | nodes.json :: str.raw_1m | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 169 | P1-169 | binary.encode | nodes.json :: str.long_token_like | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 170 | P1-170 | binary.decode | nodes.json :: str.long_token_like | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 171 | P1-171 | binary.reencode | nodes.json :: str.long_token_like | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 172 | P1-172 | binary.encode | nodes.json :: str.jid_48 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 173 | P1-173 | binary.decode | nodes.json :: str.jid_48 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 174 | P1-174 | binary.reencode | nodes.json :: str.jid_48 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 175 | P1-175 | binary.encode | nodes.json :: str.jid_49 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 176 | P1-176 | binary.decode | nodes.json :: str.jid_49 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 177 | P1-177 | binary.reencode | nodes.json :: str.jid_49 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 178 | P1-178 | binary.encode | nodes.json :: str.at_only | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 179 | P1-179 | binary.decode_error | nodes.json :: str.at_only | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 180 | P1-180 | binary.encode | nodes.json :: str.at_server_only | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 181 | P1-181 | binary.decode | nodes.json :: str.at_server_only | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 182 | P1-182 | binary.reencode | nodes.json :: str.at_server_only | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 183 | P1-183 | binary.encode | nodes.json :: str.at_unknown_server | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 184 | P1-184 | binary.decode_error | nodes.json :: str.at_unknown_server | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 185 | P1-185 | binary.encode | nodes.json :: str.multiple_at | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 186 | P1-186 | binary.decode_error | nodes.json :: str.multiple_at | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 187 | P1-187 | binary.encode | nodes.json :: str.colon_no_at | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 188 | P1-188 | binary.decode | nodes.json :: str.colon_no_at | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 189 | P1-189 | binary.reencode | nodes.json :: str.colon_no_at | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 190 | P1-190 | binary.encode | nodes.json :: str.underscore_suffix | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 191 | P1-191 | binary.decode | nodes.json :: str.underscore_suffix | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 192 | P1-192 | binary.reencode | nodes.json :: str.underscore_suffix | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 193 | P1-193 | binary.encode | nodes.json :: str.underscore_nonnumeric | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 194 | P1-194 | binary.decode | nodes.json :: str.underscore_nonnumeric | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 195 | P1-195 | binary.reencode | nodes.json :: str.underscore_nonnumeric | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 196 | P1-196 | binary.encode | nodes.json :: str.device_nonnumeric | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 197 | P1-197 | binary.decode | nodes.json :: str.device_nonnumeric | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 198 | P1-198 | binary.reencode | nodes.json :: str.device_nonnumeric | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 199 | P1-199 | binary.encode | nodes.json :: str.device_256 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 200 | P1-200 | binary.decode | nodes.json :: str.device_256 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 201 | P1-201 | binary.reencode | nodes.json :: str.device_256 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 202 | P1-202 | binary.encode | nodes.json :: str.device_0 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 203 | P1-203 | binary.decode | nodes.json :: str.device_0 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 204 | P1-204 | binary.reencode | nodes.json :: str.device_0 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 205 | P1-205 | binary.encode | nodes.json :: str.device_plus | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 206 | P1-206 | binary.decode | nodes.json :: str.device_plus | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 207 | P1-207 | binary.reencode | nodes.json :: str.device_plus | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 208 | P1-208 | binary.encode | nodes.json :: str.agent_pn | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 209 | P1-209 | binary.decode | nodes.json :: str.agent_pn | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 210 | P1-210 | binary.reencode | nodes.json :: str.agent_pn | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 211 | P1-211 | binary.encode | nodes.json :: str.agent_lid | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 212 | P1-212 | binary.decode | nodes.json :: str.agent_lid | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 213 | P1-213 | binary.reencode | nodes.json :: str.agent_lid | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 214 | P1-214 | binary.encode | nodes.json :: str.agent_bot | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 215 | P1-215 | binary.decode | nodes.json :: str.agent_bot | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 216 | P1-216 | binary.reencode | nodes.json :: str.agent_bot | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 217 | P1-217 | binary.encode | nodes.json :: str.legacy_cus | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 218 | P1-218 | binary.decode | nodes.json :: str.legacy_cus | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 219 | P1-219 | binary.reencode | nodes.json :: str.legacy_cus | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 220 | P1-220 | binary.encode | nodes.json :: str.legacy_cus_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 221 | P1-221 | binary.decode | nodes.json :: str.legacy_cus_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 222 | P1-222 | binary.reencode | nodes.json :: str.legacy_cus_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 223 | P1-223 | binary.encode | nodes.json :: str.group_device_dropped | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 224 | P1-224 | binary.decode | nodes.json :: str.group_device_dropped | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 225 | P1-225 | binary.reencode | nodes.json :: str.group_device_dropped | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 226 | P1-226 | binary.encode | nodes.json :: str.newsletter_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 227 | P1-227 | binary.decode | nodes.json :: str.newsletter_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 228 | P1-228 | binary.reencode | nodes.json :: str.newsletter_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 229 | P1-229 | binary.encode | nodes.json :: str.hosted_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 230 | P1-230 | binary.decode | nodes.json :: str.hosted_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 231 | P1-231 | binary.reencode | nodes.json :: str.hosted_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 232 | P1-232 | binary.encode | nodes.json :: str.hosted_lid_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 233 | P1-233 | binary.decode | nodes.json :: str.hosted_lid_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 234 | P1-234 | binary.reencode | nodes.json :: str.hosted_lid_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 235 | P1-235 | binary.encode | nodes.json :: str.msgr_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 236 | P1-236 | binary.decode | nodes.json :: str.msgr_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 237 | P1-237 | binary.reencode | nodes.json :: str.msgr_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 238 | P1-238 | binary.encode | nodes.json :: str.interop_string | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 239 | P1-239 | binary.decode | nodes.json :: str.interop_string | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 240 | P1-240 | binary.reencode | nodes.json :: str.interop_string | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 241 | P1-241 | binary.encode | nodes.json :: str.call_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 242 | P1-242 | binary.decode | nodes.json :: str.call_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 243 | P1-243 | binary.reencode | nodes.json :: str.call_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 244 | P1-244 | binary.encode | nodes.json :: str.broadcast_status | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 245 | P1-245 | binary.decode | nodes.json :: str.broadcast_status | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 246 | P1-246 | binary.reencode | nodes.json :: str.broadcast_status | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 247 | P1-247 | binary.encode | nodes.json :: str.empty_user_group | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 248 | P1-248 | binary.decode | nodes.json :: str.empty_user_group | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 249 | P1-249 | binary.reencode | nodes.json :: str.empty_user_group | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 250 | P1-250 | binary.encode | nodes.json :: str.user_underscore_device | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 251 | P1-251 | binary.decode | nodes.json :: str.user_underscore_device | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 252 | P1-252 | binary.reencode | nodes.json :: str.user_underscore_device | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 253 | P1-253 | binary.encode | nodes.json :: str.user_dot_underscore | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 254 | P1-254 | binary.decode | nodes.json :: str.user_dot_underscore | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 255 | P1-255 | binary.reencode | nodes.json :: str.user_dot_underscore | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 256 | P1-256 | binary.encode | nodes.json :: depth.126 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 257 | P1-257 | binary.decode | nodes.json :: depth.126 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 258 | P1-258 | binary.reencode | nodes.json :: depth.126 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 259 | P1-259 | binary.encode | nodes.json :: depth.127 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 260 | P1-260 | binary.decode | nodes.json :: depth.127 | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 261 | P1-261 | binary.reencode | nodes.json :: depth.127 | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 262 | P1-262 | binary.encode | nodes.json :: depth.128 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 263 | P1-263 | binary.decode_error | nodes.json :: depth.128 | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 264 | P1-264 | binary.encode | nodes.json :: depth.129 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 265 | P1-265 | binary.decode_error | nodes.json :: depth.129 | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 266 | P1-266 | binary.encode | nodes.json :: depth.300 | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 267 | P1-267 | binary.decode_error | nodes.json :: depth.300 | marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry) |
| 268 | P1-268 | binary.encode | nodes.json :: stanza.message_enc | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 269 | P1-269 | binary.decode | nodes.json :: stanza.message_enc | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 270 | P1-270 | binary.reencode | nodes.json :: stanza.message_enc | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 271 | P1-271 | binary.encode | nodes.json :: stanza.iq_devices | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 272 | P1-272 | binary.decode | nodes.json :: stanza.iq_devices | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 273 | P1-273 | binary.reencode | nodes.json :: stanza.iq_devices | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 274 | P1-274 | binary.encode | nodes.json :: stanza.receipt | marshal(input_node) == packed byte-a-byte (len+sha256 when large) |
| 275 | P1-275 | binary.decode | nodes.json :: stanza.receipt | decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value) |
| 276 | P1-276 | binary.reencode | nodes.json :: stanza.receipt | marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture |
| 277 | P1-277 | binary.decode_wire | decode_only.json :: wire.list16_small | unmarshal_ref(node_bytes) == decoded exactly |
| 278 | P1-278 | binary.reencode_wire | decode_only.json :: wire.list16_small | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 279 | P1-279 | binary.decode_wire_error | decode_only.json :: wire.list8_zero | unmarshal_ref(node_bytes) fails with error exactly |
| 280 | P1-280 | binary.decode_wire_error | decode_only.json :: wire.list_empty_root | unmarshal_ref(node_bytes) fails with error exactly |
| 281 | P1-281 | binary.decode_wire_error | decode_only.json :: wire.list16_zero | unmarshal_ref(node_bytes) fails with error exactly |
| 282 | P1-282 | binary.decode_wire_error | decode_only.json :: wire.list_even_no_content_byte | unmarshal_ref(node_bytes) fails with error exactly |
| 283 | P1-283 | binary.decode_wire | decode_only.json :: wire.attr_count_odd | unmarshal_ref(node_bytes) == decoded exactly |
| 284 | P1-284 | binary.reencode_wire | decode_only.json :: wire.attr_count_odd | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 285 | P1-285 | binary.decode_wire_error | decode_only.json :: wire.tag_list_empty | unmarshal_ref(node_bytes) fails with error exactly |
| 286 | P1-286 | binary.decode_wire | decode_only.json :: wire.tag_binary8_empty | unmarshal_ref(node_bytes) == decoded exactly |
| 287 | P1-287 | binary.reencode_wire | decode_only.json :: wire.tag_binary8_empty | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 288 | P1-288 | binary.decode_wire | decode_only.json :: wire.tag_binary20 | unmarshal_ref(node_bytes) == decoded exactly |
| 289 | P1-289 | binary.reencode_wire | decode_only.json :: wire.tag_binary20 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 290 | P1-290 | binary.decode_wire | decode_only.json :: wire.tag_binary20_high_bits | unmarshal_ref(node_bytes) == decoded exactly |
| 291 | P1-291 | binary.reencode_wire | decode_only.json :: wire.tag_binary20_high_bits | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 292 | P1-292 | binary.decode_wire | decode_only.json :: wire.tag_binary32 | unmarshal_ref(node_bytes) == decoded exactly |
| 293 | P1-293 | binary.reencode_wire | decode_only.json :: wire.tag_binary32 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 294 | P1-294 | binary.decode_wire | decode_only.json :: wire.tag_nibble | unmarshal_ref(node_bytes) == decoded exactly |
| 295 | P1-295 | binary.reencode_wire | decode_only.json :: wire.tag_nibble | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 296 | P1-296 | binary.decode_wire | decode_only.json :: wire.tag_hex | unmarshal_ref(node_bytes) == decoded exactly |
| 297 | P1-297 | binary.reencode_wire | decode_only.json :: wire.tag_hex | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 298 | P1-298 | binary.decode_wire | decode_only.json :: wire.tag_jid_pair | unmarshal_ref(node_bytes) == decoded exactly |
| 299 | P1-299 | binary.reencode_wire | decode_only.json :: wire.tag_jid_pair | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 300 | P1-300 | binary.decode_wire_error | decode_only.json :: wire.tag_invalid_240 | unmarshal_ref(node_bytes) fails with error exactly |
| 301 | P1-301 | binary.decode_wire_error | decode_only.json :: wire.tag_invalid_244 | unmarshal_ref(node_bytes) fails with error exactly |
| 302 | P1-302 | binary.decode_wire | decode_only.json :: wire.tag_dict_empty_slot | unmarshal_ref(node_bytes) == decoded exactly |
| 303 | P1-303 | binary.reencode_wire | decode_only.json :: wire.tag_dict_empty_slot | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 304 | P1-304 | binary.decode_wire_error | decode_only.json :: wire.key_list_empty | unmarshal_ref(node_bytes) fails with error exactly |
| 305 | P1-305 | binary.decode_wire | decode_only.json :: wire.value_list_empty | unmarshal_ref(node_bytes) == decoded exactly |
| 306 | P1-306 | binary.reencode_wire | decode_only.json :: wire.value_list_empty | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 307 | P1-307 | binary.decode_wire | decode_only.json :: wire.key_jid_pair | unmarshal_ref(node_bytes) == decoded exactly |
| 308 | P1-308 | binary.reencode_wire | decode_only.json :: wire.key_jid_pair | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 309 | P1-309 | binary.decode_wire_error | decode_only.json :: wire.value_binary_invalid_utf8 | unmarshal_ref(node_bytes) fails with error exactly |
| 310 | P1-310 | binary.decode_wire_error | decode_only.json :: wire.value_binary_overlong_utf8 | unmarshal_ref(node_bytes) fails with error exactly |
| 311 | P1-311 | binary.decode_wire_error | decode_only.json :: wire.value_binary_surrogate_utf8 | unmarshal_ref(node_bytes) fails with error exactly |
| 312 | P1-312 | binary.decode_wire_error | decode_only.json :: wire.value_nibble_invalid12_hi | unmarshal_ref(node_bytes) fails with error exactly |
| 313 | P1-313 | binary.decode_wire_error | decode_only.json :: wire.value_nibble_invalid13_lo | unmarshal_ref(node_bytes) fails with error exactly |
| 314 | P1-314 | binary.decode_wire_error | decode_only.json :: wire.value_nibble_invalid14 | unmarshal_ref(node_bytes) fails with error exactly |
| 315 | P1-315 | binary.decode_wire | decode_only.json :: wire.value_nibble_pad_mid | unmarshal_ref(node_bytes) == decoded exactly |
| 316 | P1-316 | binary.reencode_wire | decode_only.json :: wire.value_nibble_pad_mid | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 317 | P1-317 | binary.decode_wire | decode_only.json :: wire.value_nibble_pad_odd_dropped | unmarshal_ref(node_bytes) == decoded exactly |
| 318 | P1-318 | binary.reencode_wire | decode_only.json :: wire.value_nibble_pad_odd_dropped | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 319 | P1-319 | binary.decode_wire | decode_only.json :: wire.value_nibble_odd_nonpad_last | unmarshal_ref(node_bytes) == decoded exactly |
| 320 | P1-320 | binary.reencode_wire | decode_only.json :: wire.value_nibble_odd_nonpad_last | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 321 | P1-321 | binary.decode_wire | decode_only.json :: wire.value_packed_len0 | unmarshal_ref(node_bytes) == decoded exactly |
| 322 | P1-322 | binary.reencode_wire | decode_only.json :: wire.value_packed_len0 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 323 | P1-323 | binary.decode_wire | decode_only.json :: wire.value_packed_len0_odd | unmarshal_ref(node_bytes) == decoded exactly |
| 324 | P1-324 | binary.reencode_wire | decode_only.json :: wire.value_packed_len0_odd | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 325 | P1-325 | binary.decode_wire | decode_only.json :: wire.value_hex_all | unmarshal_ref(node_bytes) == decoded exactly |
| 326 | P1-326 | binary.reencode_wire | decode_only.json :: wire.value_hex_all | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 327 | P1-327 | binary.decode_wire | decode_only.json :: wire.value_dict3 | unmarshal_ref(node_bytes) == decoded exactly |
| 328 | P1-328 | binary.reencode_wire | decode_only.json :: wire.value_dict3 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 329 | P1-329 | binary.decode_wire | decode_only.json :: wire.jid_pair_empty_user | unmarshal_ref(node_bytes) == decoded exactly |
| 330 | P1-330 | binary.reencode_wire | decode_only.json :: wire.jid_pair_empty_user | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 331 | P1-331 | binary.decode_wire_error | decode_only.json :: wire.jid_pair_empty_server | unmarshal_ref(node_bytes) fails with error exactly |
| 332 | P1-332 | binary.decode_wire_error | decode_only.json :: wire.jid_pair_list_empty_server | unmarshal_ref(node_bytes) fails with error exactly |
| 333 | P1-333 | binary.decode_wire | decode_only.json :: wire.jid_pair_legacy_cus | unmarshal_ref(node_bytes) == decoded exactly |
| 334 | P1-334 | binary.reencode_wire | decode_only.json :: wire.jid_pair_legacy_cus | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 335 | P1-335 | binary.decode_wire_error | decode_only.json :: wire.jid_pair_unknown_server | unmarshal_ref(node_bytes) fails with error exactly |
| 336 | P1-336 | binary.decode_wire | decode_only.json :: wire.jid_pair_user_jid_form | unmarshal_ref(node_bytes) == decoded exactly |
| 337 | P1-337 | binary.reencode_wire | decode_only.json :: wire.jid_pair_user_jid_form | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 338 | P1-338 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_pn | unmarshal_ref(node_bytes) == decoded exactly |
| 339 | P1-339 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_pn | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 340 | P1-340 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_lid | unmarshal_ref(node_bytes) == decoded exactly |
| 341 | P1-341 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_lid | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 342 | P1-342 | binary.decode_wire_error | decode_only.json :: wire.ad_jid_domain_dom2 | unmarshal_ref(node_bytes) fails with error exactly |
| 343 | P1-343 | binary.decode_wire_error | decode_only.json :: wire.ad_jid_domain_dom127 | unmarshal_ref(node_bytes) fails with error exactly |
| 344 | P1-344 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_hosted | unmarshal_ref(node_bytes) == decoded exactly |
| 345 | P1-345 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_hosted | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 346 | P1-346 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_hosted_lid | unmarshal_ref(node_bytes) == decoded exactly |
| 347 | P1-347 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_hosted_lid | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 348 | P1-348 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_dom130_even_bit7 | unmarshal_ref(node_bytes) == decoded exactly |
| 349 | P1-349 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_dom130_even_bit7 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 350 | P1-350 | binary.decode_wire_error | decode_only.json :: wire.ad_jid_domain_dom131_odd_bit7 | unmarshal_ref(node_bytes) fails with error exactly |
| 351 | P1-351 | binary.decode_wire | decode_only.json :: wire.ad_jid_domain_dom254 | unmarshal_ref(node_bytes) == decoded exactly |
| 352 | P1-352 | binary.reencode_wire | decode_only.json :: wire.ad_jid_domain_dom254 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 353 | P1-353 | binary.decode_wire_error | decode_only.json :: wire.ad_jid_domain_dom255 | unmarshal_ref(node_bytes) fails with error exactly |
| 354 | P1-354 | binary.decode_wire | decode_only.json :: wire.ad_jid_device0 | unmarshal_ref(node_bytes) == decoded exactly |
| 355 | P1-355 | binary.reencode_wire | decode_only.json :: wire.ad_jid_device0 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 356 | P1-356 | binary.decode_wire_error | decode_only.json :: wire.ad_jid_empty_user_list | unmarshal_ref(node_bytes) fails with error exactly |
| 357 | P1-357 | binary.decode_wire | decode_only.json :: wire.ad_jid_empty_user_binary | unmarshal_ref(node_bytes) == decoded exactly |
| 358 | P1-358 | binary.reencode_wire | decode_only.json :: wire.ad_jid_empty_user_binary | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 359 | P1-359 | binary.decode_wire | decode_only.json :: wire.fb_jid_msgr | unmarshal_ref(node_bytes) == decoded exactly |
| 360 | P1-360 | binary.reencode_wire | decode_only.json :: wire.fb_jid_msgr | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 361 | P1-361 | binary.decode_wire_error | decode_only.json :: wire.fb_jid_wrong_server | unmarshal_ref(node_bytes) fails with error exactly |
| 362 | P1-362 | binary.decode_wire_error | decode_only.json :: wire.fb_jid_empty_user | unmarshal_ref(node_bytes) fails with error exactly |
| 363 | P1-363 | binary.decode_wire | decode_only.json :: wire.interop_jid_full | unmarshal_ref(node_bytes) == decoded exactly |
| 364 | P1-364 | binary.reencode_wire | decode_only.json :: wire.interop_jid_full | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 365 | P1-365 | binary.decode_wire_error | decode_only.json :: wire.interop_jid_no_server | unmarshal_ref(node_bytes) fails with error exactly |
| 366 | P1-366 | binary.decode_wire_error | decode_only.json :: wire.interop_jid_wrong_server | unmarshal_ref(node_bytes) fails with error exactly |
| 367 | P1-367 | binary.decode_wire_error | decode_only.json :: wire.interop_jid_empty_user | unmarshal_ref(node_bytes) fails with error exactly |
| 368 | P1-368 | binary.decode_wire | decode_only.json :: wire.content_list_empty | unmarshal_ref(node_bytes) == decoded exactly |
| 369 | P1-369 | binary.reencode_wire | decode_only.json :: wire.content_list_empty | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 370 | P1-370 | binary.decode_wire | decode_only.json :: wire.content_list8_zero | unmarshal_ref(node_bytes) == decoded exactly |
| 371 | P1-371 | binary.reencode_wire | decode_only.json :: wire.content_list8_zero | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 372 | P1-372 | binary.decode_wire | decode_only.json :: wire.content_list16_zero | unmarshal_ref(node_bytes) == decoded exactly |
| 373 | P1-373 | binary.reencode_wire | decode_only.json :: wire.content_list16_zero | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 374 | P1-374 | binary.decode_wire | decode_only.json :: wire.content_binary_invalid_utf8 | unmarshal_ref(node_bytes) == decoded exactly |
| 375 | P1-375 | binary.reencode_wire | decode_only.json :: wire.content_binary_invalid_utf8 | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 376 | P1-376 | binary.decode_wire | decode_only.json :: wire.content_token | unmarshal_ref(node_bytes) == decoded exactly |
| 377 | P1-377 | binary.reencode_wire | decode_only.json :: wire.content_token | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 378 | P1-378 | binary.decode_wire | decode_only.json :: wire.content_jid_pair | unmarshal_ref(node_bytes) == decoded exactly |
| 379 | P1-379 | binary.reencode_wire | decode_only.json :: wire.content_jid_pair | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 380 | P1-380 | binary.decode_wire | decode_only.json :: wire.content_ad_jid | unmarshal_ref(node_bytes) == decoded exactly |
| 381 | P1-381 | binary.reencode_wire | decode_only.json :: wire.content_ad_jid | marshal(decoded) == reencode_packed byte-a-byte (canonicalization) |
| 382 | P1-382 | binary.decode_wire_error | decode_only.json :: wire.content_nibble_invalid | unmarshal_ref(node_bytes) fails with error exactly |
| 383 | P1-383 | binary.decode_wire_error | decode_only.json :: wire.content_invalid_token | unmarshal_ref(node_bytes) fails with error exactly |
| 384 | P1-384 | binary.decode_wire_error | decode_only.json :: wire.content_children_then_leftover | unmarshal_ref(node_bytes) fails with error exactly |
| 385 | P1-385 | binary.decode_wire_error | decode_only.json :: wire.leftover_1 | unmarshal_ref(node_bytes) fails with error exactly |
| 386 | P1-386 | binary.decode_wire_error | decode_only.json :: wire.leftover_3 | unmarshal_ref(node_bytes) fails with error exactly |
| 387 | P1-387 | binary.decode_wire_error | decode_only.json :: wire.truncate_0 | unmarshal_ref(node_bytes) fails with error exactly |
| 388 | P1-388 | binary.decode_wire_error | decode_only.json :: wire.truncate_1 | unmarshal_ref(node_bytes) fails with error exactly |
| 389 | P1-389 | binary.decode_wire_error | decode_only.json :: wire.truncate_2 | unmarshal_ref(node_bytes) fails with error exactly |
| 390 | P1-390 | binary.decode_wire_error | decode_only.json :: wire.truncate_3 | unmarshal_ref(node_bytes) fails with error exactly |
| 391 | P1-391 | binary.decode_wire_error | decode_only.json :: wire.truncate_4 | unmarshal_ref(node_bytes) fails with error exactly |
| 392 | P1-392 | binary.decode_wire_error | decode_only.json :: wire.truncate_5 | unmarshal_ref(node_bytes) fails with error exactly |
| 393 | P1-393 | binary.decode_wire_error | decode_only.json :: wire.truncate_6 | unmarshal_ref(node_bytes) fails with error exactly |
| 394 | P1-394 | binary.decode_wire_error | decode_only.json :: wire.truncate_7 | unmarshal_ref(node_bytes) fails with error exactly |
| 395 | P1-395 | binary.decode_wire_error | decode_only.json :: wire.truncate_8 | unmarshal_ref(node_bytes) fails with error exactly |
| 396 | P1-396 | binary.decode_wire_error | decode_only.json :: wire.truncate_9 | unmarshal_ref(node_bytes) fails with error exactly |
| 397 | P1-397 | binary.decode_wire_error | decode_only.json :: wire.truncate_10 | unmarshal_ref(node_bytes) fails with error exactly |
| 398 | P1-398 | binary.decode_wire_error | decode_only.json :: wire.truncate_11 | unmarshal_ref(node_bytes) fails with error exactly |
| 399 | P1-399 | binary.decode_wire_error | decode_only.json :: wire.truncate_12 | unmarshal_ref(node_bytes) fails with error exactly |
| 400 | P1-400 | binary.decode_wire_error | decode_only.json :: wire.truncate_13 | unmarshal_ref(node_bytes) fails with error exactly |
| 401 | P1-401 | binary.decode_wire_error | decode_only.json :: wire.truncate_14 | unmarshal_ref(node_bytes) fails with error exactly |
| 402 | P1-402 | binary.decode_wire_error | decode_only.json :: wire.truncate_15 | unmarshal_ref(node_bytes) fails with error exactly |
| 403 | P1-403 | binary.decode_wire_error | decode_only.json :: wire.truncate_16 | unmarshal_ref(node_bytes) fails with error exactly |
| 404 | P1-404 | binary.decode_wire_error | decode_only.json :: wire.truncate_17 | unmarshal_ref(node_bytes) fails with error exactly |
| 405 | P1-405 | binary.decode_wire_error | decode_only.json :: wire.truncate_18 | unmarshal_ref(node_bytes) fails with error exactly |
| 406 | P1-406 | binary.decode_wire_error | decode_only.json :: wire.truncate_19 | unmarshal_ref(node_bytes) fails with error exactly |
| 407 | P1-407 | binary.decode_wire_error | decode_only.json :: wire.truncate_20 | unmarshal_ref(node_bytes) fails with error exactly |
| 408 | P1-408 | binary.decode_wire_error | decode_only.json :: wire.truncate_21 | unmarshal_ref(node_bytes) fails with error exactly |
| 409 | P1-409 | binary.decode_wire_error | decode_only.json :: wire.truncate_22 | unmarshal_ref(node_bytes) fails with error exactly |
| 410 | P1-410 | binary.decode_wire_error | decode_only.json :: wire.truncate_23 | unmarshal_ref(node_bytes) fails with error exactly |
| 411 | P1-411 | binary.decode_wire_error | decode_only.json :: wire.truncate_24 | unmarshal_ref(node_bytes) fails with error exactly |
| 412 | P1-412 | binary.decode_wire_error | decode_only.json :: wire.truncate_25 | unmarshal_ref(node_bytes) fails with error exactly |
| 413 | P1-413 | binary.decode_wire_error | decode_only.json :: wire.truncate_26 | unmarshal_ref(node_bytes) fails with error exactly |
| 414 | P1-414 | binary.decode_wire_error | decode_only.json :: wire.truncate_27 | unmarshal_ref(node_bytes) fails with error exactly |
| 415 | P1-415 | binary.decode_wire_error | decode_only.json :: wire.truncate_28 | unmarshal_ref(node_bytes) fails with error exactly |
| 416 | P1-416 | binary.decode_wire_error | decode_only.json :: wire.truncate_29 | unmarshal_ref(node_bytes) fails with error exactly |
| 417 | P1-417 | binary.decode_wire_error | decode_only.json :: wire.truncate_30 | unmarshal_ref(node_bytes) fails with error exactly |
| 418 | P1-418 | binary.decode_wire_error | decode_only.json :: wire.truncate_31 | unmarshal_ref(node_bytes) fails with error exactly |
| 419 | P1-419 | binary.decode_wire_error | decode_only.json :: wire.truncate_32 | unmarshal_ref(node_bytes) fails with error exactly |
| 420 | P1-420 | binary.decode_wire_error | decode_only.json :: wire.truncate_33 | unmarshal_ref(node_bytes) fails with error exactly |
| 421 | P1-421 | binary.decode_wire_error | decode_only.json :: wire.truncate_34 | unmarshal_ref(node_bytes) fails with error exactly |
| 422 | P1-422 | binary.decode_wire_error | decode_only.json :: wire.binary8_len_lie | unmarshal_ref(node_bytes) fails with error exactly |
| 423 | P1-423 | binary.decode_wire_error | decode_only.json :: wire.binary20_len_lie | unmarshal_ref(node_bytes) fails with error exactly |
| 424 | P1-424 | binary.decode_wire_error | decode_only.json :: wire.binary32_len_lie | unmarshal_ref(node_bytes) fails with error exactly |
| 425 | P1-425 | binary.decode_wire_error | decode_only.json :: wire.list16_children_lie | unmarshal_ref(node_bytes) fails with error exactly |
| 426 | P1-426 | binary.decode_wire_error | decode_only.json :: wire.packed_len_lie | unmarshal_ref(node_bytes) fails with error exactly |
| 427 | P1-427 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.empty | entrypoint(input) result/error exactly as fixture |
| 428 | P1-428 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.empty | entrypoint(input) result/error exactly as fixture |
| 429 | P1-429 | binary.entrypoint_error | errors.json :: err.check_plain_payload.empty | entrypoint(input) result/error exactly as fixture |
| 430 | P1-430 | binary.entrypoint_error | errors.json :: err.unpack.empty | entrypoint(input) result/error exactly as fixture |
| 431 | P1-431 | binary.entrypoint_error | errors.json :: err.unpack_bytes.empty | entrypoint(input) result/error exactly as fixture |
| 432 | P1-432 | binary.entrypoint_ok | errors.json :: err.pack.empty | entrypoint(input) result/error exactly as fixture |
| 433 | P1-433 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.format_only | entrypoint(input) result/error exactly as fixture |
| 434 | P1-434 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.format_only | entrypoint(input) result/error exactly as fixture |
| 435 | P1-435 | binary.entrypoint_error | errors.json :: err.check_plain_payload.format_only | entrypoint(input) result/error exactly as fixture |
| 436 | P1-436 | binary.entrypoint_ok | errors.json :: err.unpack.format_only | entrypoint(input) result/error exactly as fixture |
| 437 | P1-437 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.format_only | entrypoint(input) result/error exactly as fixture |
| 438 | P1-438 | binary.entrypoint_ok | errors.json :: err.pack.format_only | entrypoint(input) result/error exactly as fixture |
| 439 | P1-439 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.packed_iq | entrypoint(input) result/error exactly as fixture |
| 440 | P1-440 | binary.entrypoint_ok | errors.json :: err.unmarshal_packed_ref.packed_iq | entrypoint(input) result/error exactly as fixture |
| 441 | P1-441 | binary.entrypoint_ok | errors.json :: err.check_plain_payload.packed_iq | entrypoint(input) result/error exactly as fixture |
| 442 | P1-442 | binary.entrypoint_ok | errors.json :: err.unpack.packed_iq | entrypoint(input) result/error exactly as fixture |
| 443 | P1-443 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.packed_iq | entrypoint(input) result/error exactly as fixture |
| 444 | P1-444 | binary.entrypoint_ok | errors.json :: err.pack.packed_iq | entrypoint(input) result/error exactly as fixture |
| 445 | P1-445 | binary.entrypoint_ok | errors.json :: err.unmarshal_ref.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 446 | P1-446 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 447 | P1-447 | binary.entrypoint_error | errors.json :: err.check_plain_payload.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 448 | P1-448 | binary.entrypoint_ok | errors.json :: err.unpack.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 449 | P1-449 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 450 | P1-450 | binary.entrypoint_ok | errors.json :: err.pack.node_bytes_iq | entrypoint(input) result/error exactly as fixture |
| 451 | P1-451 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.format_1 | entrypoint(input) result/error exactly as fixture |
| 452 | P1-452 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.format_1 | entrypoint(input) result/error exactly as fixture |
| 453 | P1-453 | binary.entrypoint_error | errors.json :: err.check_plain_payload.format_1 | entrypoint(input) result/error exactly as fixture |
| 454 | P1-454 | binary.entrypoint_ok | errors.json :: err.unpack.format_1 | entrypoint(input) result/error exactly as fixture |
| 455 | P1-455 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.format_1 | entrypoint(input) result/error exactly as fixture |
| 456 | P1-456 | binary.entrypoint_ok | errors.json :: err.pack.format_1 | entrypoint(input) result/error exactly as fixture |
| 457 | P1-457 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 458 | P1-458 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 459 | P1-459 | binary.entrypoint_error | errors.json :: err.check_plain_payload.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 460 | P1-460 | binary.entrypoint_error | errors.json :: err.unpack.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 461 | P1-461 | binary.entrypoint_error | errors.json :: err.unpack_bytes.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 462 | P1-462 | binary.entrypoint_ok | errors.json :: err.pack.format_2_plain_node | entrypoint(input) result/error exactly as fixture |
| 463 | P1-463 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.format_3 | entrypoint(input) result/error exactly as fixture |
| 464 | P1-464 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.format_3 | entrypoint(input) result/error exactly as fixture |
| 465 | P1-465 | binary.entrypoint_error | errors.json :: err.check_plain_payload.format_3 | entrypoint(input) result/error exactly as fixture |
| 466 | P1-466 | binary.entrypoint_error | errors.json :: err.unpack.format_3 | entrypoint(input) result/error exactly as fixture |
| 467 | P1-467 | binary.entrypoint_error | errors.json :: err.unpack_bytes.format_3 | entrypoint(input) result/error exactly as fixture |
| 468 | P1-468 | binary.entrypoint_ok | errors.json :: err.pack.format_3 | entrypoint(input) result/error exactly as fixture |
| 469 | P1-469 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.format_255 | entrypoint(input) result/error exactly as fixture |
| 470 | P1-470 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.format_255 | entrypoint(input) result/error exactly as fixture |
| 471 | P1-471 | binary.entrypoint_error | errors.json :: err.check_plain_payload.format_255 | entrypoint(input) result/error exactly as fixture |
| 472 | P1-472 | binary.entrypoint_error | errors.json :: err.unpack.format_255 | entrypoint(input) result/error exactly as fixture |
| 473 | P1-473 | binary.entrypoint_error | errors.json :: err.unpack_bytes.format_255 | entrypoint(input) result/error exactly as fixture |
| 474 | P1-474 | binary.entrypoint_ok | errors.json :: err.pack.format_255 | entrypoint(input) result/error exactly as fixture |
| 475 | P1-475 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 476 | P1-476 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 477 | P1-477 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 478 | P1-478 | binary.entrypoint_ok | errors.json :: err.unpack.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 479 | P1-479 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 480 | P1-480 | binary.entrypoint_ok | errors.json :: err.pack.compressed_iq | entrypoint(input) result/error exactly as fixture |
| 481 | P1-481 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 482 | P1-482 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 483 | P1-483 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 484 | P1-484 | binary.entrypoint_error | errors.json :: err.unpack.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 485 | P1-485 | binary.entrypoint_error | errors.json :: err.unpack_bytes.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 486 | P1-486 | binary.entrypoint_ok | errors.json :: err.pack.compressed_truncated | entrypoint(input) result/error exactly as fixture |
| 487 | P1-487 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 488 | P1-488 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 489 | P1-489 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 490 | P1-490 | binary.entrypoint_error | errors.json :: err.unpack.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 491 | P1-491 | binary.entrypoint_error | errors.json :: err.unpack_bytes.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 492 | P1-492 | binary.entrypoint_ok | errors.json :: err.pack.compressed_corrupt_adler | entrypoint(input) result/error exactly as fixture |
| 493 | P1-493 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 494 | P1-494 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 495 | P1-495 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 496 | P1-496 | binary.entrypoint_error | errors.json :: err.unpack.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 497 | P1-497 | binary.entrypoint_error | errors.json :: err.unpack_bytes.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 498 | P1-498 | binary.entrypoint_ok | errors.json :: err.pack.compressed_garbage | entrypoint(input) result/error exactly as fixture |
| 499 | P1-499 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 500 | P1-500 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 501 | P1-501 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 502 | P1-502 | binary.entrypoint_ok | errors.json :: err.unpack.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 503 | P1-503 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 504 | P1-504 | binary.entrypoint_ok | errors.json :: err.pack.compressed_empty_zlib | entrypoint(input) result/error exactly as fixture |
| 505 | P1-505 | binary.entrypoint_error | errors.json :: err.unmarshal_ref.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 506 | P1-506 | binary.entrypoint_error | errors.json :: err.unmarshal_packed_ref.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 507 | P1-507 | binary.entrypoint_error | errors.json :: err.check_plain_payload.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 508 | P1-508 | binary.entrypoint_ok | errors.json :: err.unpack.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 509 | P1-509 | binary.entrypoint_ok | errors.json :: err.unpack_bytes.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 510 | P1-510 | binary.entrypoint_ok | errors.json :: err.pack.compressed_trailing_garbage | entrypoint(input) result/error exactly as fixture |
| 511 | P1-511 | binary.entrypoint_ok | errors.json :: err.unpack.cap_exact_16mib | entrypoint(input) result/error exactly as fixture |
| 512 | P1-512 | binary.entrypoint_error | errors.json :: err.unpack.cap_over_16mib_plus1 | entrypoint(input) result/error exactly as fixture |
| 513 | P1-513 | jid.server_matrix | jids.json :: jid.server_matrix | every Server variant: as_str/display/user_server/with_hosting/families/renders_agent/carries_phone_number/eq; parse_known+TryFrom for every spelling incl c.us legacy and unknowns (error message); server constants |
| 514 | P1-514 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 515 | P1-515 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 516 | P1-516 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 517 | P1-517 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 518 | P1-518 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 519 | P1-519 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 520 | P1-520 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 521 | P1-521 | jid.wire | jids.json :: jid.wire.s_whatsapp_net.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 522 | P1-522 | jid.wire | jids.json :: jid.wire.lid.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 523 | P1-523 | jid.wire | jids.json :: jid.wire.lid.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 524 | P1-524 | jid.wire | jids.json :: jid.wire.lid.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 525 | P1-525 | jid.wire | jids.json :: jid.wire.lid.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 526 | P1-526 | jid.wire | jids.json :: jid.wire.lid.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 527 | P1-527 | jid.wire | jids.json :: jid.wire.lid.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 528 | P1-528 | jid.wire | jids.json :: jid.wire.lid.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 529 | P1-529 | jid.wire | jids.json :: jid.wire.lid.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 530 | P1-530 | jid.wire | jids.json :: jid.wire.g_us.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 531 | P1-531 | jid.wire | jids.json :: jid.wire.g_us.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 532 | P1-532 | jid.wire | jids.json :: jid.wire.g_us.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 533 | P1-533 | jid.wire | jids.json :: jid.wire.g_us.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 534 | P1-534 | jid.wire | jids.json :: jid.wire.g_us.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 535 | P1-535 | jid.wire | jids.json :: jid.wire.g_us.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 536 | P1-536 | jid.wire | jids.json :: jid.wire.g_us.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 537 | P1-537 | jid.wire | jids.json :: jid.wire.g_us.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 538 | P1-538 | jid.wire | jids.json :: jid.wire.broadcast.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 539 | P1-539 | jid.wire | jids.json :: jid.wire.broadcast.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 540 | P1-540 | jid.wire | jids.json :: jid.wire.broadcast.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 541 | P1-541 | jid.wire | jids.json :: jid.wire.broadcast.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 542 | P1-542 | jid.wire | jids.json :: jid.wire.broadcast.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 543 | P1-543 | jid.wire | jids.json :: jid.wire.broadcast.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 544 | P1-544 | jid.wire | jids.json :: jid.wire.broadcast.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 545 | P1-545 | jid.wire | jids.json :: jid.wire.broadcast.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 546 | P1-546 | jid.wire | jids.json :: jid.wire.newsletter.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 547 | P1-547 | jid.wire | jids.json :: jid.wire.newsletter.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 548 | P1-548 | jid.wire | jids.json :: jid.wire.newsletter.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 549 | P1-549 | jid.wire | jids.json :: jid.wire.newsletter.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 550 | P1-550 | jid.wire | jids.json :: jid.wire.newsletter.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 551 | P1-551 | jid.wire | jids.json :: jid.wire.newsletter.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 552 | P1-552 | jid.wire | jids.json :: jid.wire.newsletter.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 553 | P1-553 | jid.wire | jids.json :: jid.wire.newsletter.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 554 | P1-554 | jid.wire | jids.json :: jid.wire.hosted.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 555 | P1-555 | jid.wire | jids.json :: jid.wire.hosted.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 556 | P1-556 | jid.wire | jids.json :: jid.wire.hosted.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 557 | P1-557 | jid.wire | jids.json :: jid.wire.hosted.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 558 | P1-558 | jid.wire | jids.json :: jid.wire.hosted.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 559 | P1-559 | jid.wire | jids.json :: jid.wire.hosted.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 560 | P1-560 | jid.wire | jids.json :: jid.wire.hosted.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 561 | P1-561 | jid.wire | jids.json :: jid.wire.hosted.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 562 | P1-562 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 563 | P1-563 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 564 | P1-564 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 565 | P1-565 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 566 | P1-566 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 567 | P1-567 | jid.wire | jids.json :: jid.wire.hosted_lid.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 568 | P1-568 | jid.wire | jids.json :: jid.wire.hosted_lid.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 569 | P1-569 | jid.wire | jids.json :: jid.wire.hosted_lid.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 570 | P1-570 | jid.wire | jids.json :: jid.wire.msgr.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 571 | P1-571 | jid.wire | jids.json :: jid.wire.msgr.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 572 | P1-572 | jid.wire | jids.json :: jid.wire.msgr.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 573 | P1-573 | jid.wire | jids.json :: jid.wire.msgr.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 574 | P1-574 | jid.wire | jids.json :: jid.wire.msgr.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 575 | P1-575 | jid.wire | jids.json :: jid.wire.msgr.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 576 | P1-576 | jid.wire | jids.json :: jid.wire.msgr.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 577 | P1-577 | jid.wire | jids.json :: jid.wire.msgr.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 578 | P1-578 | jid.wire | jids.json :: jid.wire.interop.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 579 | P1-579 | jid.wire | jids.json :: jid.wire.interop.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 580 | P1-580 | jid.wire | jids.json :: jid.wire.interop.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 581 | P1-581 | jid.wire | jids.json :: jid.wire.interop.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 582 | P1-582 | jid.wire | jids.json :: jid.wire.interop.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 583 | P1-583 | jid.wire | jids.json :: jid.wire.interop.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 584 | P1-584 | jid.wire | jids.json :: jid.wire.interop.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 585 | P1-585 | jid.wire | jids.json :: jid.wire.interop.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 586 | P1-586 | jid.wire | jids.json :: jid.wire.bot.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 587 | P1-587 | jid.wire | jids.json :: jid.wire.bot.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 588 | P1-588 | jid.wire | jids.json :: jid.wire.bot.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 589 | P1-589 | jid.wire | jids.json :: jid.wire.bot.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 590 | P1-590 | jid.wire | jids.json :: jid.wire.bot.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 591 | P1-591 | jid.wire | jids.json :: jid.wire.bot.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 592 | P1-592 | jid.wire | jids.json :: jid.wire.bot.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 593 | P1-593 | jid.wire | jids.json :: jid.wire.bot.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 594 | P1-594 | jid.wire | jids.json :: jid.wire.call.a0_d0_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 595 | P1-595 | jid.wire | jids.json :: jid.wire.call.a0_d1_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 596 | P1-596 | jid.wire | jids.json :: jid.wire.call.a0_d99_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 597 | P1-597 | jid.wire | jids.json :: jid.wire.call.a0_d255_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 598 | P1-598 | jid.wire | jids.json :: jid.wire.call.a0_d256_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 599 | P1-599 | jid.wire | jids.json :: jid.wire.call.a0_d65535_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 600 | P1-600 | jid.wire | jids.json :: jid.wire.call.a3_d2_i0 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 601 | P1-601 | jid.wire | jids.json :: jid.wire.call.a3_d2_i7 | marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD) |
| 602 | P1-602 | jid.wire | jids.json :: jid.wire_empty_user.s_whatsapp_net | empty-user typed JID wire form + decode exactly |
| 603 | P1-603 | jid.wire | jids.json :: jid.wire_empty_user.lid | empty-user typed JID wire form + decode exactly |
| 604 | P1-604 | jid.wire | jids.json :: jid.wire_empty_user.g_us | empty-user typed JID wire form + decode exactly |
| 605 | P1-605 | jid.wire | jids.json :: jid.wire_empty_user.broadcast | empty-user typed JID wire form + decode exactly |
| 606 | P1-606 | jid.wire | jids.json :: jid.wire_empty_user.newsletter | empty-user typed JID wire form + decode exactly |
| 607 | P1-607 | jid.wire | jids.json :: jid.wire_empty_user.hosted | empty-user typed JID wire form + decode exactly |
| 608 | P1-608 | jid.wire | jids.json :: jid.wire_empty_user.hosted_lid | empty-user typed JID wire form + decode exactly |
| 609 | P1-609 | jid.wire | jids.json :: jid.wire_empty_user.msgr | empty-user typed JID wire form + decode exactly |
| 610 | P1-610 | jid.wire | jids.json :: jid.wire_empty_user.interop | empty-user typed JID wire form + decode exactly |
| 611 | P1-611 | jid.wire | jids.json :: jid.wire_empty_user.bot | empty-user typed JID wire form + decode exactly |
| 612 | P1-612 | jid.wire | jids.json :: jid.wire_empty_user.call | empty-user typed JID wire form + decode exactly |
| 613 | P1-613 | jid.text | jids.json :: jid.text.000 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 614 | P1-614 | jid.text | jids.json :: jid.text.001 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 615 | P1-615 | jid.text | jids.json :: jid.text.002 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 616 | P1-616 | jid.text | jids.json :: jid.text.003 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 617 | P1-617 | jid.text | jids.json :: jid.text.004 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 618 | P1-618 | jid.text | jids.json :: jid.text.005 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 619 | P1-619 | jid.text | jids.json :: jid.text.006 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 620 | P1-620 | jid.text | jids.json :: jid.text.007 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 621 | P1-621 | jid.text | jids.json :: jid.text.008 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 622 | P1-622 | jid.text | jids.json :: jid.text.009 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 623 | P1-623 | jid.text | jids.json :: jid.text.010 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 624 | P1-624 | jid.text | jids.json :: jid.text.011 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 625 | P1-625 | jid.text | jids.json :: jid.text.012 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 626 | P1-626 | jid.text | jids.json :: jid.text.013 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 627 | P1-627 | jid.text | jids.json :: jid.text.014 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 628 | P1-628 | jid.text | jids.json :: jid.text.015 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 629 | P1-629 | jid.text | jids.json :: jid.text.016 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 630 | P1-630 | jid.text | jids.json :: jid.text.017 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 631 | P1-631 | jid.text | jids.json :: jid.text.018 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 632 | P1-632 | jid.text | jids.json :: jid.text.019 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 633 | P1-633 | jid.text | jids.json :: jid.text.020 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 634 | P1-634 | jid.text | jids.json :: jid.text.021 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 635 | P1-635 | jid.text | jids.json :: jid.text.022 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 636 | P1-636 | jid.text | jids.json :: jid.text.023 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 637 | P1-637 | jid.text | jids.json :: jid.text.024 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 638 | P1-638 | jid.text | jids.json :: jid.text.025 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 639 | P1-639 | jid.text | jids.json :: jid.text.026 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 640 | P1-640 | jid.text | jids.json :: jid.text.027 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 641 | P1-641 | jid.text | jids.json :: jid.text.028 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 642 | P1-642 | jid.text | jids.json :: jid.text.029 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 643 | P1-643 | jid.text | jids.json :: jid.text.030 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 644 | P1-644 | jid.text | jids.json :: jid.text.031 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 645 | P1-645 | jid.text | jids.json :: jid.text.032 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 646 | P1-646 | jid.text | jids.json :: jid.text.033 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 647 | P1-647 | jid.text | jids.json :: jid.text.034 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 648 | P1-648 | jid.text | jids.json :: jid.text.035 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 649 | P1-649 | jid.text | jids.json :: jid.text.036 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 650 | P1-650 | jid.text | jids.json :: jid.text.037 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 651 | P1-651 | jid.text | jids.json :: jid.text.038 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 652 | P1-652 | jid.text | jids.json :: jid.text.039 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 653 | P1-653 | jid.text | jids.json :: jid.text.040 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 654 | P1-654 | jid.text | jids.json :: jid.text.041 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 655 | P1-655 | jid.text | jids.json :: jid.text.042 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 656 | P1-656 | jid.text | jids.json :: jid.text.043 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 657 | P1-657 | jid.text | jids.json :: jid.text.044 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 658 | P1-658 | jid.text | jids.json :: jid.text.045 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 659 | P1-659 | jid.text | jids.json :: jid.text.046 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 660 | P1-660 | jid.text | jids.json :: jid.text.047 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 661 | P1-661 | jid.text | jids.json :: jid.text.048 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 662 | P1-662 | jid.text | jids.json :: jid.text.049 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 663 | P1-663 | jid.text | jids.json :: jid.text.050 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 664 | P1-664 | jid.text | jids.json :: jid.text.051 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 665 | P1-665 | jid.text | jids.json :: jid.text.052 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 666 | P1-666 | jid.text | jids.json :: jid.text.053 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 667 | P1-667 | jid.text | jids.json :: jid.text.054 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 668 | P1-668 | jid.text | jids.json :: jid.text.055 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 669 | P1-669 | jid.text | jids.json :: jid.text.056 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 670 | P1-670 | jid.text | jids.json :: jid.text.057 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 671 | P1-671 | jid.text | jids.json :: jid.text.058 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 672 | P1-672 | jid.text | jids.json :: jid.text.059 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 673 | P1-673 | jid.text | jids.json :: jid.text.060 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 674 | P1-674 | jid.text | jids.json :: jid.text.061 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 675 | P1-675 | jid.text | jids.json :: jid.text.062 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 676 | P1-676 | jid.text | jids.json :: jid.text.063 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 677 | P1-677 | jid.text | jids.json :: jid.text.064 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 678 | P1-678 | jid.text | jids.json :: jid.text.065 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 679 | P1-679 | jid.text | jids.json :: jid.text.066 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 680 | P1-680 | jid.text | jids.json :: jid.text.067 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 681 | P1-681 | jid.text | jids.json :: jid.text.068 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 682 | P1-682 | jid.text | jids.json :: jid.text.069 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 683 | P1-683 | jid.text | jids.json :: jid.text.070 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 684 | P1-684 | jid.text | jids.json :: jid.text.071 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 685 | P1-685 | jid.text | jids.json :: jid.text.072 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 686 | P1-686 | jid.text | jids.json :: jid.text.073 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 687 | P1-687 | jid.text | jids.json :: jid.text.074 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 688 | P1-688 | jid.text | jids.json :: jid.text.075 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 689 | P1-689 | jid.text | jids.json :: jid.text.076 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 690 | P1-690 | jid.text | jids.json :: jid.text.077 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 691 | P1-691 | jid.text | jids.json :: jid.text.078 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 692 | P1-692 | jid.text | jids.json :: jid.text.079 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 693 | P1-693 | jid.text | jids.json :: jid.text.080 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 694 | P1-694 | jid.text | jids.json :: jid.text.081 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 695 | P1-695 | jid.text | jids.json :: jid.text.082 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 696 | P1-696 | jid.text | jids.json :: jid.text.083 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 697 | P1-697 | jid.text | jids.json :: jid.text.084 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 698 | P1-698 | jid.text | jids.json :: jid.text.085 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 699 | P1-699 | jid.text | jids.json :: jid.text.086 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 700 | P1-700 | jid.text | jids.json :: jid.text.087 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 701 | P1-701 | jid.text | jids.json :: jid.text.088 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 702 | P1-702 | jid.text | jids.json :: jid.text.089 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 703 | P1-703 | jid.text | jids.json :: jid.text.090 | Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none |
| 704 | P1-704 | jid.ctor | jids.json :: jid.ctor.new_pn | constructor fields+display+predicates |
| 705 | P1-705 | jid.ctor | jids.json :: jid.ctor.pn | constructor fields+display+predicates |
| 706 | P1-706 | jid.ctor | jids.json :: jid.ctor.lid | constructor fields+display+predicates |
| 707 | P1-707 | jid.ctor | jids.json :: jid.ctor.status_broadcast | constructor fields+display+predicates |
| 708 | P1-708 | jid.ctor | jids.json :: jid.ctor.group | constructor fields+display+predicates |
| 709 | P1-709 | jid.ctor | jids.json :: jid.ctor.newsletter | constructor fields+display+predicates |
| 710 | P1-710 | jid.ctor | jids.json :: jid.ctor.pn_device | constructor fields+display+predicates |
| 711 | P1-711 | jid.ctor | jids.json :: jid.ctor.lid_device | constructor fields+display+predicates |
| 712 | P1-712 | jid.ctor | jids.json :: jid.ctor.default | constructor fields+display+predicates |
| 713 | P1-713 | jid.transform | jids.json :: jid.transform.0 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 714 | P1-714 | jid.transform | jids.json :: jid.transform.1 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 715 | P1-715 | jid.transform | jids.json :: jid.transform.2 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 716 | P1-716 | jid.transform | jids.json :: jid.transform.3 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 717 | P1-717 | jid.transform | jids.json :: jid.transform.4 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 718 | P1-718 | jid.transform | jids.json :: jid.transform.5 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 719 | P1-719 | jid.transform | jids.json :: jid.transform.6 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 720 | P1-720 | jid.transform | jids.json :: jid.transform.7 | with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly |
| 721 | P1-721 | jid.long_user | jids.json :: jid.long_user | long-user display/non_ad_arc/push_jid_to_string/push_jid_to_compact/empty-user rendering |
| 722 | P1-722 | jid.identity | jids.json :: jid.identity.0 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 723 | P1-723 | jid.identity | jids.json :: jid.identity.1 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 724 | P1-724 | jid.identity | jids.json :: jid.identity.2 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 725 | P1-725 | jid.identity | jids.json :: jid.identity.3 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 726 | P1-726 | jid.identity | jids.json :: jid.identity.4 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 727 | P1-727 | jid.identity | jids.json :: jid.identity.5 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 728 | P1-728 | jid.identity | jids.json :: jid.identity.6 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 729 | P1-729 | jid.identity | jids.json :: jid.identity.7 | eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid |
| 730 | P1-730 | jid.conversions | jids.json :: jid.conversions | From<Jid>/From<&Jid>/From<JidRef> for String/Jid, TryFrom<String> ok+error |
| 731 | P1-731 | marshal.variants | marshal_variants.json :: marshal.small | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 732 | P1-732 | marshal.variants | marshal_variants.json :: marshal.attrs_24 | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 733 | P1-733 | marshal.variants | marshal_variants.json :: marshal.children_64 | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 734 | P1-734 | marshal.variants | marshal_variants.json :: marshal.children_1000 | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 735 | P1-735 | marshal.variants | marshal_variants.json :: marshal.scalar_8k | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 736 | P1-736 | marshal.variants | marshal_variants.json :: marshal.scalar_100k | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 737 | P1-737 | marshal.variants | marshal_variants.json :: marshal.string_20k | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 738 | P1-738 | marshal.variants | marshal_variants.json :: marshal.nested_grandchildren | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 739 | P1-739 | marshal.variants | marshal_variants.json :: marshal.jid_heavy | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 740 | P1-740 | marshal.variants | marshal_variants.json :: marshal.encode_error_ad_device | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 741 | P1-741 | marshal.variants | marshal_variants.json :: marshal.encode_error_list_too_big | all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node |
| 742 | P1-742 | marshal.failing_writer | marshal_variants.json :: marshal.failing_writer_0 | marshal_to failing sink: Io error kind/message and partial bytes written exactly |
| 743 | P1-743 | marshal.failing_writer | marshal_variants.json :: marshal.failing_writer_1 | marshal_to failing sink: Io error kind/message and partial bytes written exactly |
| 744 | P1-744 | marshal.failing_writer | marshal_variants.json :: marshal.failing_writer_5 | marshal_to failing sink: Io error kind/message and partial bytes written exactly |
| 745 | P1-745 | marshal.failing_writer | marshal_variants.json :: marshal.failing_writer_10000 | marshal_to failing sink: Io error kind/message and partial bytes written exactly |
| 746 | P1-746 | encoder.direct | marshal_variants.json :: encoder.new_vec_only | Encoder::new_vec + operation: buffer bytes / error exactly |
| 747 | P1-747 | encoder.direct | marshal_variants.json :: encoder.write_string_token | Encoder::new_vec + operation: buffer bytes / error exactly |
| 748 | P1-748 | encoder.direct | marshal_variants.json :: encoder.write_string_empty | Encoder::new_vec + operation: buffer bytes / error exactly |
| 749 | P1-749 | encoder.direct | marshal_variants.json :: encoder.write_string_nibble | Encoder::new_vec + operation: buffer bytes / error exactly |
| 750 | P1-750 | encoder.direct | marshal_variants.json :: encoder.write_string_jid | Encoder::new_vec + operation: buffer bytes / error exactly |
| 751 | P1-751 | encoder.direct | marshal_variants.json :: encoder.write_bytes_with_len_small | Encoder::new_vec + operation: buffer bytes / error exactly |
| 752 | P1-752 | encoder.direct | marshal_variants.json :: encoder.write_bytes_with_len_256 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 753 | P1-753 | encoder.direct | marshal_variants.json :: encoder.write_list_start_0 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 754 | P1-754 | encoder.direct | marshal_variants.json :: encoder.write_list_start_1 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 755 | P1-755 | encoder.direct | marshal_variants.json :: encoder.write_list_start_255 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 756 | P1-756 | encoder.direct | marshal_variants.json :: encoder.write_list_start_256 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 757 | P1-757 | encoder.direct | marshal_variants.json :: encoder.write_list_start_65535 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 758 | P1-758 | encoder.direct | marshal_variants.json :: encoder.write_list_start_65536 | Encoder::new_vec + operation: buffer bytes / error exactly |
| 759 | P1-759 | encoder.direct | marshal_variants.json :: encoder.write_jid_owned_ad | Encoder::new_vec + operation: buffer bytes / error exactly |
| 760 | P1-760 | encoder.direct | marshal_variants.json :: encoder.write_jid_owned_error | Encoder::new_vec + operation: buffer bytes / error exactly |
| 761 | P1-761 | encoder.direct | marshal_variants.json :: encoder.write_jid_ref_interop | Encoder::new_vec + operation: buffer bytes / error exactly |
| 762 | P1-762 | encoder.direct | marshal_variants.json :: encoder.write_node_twice | Encoder::new_vec + operation: buffer bytes / error exactly |
| 763 | P1-763 | encoder.direct | marshal_variants.json :: encoder.byte_writer_trait | Encoder::new_vec + operation: buffer bytes / error exactly |
| 764 | P1-764 | attrs.parser_owned | attrs.json :: attrs.rich_owned | AttrParser op sequence: every result + accumulated errors after each op + ok/finish exactly (bool coercions, u64/i64 edges, jid parse errors, duplicates first-wins) |
| 765 | P1-765 | attrs.parser_ref | attrs.json :: attrs.rich_ref | AttrParserRef op sequence incl optional_jid_result/required_jid: results + accumulated errors (message wording differs from owned) + ok/finish |
| 766 | P1-766 | attrs.parser_owned | attrs.json :: attrs.required_jid_owned | AttrParser::required_jid ok/invalid/missing exactly |
| 767 | P1-767 | attrs.parser_owned | attrs.json :: attrs.empty_owned | empty-attrs parser: defaults + required errors accumulation |
| 768 | P1-768 | attrs.parser_ref | attrs.json :: attrs.empty_ref | empty-attrs ref parser: defaults + required errors accumulation |
| 769 | P1-769 | node.api | node_api.json :: builder.chain | NodeBuilder new/attr/attrs (insert replaces)/children/build node+packed |
| 770 | P1-770 | node.api | node_api.json :: builder.dynamic_bytes | NodeBuilder::new_dynamic + bytes content |
| 771 | P1-771 | node.api | node_api.json :: builder.content_forms | builder string_content/children_vec/apply_content overwrite+None/default |
| 772 | P1-772 | node.api | node_api.json :: attrs_container.ops | Attrs insert-replaces/push-duplicates/push_value/get/contains/keys/iter/into_iter/from_iterator/len/is_empty/with_capacity/eq/debug |
| 773 | P1-773 | node.api | node_api.json :: attrs_ref.ops | AttrsRef from_vec empty/slice/len/is_empty/as_slice/iter/from_iterator/eq |
| 774 | P1-774 | node.api | node_api.json :: node_value.conversions | NodeValue From all int types extremes/bool/string/jid, default, display, eq str/String, to_jid, debug |
| 775 | P1-775 | node.api | node_api.json :: value_ref.ops | ValueRef as_str/as_jid/to_jid/to_node_value/display/eq/debug |
| 776 | P1-776 | node.api | node_api.json :: node_str.ops | NodeStr default/deref/display/debug/eq/hash/to_compact_string/From |
| 777 | P1-777 | node.api | node_api.json :: node.navigation | Node/NodeRef children/path/by-tag/optional/content_as_string lossy, get_attr/attrs_iter/content_bytes/str/nodes, to_owned/as_node_ref, constructors/default/debug |
| 778 | P1-778 | node.api | node_api.json :: owned_node_ref.ops | OwnedNodeRef new/get/to_owned_node/backing_bytes verbatim/slice_bytes/navigation/content accessors/debug |
| 779 | P1-779 | node.api | node_api.json :: owned_node_ref.error_empty | OwnedNodeRef::new error exactly (node bytes expected, not packed) |
| 780 | P1-780 | node.api | node_api.json :: owned_node_ref.error_garbage | OwnedNodeRef::new error exactly (node bytes expected, not packed) |
| 781 | P1-781 | node.api | node_api.json :: owned_node_ref.error_packed_with_format | OwnedNodeRef::new error exactly (node bytes expected, not packed) |
| 782 | P1-782 | node.api | node_api.json :: owned_node_ref.error_leftover | OwnedNodeRef::new error exactly (node bytes expected, not packed) |
| 783 | P1-783 | stream.walk | stream.json :: stream.walk_all.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 784 | P1-784 | stream.walk | stream.json :: stream.walk_all.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 785 | P1-785 | stream.walk | stream.json :: stream.walk_all.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 786 | P1-786 | stream.walk | stream.json :: stream.descend.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 787 | P1-787 | stream.walk | stream.json :: stream.descend.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 788 | P1-788 | stream.walk | stream.json :: stream.descend.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 789 | P1-789 | stream.walk | stream.json :: stream.close_skips.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 790 | P1-790 | stream.walk | stream.json :: stream.close_skips.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 791 | P1-791 | stream.walk | stream.json :: stream.close_skips.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 792 | P1-792 | stream.walk | stream.json :: stream.close_at_root_before_open.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 793 | P1-793 | stream.walk | stream.json :: stream.close_at_root_before_open.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 794 | P1-794 | stream.walk | stream.json :: stream.close_at_root_before_open.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 795 | P1-795 | stream.walk | stream.json :: stream.finish_without_reading.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 796 | P1-796 | stream.walk | stream.json :: stream.finish_without_reading.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 797 | P1-797 | stream.walk | stream.json :: stream.finish_without_reading.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 798 | P1-798 | stream.walk | stream.json :: stream.open_twice_root.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 799 | P1-799 | stream.walk | stream.json :: stream.open_twice_root.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 800 | P1-800 | stream.walk | stream.json :: stream.open_twice_root.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 801 | P1-801 | stream.walk | stream.json :: stream.next_child_at_root.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 802 | P1-802 | stream.walk | stream.json :: stream.next_child_at_root.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 803 | P1-803 | stream.walk | stream.json :: stream.next_child_at_root.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 804 | P1-804 | stream.walk | stream.json :: stream.finish_twice.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 805 | P1-805 | stream.walk | stream.json :: stream.finish_twice.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 806 | P1-806 | stream.walk | stream.json :: stream.finish_twice.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 807 | P1-807 | stream.walk | stream.json :: stream.partial_then_finish.plain_packed | NodeStream scripted walk: each op result/error + depth exactly |
| 808 | P1-808 | stream.walk | stream.json :: stream.partial_then_finish.node_bytes | NodeStream scripted walk: each op result/error + depth exactly |
| 809 | P1-809 | stream.walk | stream.json :: stream.partial_then_finish.compressed | NodeStream scripted walk: each op result/error + depth exactly |
| 810 | P1-810 | stream.walk | stream.json :: stream.scalar_root | scalar/empty root stream walk exactly |
| 811 | P1-811 | stream.walk | stream.json :: stream.empty_root | scalar/empty root stream walk exactly |
| 812 | P1-812 | stream.walk | stream.json :: stream.bytes_root | scalar/empty root stream walk exactly |
| 813 | P1-813 | stream.walk | stream.json :: stream.empty_children_root | scalar/empty root stream walk exactly |
| 814 | P1-814 | stream.malformed | stream.json :: stream.malformed.empty_packed | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 815 | P1-815 | stream.malformed | stream.json :: stream.malformed.format_only | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 816 | P1-816 | stream.malformed | stream.json :: stream.malformed.garbage | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 817 | P1-817 | stream.malformed | stream.json :: stream.malformed.leftover | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 818 | P1-818 | stream.malformed | stream.json :: stream.malformed.truncated | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 819 | P1-819 | stream.malformed | stream.json :: stream.malformed.compressed_truncated | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 820 | P1-820 | stream.malformed | stream.json :: stream.malformed.compressed_corrupt_adler | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 821 | P1-821 | stream.malformed | stream.json :: stream.malformed.compressed_trailing | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 822 | P1-822 | stream.malformed | stream.json :: stream.malformed.child_no_tag | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 823 | P1-823 | stream.malformed | stream.json :: stream.malformed.child_non_string_key | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 824 | P1-824 | stream.malformed | stream.json :: stream.malformed.child_invalid_nibble_skipped | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 825 | P1-825 | stream.malformed | stream.json :: stream.malformed.format_1_plain | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 826 | P1-826 | stream.malformed | stream.json :: stream.malformed.format_3_compressed | malformed stream: ctor error or walk errors exactly (skip validation == tree decoder) |
| 827 | P1-827 | stream.depth | stream.json :: stream.depth_cap | stream open depth cap 128 exactly, then finish error |
| 828 | P1-828 | stream.into_inflated | stream.json :: stream.into_inflated_after_peek | into_inflated after root peek == unpack bytes |
| 829 | P1-829 | stream.into_inflated | stream.json :: stream.into_inflated_plain | into_inflated on plain payload is none |
| 830 | P1-830 | stream.into_inflated | stream.json :: stream.into_inflated_after_consume | into_inflated after consuming a child is none |
| 831 | P1-831 | stream.into_inflated | stream.json :: stream.into_inflated_truncated | into_inflated truncated zlib error exactly |
| 832 | P1-832 | stream.fanout | stream.json :: stream.fanout_1000.plain | 1000-child fanout walk: root head, count, first/last child, finish |
| 833 | P1-833 | stream.fanout | stream.json :: stream.fanout_1000.compressed | 1000-child fanout walk: root head, count, first/last child, finish |
| 834 | P1-834 | zlib.pooled | zlib.json :: zlib.pooled.empty.max_exact | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 835 | P1-835 | zlib.pooled | zlib.json :: zlib.pooled.empty.max_over_by_one_needed | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 836 | P1-836 | zlib.pooled | zlib.json :: zlib.pooled.empty.max_huge | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 837 | P1-837 | zlib.pooled | zlib.json :: zlib.pooled.small.max_exact | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 838 | P1-838 | zlib.pooled | zlib.json :: zlib.pooled.small.max_over_by_one_needed | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 839 | P1-839 | zlib.pooled | zlib.json :: zlib.pooled.small.max_zero | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 840 | P1-840 | zlib.pooled | zlib.json :: zlib.pooled.small.max_huge | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 841 | P1-841 | zlib.pooled | zlib.json :: zlib.pooled.pattern_100k.max_exact | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 842 | P1-842 | zlib.pooled | zlib.json :: zlib.pooled.pattern_100k.max_over_by_one_needed | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 843 | P1-843 | zlib.pooled | zlib.json :: zlib.pooled.pattern_100k.max_huge | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 844 | P1-844 | zlib.pooled | zlib.json :: zlib.pooled.zeros_1m.max_exact | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 845 | P1-845 | zlib.pooled | zlib.json :: zlib.pooled.zeros_1m.max_over_by_one_needed | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 846 | P1-846 | zlib.pooled | zlib.json :: zlib.pooled.zeros_1m.max_huge | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 847 | P1-847 | zlib.pooled | zlib.json :: zlib.pooled.randomish_10k.max_exact | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 848 | P1-848 | zlib.pooled | zlib.json :: zlib.pooled.randomish_10k.max_over_by_one_needed | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 849 | P1-849 | zlib.pooled | zlib.json :: zlib.pooled.randomish_10k.max_huge | decompress_zlib_pooled(compressed, max) result/error exactly (max boundary) |
| 850 | P1-850 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.empty_input | decompress_zlib_pooled corrupt input error kind/message exactly |
| 851 | P1-851 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.garbage | decompress_zlib_pooled corrupt input error kind/message exactly |
| 852 | P1-852 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.truncated_half | decompress_zlib_pooled corrupt input error kind/message exactly |
| 853 | P1-853 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.truncated_adler | decompress_zlib_pooled corrupt input error kind/message exactly |
| 854 | P1-854 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.bad_adler | decompress_zlib_pooled corrupt input error kind/message exactly |
| 855 | P1-855 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.trailing_garbage | decompress_zlib_pooled corrupt input error kind/message exactly |
| 856 | P1-856 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.header_only | decompress_zlib_pooled corrupt input error kind/message exactly |
| 857 | P1-857 | zlib.pooled_corrupt | zlib.json :: zlib.pooled_corrupt.gzip_not_zlib | decompress_zlib_pooled corrupt input error kind/message exactly |
| 858 | P1-858 | zlib.reader | zlib.json :: zlib.reader.chunk_4096 | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 859 | P1-859 | zlib.reader | zlib.json :: zlib.reader.chunk_1 | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 860 | P1-860 | zlib.reader | zlib.json :: zlib.reader.chunk_0_clamped | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 861 | P1-861 | zlib.reader | zlib.json :: zlib.reader.chunk_huge | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 862 | P1-862 | zlib.reader | zlib.json :: zlib.reader.max_exact | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 863 | P1-863 | zlib.reader | zlib.json :: zlib.reader.max_under | InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly |
| 864 | P1-864 | zlib.read_to_end | zlib.json :: zlib.read_to_end.plain | InflateReader::read_to_end result/error exactly |
| 865 | P1-865 | zlib.read_to_end | zlib.json :: zlib.read_to_end.after_peek_consume | InflateReader::read_to_end result/error exactly |
| 866 | P1-866 | zlib.read_to_end | zlib.json :: zlib.read_to_end.max_under | InflateReader::read_to_end result/error exactly |
| 867 | P1-867 | zlib.read_to_end | zlib.json :: zlib.read_to_end.truncated | InflateReader::read_to_end result/error exactly |
| 868 | P1-868 | zlib.read_to_end | zlib.json :: zlib.read_to_end.empty_payload | InflateReader::read_to_end result/error exactly |
| 869 | P1-869 | zlib.pool | zlib.json :: zlib.pool_retention | pool retention sequence: warm/drain/parked_states/set_pool_retention effects exactly (single thread) |
| 870 | P1-870 | zlib.pool | zlib.json :: zlib.reuse_after_error | pooled state not poisoned by corrupt input |
| 871 | P1-871 | diagnostics.protocol_text | diagnostics.json :: diag.protocol_text | ProtocolText display/debug exactly for tokens, numeric codes, atoms, empty, free text, >128B |
| 872 | P1-872 | diagnostics.observed_id | diagnostics.json :: diag.observed_id | ObservedId id#<16 hex> shape, stable per input, distinct across inputs, debug==display; observe_token stable/distinct |
| 873 | P1-873 | diagnostics.observe_jid | diagnostics.json :: diag.observe_jid | Jid::observe redaction: pn#/legacy-group prefix shape, unredacted servers exact, agent/device suffix preserved |
| 874 | P1-874 | diagnostics.observe_str | diagnostics.json :: diag.observe_str | observe_str redaction/fallback ?# shape, bare server exact |
| 875 | P1-875 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.iq_id | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 876 | P1-876 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.message_full | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 877 | P1-877 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.unknown_tag | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 878 | P1-878 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.error_code | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 879 | P1-879 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.many_attrs | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 880 | P1-880 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.many_children | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 881 | P1-881 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.deep | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 882 | P1-882 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.text_content | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 883 | P1-883 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.empty | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 884 | P1-884 | diagnostics.node_summary | diagnostics.json :: diag.node_summary.backoff | NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children |
| 885 | P1-885 | serde.node | serde.json :: serde.node.bare | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 886 | P1-886 | serde.node | serde.json :: serde.node.attrs_string | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 887 | P1-887 | serde.node | serde.json :: serde.node.attrs_jid | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 888 | P1-888 | serde.node | serde.json :: serde.node.content_string | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 889 | P1-889 | serde.node | serde.json :: serde.node.content_bytes | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 890 | P1-890 | serde.node | serde.json :: serde.node.content_nodes | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 891 | P1-891 | serde.node | serde.json :: serde.node.duplicate_attrs | Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical |
| 892 | P1-892 | serde.components | serde.json :: serde.components | serde JSON shapes of Jid/JidRef/Server/NodeValue/ValueRef/Attrs/NodeContent/NodeStr exactly |
| 893 | P1-893 | serde.deserialize | serde.json :: serde.deserialize.node_minimal | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 894 | P1-894 | serde.deserialize | serde.json :: serde.deserialize.node_legacy_server_jid | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 895 | P1-895 | serde.deserialize | serde.json :: serde.deserialize.node_unknown_server | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 896 | P1-896 | serde.deserialize | serde.json :: serde.deserialize.node_missing_tag | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 897 | P1-897 | serde.deserialize | serde.json :: serde.deserialize.node_extra_field | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 898 | P1-898 | serde.deserialize | serde.json :: serde.deserialize.jid_legacy | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 899 | P1-899 | serde.deserialize | serde.json :: serde.deserialize.jid_missing_agent | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 900 | P1-900 | serde.deserialize | serde.json :: serde.deserialize.server_legacy | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 901 | P1-901 | serde.deserialize | serde.json :: serde.deserialize.server_unknown | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 902 | P1-902 | serde.deserialize | serde.json :: serde.deserialize.server_number | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 903 | P1-903 | serde.deserialize | serde.json :: serde.deserialize.node_value_string | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 904 | P1-904 | serde.deserialize | serde.json :: serde.deserialize.node_value_bad_variant | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 905 | P1-905 | serde.deserialize | serde.json :: serde.deserialize.content_bytes | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 906 | P1-906 | serde.deserialize | serde.json :: serde.deserialize.content_bytes_over | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 907 | P1-907 | serde.deserialize | serde.json :: serde.deserialize.attrs_pairs | deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected) |
| 908 | P1-908 | error.taxonomy | error_taxonomy.json :: error.io | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 909 | P1-909 | error.taxonomy | error_taxonomy.json :: error.invalid_token | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 910 | P1-910 | error.taxonomy | error_taxonomy.json :: error.invalid_node | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 911 | P1-911 | error.taxonomy | error_taxonomy.json :: error.non_string_key | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 912 | P1-912 | error.taxonomy | error_taxonomy.json :: error.attr_parse | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 913 | P1-913 | error.taxonomy | error_taxonomy.json :: error.missing_attr | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 914 | P1-914 | error.taxonomy | error_taxonomy.json :: error.invalid_utf8 | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 915 | P1-915 | error.taxonomy | error_taxonomy.json :: error.zlib | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 916 | P1-916 | error.taxonomy | error_taxonomy.json :: error.jid_invalid_format | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 917 | P1-917 | error.taxonomy | error_taxonomy.json :: error.jid_parse | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 918 | P1-918 | error.taxonomy | error_taxonomy.json :: error.unexpected_eof | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 919 | P1-919 | error.taxonomy | error_taxonomy.json :: error.empty_data | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 920 | P1-920 | error.taxonomy | error_taxonomy.json :: error.leftover | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 921 | P1-921 | error.taxonomy | error_taxonomy.json :: error.attr_list | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 922 | P1-922 | error.taxonomy | error_taxonomy.json :: error.max_depth | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 923 | P1-923 | error.taxonomy | error_taxonomy.json :: error.plan_mismatch | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 924 | P1-924 | error.taxonomy | error_taxonomy.json :: error.unexpected_format_byte | BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly |
| 925 | P1-925 | error.taxonomy | error_taxonomy.json :: error.from_conversions | From conversions io/utf8/jid/parse-int + JidError display/debug/source |
| 926 | P1-926 | invariant.roundtrip_generated | checks.json | runner generates 2000 nodes with seeded xorshift64 (seed 0x9E3779B97F4A7C15): depth<=5, attrs<=6 (keys/values from token/nibble/hex/raw/unicode/jid-string alphabets, duplicates allowed), content none/string/bytes(<=300B)/children; for each: marshal either errors only with InvalidNode/AttrParse or decode(marshal) succeeds or fails only with MaxDepthExceeded/AttrParse, and reencode(decode) is byte-stable; never trap |
| 927 | P1-927 | invariant.roundtrip_lossless_subset | checks.json | 1000 generated lossless-subset nodes (no '@' in strings, string content nibble-alphabet non-empty, unique attr keys; proptest grammar of tests/roundtrip_proptest.rs): decode(marshal(node)) == node exactly and marshal(decode) == marshal(node) |
| 928 | P1-928 | invariant.decode_prefixes_never_trap | checks.json | every prefix of every node_bytes/packed fixture input: unmarshal_ref/unmarshal_packed_ref returns ok or typed error, never trap/panic/abort |
| 929 | P1-929 | invariant.decode_bitflips_never_trap | checks.json | every single-bit flip of every fixture wire <=64B (and sampled flips of larger): decode returns ok or typed error, never trap; ok results reencode without trap |
| 930 | P1-930 | invariant.decode_random_never_trap | checks.json | 100000 seeded random byte strings (len 0..512, xorshift64 seed 0xD1B54A32D192ED03): unmarshal_ref, NodeStream finish, OwnedNodeRef::new all return ok/typed error, never trap, bounded time |
| 931 | P1-931 | invariant.stream_tree_equivalence | checks.json | for every nodes.json/decode_only.json wire and 1000 generated nodes: NodeStream walk (open/next_child/close/finish) yields same tag/attrs/content tree as unmarshal_ref, same error code on malformed input when fully walked |
| 932 | P1-932 | invariant.marshal_variants_equivalence | checks.json | for 1000 generated nodes (incl. >24 attrs, >64 children, >8KiB scalar shapes): marshal/marshal_auto/marshal_exact/marshal_shallow/marshal_to/marshal_to_vec and ref variants all byte-identical or same error code |
| 933 | P1-933 | invariant.token_lookup_mutation | checks.json | for every table token, every single-byte substitution/deletion/insertion probe: index_of_token returns some only if probe is itself a table token, with that token's index; never trap |
| 934 | P1-934 | invariant.jid_parse_never_trap | checks.json | 100000 seeded strings over alphabet [0-9a-z.@:_+-] len 0..64: Jid parse/parse_jid_fast/parse_jid_ref/display/observe never trap; parsed JIDs display+reparse to equal-or-error as oracle grammar (agent-suppressed servers exempt from equality) |
| 935 | P1-935 | invariant.jid_constructed_roundtrip | checks.json | constructed JIDs (all servers, user [0-9-]{1,32}, agent only where rendered, any device/integrator): display reparse == original except integrator (not rendered) and empty user (bare server) |
| 936 | P1-936 | invariant.attrs_parser_never_trap | checks.json | generated attr lists (random keys/values incl jid-like/bool/numeric edges): every AttrParser/AttrParserRef getter returns value/typed error accumulation, never trap; ok() == errors empty; finish error is AttrList of accumulated |
| 937 | P1-937 | invariant.zlib_mutation_never_trap | checks.json | prefixes and bitflips of every zlib fixture input: decompress_zlib_pooled/InflateReader/unpack return ok or io/Zlib error, never trap, output never exceeds max+1 |
| 938 | P1-938 | invariant.serde_roundtrip_generated | checks.json | 500 generated nodes/JIDs: serde JSON serialize->deserialize == original (Node/Jid/Server/NodeValue/Attrs/NodeContent); NodeRef/OwnedNodeRef serialize identical to owned Node |
