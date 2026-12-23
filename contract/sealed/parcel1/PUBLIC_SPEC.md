# Parcela 1 (wacore/binary completo) — especificação pública para o Author

Entregável ao Author pelo Controller, **sem** os vetores esperados (selados).
Oráculo de comportamento: `oxidezap/whatsapp-rust` @
`3c7875effacf5bb2f584f55471f21f4dcb32b895`, crate `wacore/binary`
(`wacore-binary`, feature `serde` ligada). Divergência Blood×Rust = bug do
port, inclusive assimetrias e bugs do oráculo marcados abaixo. Blood 0.0.19,
só std, zero deps. A tabela de tokens é dado de protocolo: o Controller
entrega `fixtures/tokens.json` como tabela (não é vetor de teste).

Escopo: a crate inteira — codec de node, tokens, JID, marshal/unmarshal,
encoder direto, attrs parser (owned e ref), builder, API de Node/NodeRef/
OwnedNodeRef, stream decoder, util de format byte, zlib pool + InflateReader,
diagnostics/redação, serde JSON, taxonomia de erros, constantes.
Fora: framing de transporte e Noise (crate `wacore/noise`, parcela 2; aqui só
as constantes de pattern/header que vivem em `consts`), alocação/zero-copy
como propriedade observável (contagem de allocs, inline capacity, identidade
de ponteiro), performance (gate de bench separado), feature `tracing-pii`
(desligada: redação sempre ativa), alvos wasm32/ESP32.

## 1. Constantes e tokens

`DICT_VERSION=3`; header de conexão `WA`+magic `6`+dict version (4 bytes);
patterns Noise XX/IK zero-padded a 32 bytes, XXfallback com 36 bytes sem pad.
Tags especiais: `LIST_EMPTY=0`, `DICTIONARY_0..3=236..239`, `INTEROP_JID=245`,
`FB_JID=246`, `AD_JID=247`, `LIST_8=248`, `LIST_16=249`, `JID_PAIR=250`,
`HEX_8=251`, `BINARY_8=252`, `BINARY_20=253`, `BINARY_32=254`, `NIBBLE_8=255`,
`PACKED_MAX=127`, `SINGLE_BYTE_MAX=256`. Bytes 240–244 não são token válido.
Tabela: 236 tokens simples (índices 0..235; 0 é a string vazia, nunca emitida
nem aceita como token — lookup de `""` é none e `get_single_token(0)` devolve
a string vazia) e 4×256 duplos (slots vazios = sem token; decode de slot
vazio é `InvalidToken(dict_byte)`). `index_of_token`: match exato, sensível a
caixa, sem trim; string maior que o maior token da tabela = none.
`get_single_token`/`get_double_token` fora da faixa = none.

## 2. Codec de node

Payload empacotado (`marshal`): 1 format byte (`0`=plain; bit `2`=zlib, só
inbound) + node bytes. O decoder de node **não** consome format byte.
`pack(node_bytes)` prefixa `0`. `unpack`: vazio → `EmptyData`; bit 2 ligado →
inflar zlib (teto 16 MiB descomprimido; lixo após o stream zlib é ignorado);
senão devolve o resto (qualquer outro bit ignorado, inclusive format 1/3/255
sem bit 2 = plain). `unpack_bytes` idem sobre buffer owned.
`check_plain_payload`: exige format `0` e ≥1 byte de node; format ≠0 →
`UnexpectedFormatByte(b)`; vazio ou só format → `EmptyData`.
`unmarshal_ref(node_bytes)` e `unmarshal_packed_ref(packed)` (este exige
plain via `check_plain_payload`, rejeita comprimido): sobrar byte após o
node → `LeftoverData(n)`.

Node no fio: lista de tamanho `1 + 2·attrs + (1 se conteúdo)`, depois tag,
pares chave/valor, conteúdo. Tamanho de lista: `0`→`LIST_EMPTY` (inválido
como node: sem tag), `<256`→`LIST_8`+u8, `≤65535`→`LIST_16`+u16 BE, maior →
`InvalidNode` no encode (vale para attrs+conteúdo e para nº de filhos).
Decode aceita as formas não-canônicas (`LIST_16` pequeno, `BINARY_20/32`
curto, comprimento u20 com nibble alto mascarado: só os 20 bits baixos
contam). Profundidade: decode rejeita `depth >= 128` (raiz = 0) com
`MaxDepthExceeded` antes de recursar; o encode não impõe teto (node fundo
codifica e o próprio decode rejeita — assimetria pinada).

String (tag/chave/valor/conteúdo-string) classificada nesta ordem: vazia →
`BINARY_8,0`; token da tabela (simples 1 byte, duplo `DICTIONARY_d`+índice);
packed nibble (só `[0-9.-]`, ≤127); packed hex (só `[0-9A-F]` maiúsculo,
≤127); JID (contém `@`, ≤48 bytes); senão raw `BINARY_8/20/32` por
comprimento (`<256`, `<2^20`, resto; comprimentos BE, 20 bits nos 3 bytes
baixos). String >127 bytes nunca classifica (raw direto). Dígitos puros são
nibble, não hex; hex minúsculo é raw. Packed: tag + byte
`(ceil(len/2) | 0x80 se ímpar)` + nibbles (alto primeiro; pad ímpar = 15;
nibble: dígito, `-`=10, `.`=11; hex: dígito/`A-F`=10–15).

Conteúdo `bytes`: sempre `BINARY_8/20/32`+payload opaco. Conteúdo `nodes`:
lista (tamanho = nº de filhos) + filhos; lista vazia de filhos codifica
`LIST_EMPTY` e decodifica como conteúdo ausente. Conteúdo `string`: como
string acima — string raw volta do decode como `bytes`, vazia volta como
`bytes` vazio, token/packed volta como string, cara-de-JID volta como string
renderizada do JID. Essas assimetrias são contrato.

Decode de valor: token simples/duplo → string; `BINARY_*` → string UTF-8
validada em posição de string (overlong/surrogate rejeitados,
`InvalidUtf8` com `valid_up_to`/`error_len` do validador) e bytes opacos em
posição de conteúdo; packed → string (nibble 12/13/14 → `InvalidToken(nibble)`
reportando a metade ruim na ordem do byte; pad 15 no meio decodifica como
byte 0 na string; flag ímpar descarta o último nibble seja ele pad ou não;
packed len 0 → string vazia); `LIST_EMPTY` → ausente (valor de attr vira
`""`, chave → `NonStringKey`, tag → `InvalidNode`, conteúdo → ausente;
`LIST_8,0`/`LIST_16,0` como conteúdo também = ausente, como node =
`InvalidNode`); formas JID → valor JID tipado em attr, string renderizada em
conteúdo/chave/tag. Lista como conteúdo = filhos. Truncamento em qualquer
leitura (u8/u16/u20/u32/payload/packed) → `UnexpectedEof`. Comprimento que
excede o buffer → `UnexpectedEof`, nunca alocação proporcional ao
comprimento declarado.

## 3. JID

Tipado `{user, server, agent, device, integrator}`. Servers (11):
`s.whatsapp.net`(Pn, default) `lid` `g.us` `broadcast` `newsletter` `hosted`
`hosted.lid` `msgr` `interop` `bot` `call`; `c.us` é grafia legada de Pn,
colapsa em toda entrada (texto, fio, serde) e nunca é emitida.
`Server`: `as_str`/display, `user_server` (Hosted→Pn, HostedLid→Lid),
`with_hosting`, `is_pn_family` {Pn,Hosted}, `is_lid_family` {Lid,HostedLid},
`renders_agent` = fora de {Pn,Lid,Hosted,HostedLid}, `carries_phone_number`
{Pn,Hosted,Messenger,Interop}, igualdade com string pela grafia canônica,
`parse_known`/`TryFrom` (desconhecido → erro `unknown server (N bytes)`,
sem ecoar o input). Constantes de server + `STATUS_BROADCAST_USER="status"`,
`PSA_USER="0"`.

Display: `user[.agent][:device]@server`; agent só renderiza se >0 e
`renders_agent`; device só se >0; user vazio → só o server (agent/device
somem). Integrator nunca renderiza. `push_to`/`write_display_to`/
`push_jid_to_string`/`push_jid_to_compact`/`jid_ref_to_compact` = display.
`to_non_ad_string`/`to_non_ad_arc_str`: `user@server` sem agent/device.
`to_phash_form_string`/`push_phash_form_to`: `user.0:device@server` (agent
literal 0, device sempre, mesmo 0); user vazio → só server.

Parse de texto (`Jid::from_str`, `TryFrom<String>`): caminho rápido
(`parse_jid_fast`/`parse_jid_ref`) + fallback de compatibilidade.
- Sem `@`: o input inteiro é o server; conhecido → user vazio; desconhecido
  → erro. `@server` idem. Server desconhecido com user → erro
  `unknown server (N bytes)`.
- `@lid`: ponto é do user (sem agent); device após último `:`.
- Demais servers (e desconhecidos no fast): device após `:` (primeiro `:` do
  fast; último `:` do fallback), agent após último `.` antes do device.
- Device/agent numéricos: gramática decimal com `+` opcional e zeros à
  esquerda; device fora de u16 ou não-numérico no caminho rápido vira
  device 0 e o sufixo some (não é erro); agent >255 ou não-numérico fica no
  user (não é erro). No fallback (server desconhecido/sem `@`/user vazio),
  device não-numérico/fora de faixa é erro de parse-int e agent >255 é erro
  `Agent component out of range: N` — a ordem é device antes de agent e
  server por último. Sem trim: espaço no user fica, espaço no server torna
  o server desconhecido.
- `parse_jid_fast`: none sem `@` ou com user vazio; senão devolve partes
  mesmo com server desconhecido (server como substring crua, inclusive
  `c.us` sem colapsar). `parse_jid_ref`: idem, mas none se server
  desconhecido; `c.us` colapsa para Pn.
- Integrator sempre 0 no parse de texto.

Construtores: `new/pn/lid/group/newsletter/pn_device/lid_device/
status_broadcast/default` (default = user vazio @Pn). Predicados
(`JidExt` p/ Jid e JidRef): `is_ad` (device>0 e server AD), `is_interop`
(Interop e integrator>0), `is_messenger` (Messenger e device>0), `is_group`,
`is_broadcast_list`/`is_status_broadcast` (user `status`), `is_psa`
(user `0` @Pn), `is_bot` (server Bot, ou Pn device 0 com user começando
`1313555` ou `131655500`), `is_newsletter`, `is_hosted` (device 99 ou
server hosted), `is_empty`, `is_same_user_as` (só user), `is_pn`, `is_lid`,
`user_base` (user até o primeiro `:`).
Transformações: `with_device`, `with_device_hosting` (família Pn/Lid troca
hosted; demais inalterados), `to_non_ad`/`into_non_ad` (zera agent+device,
mantém server e integrator), `to_user_jid` (idem + `user_server`),
`is_same_chat_as` (user+server+integrator+agent onde renderiza),
`matches_user_or_lid` (só user), `device_eq` (user+server+device),
`identity_agent` (agent ou 0 onde não renderiza), `device_key`
(user+server+device).
Identidade: igualdade/hash de Jid/JidRef (e cruzada) comparam user, server,
device, integrator e agent **normalizado** por `identity_agent` — agent
inerte em server AD não distingue identidade; integrator distingue sempre.
Hash exato não é pinado (função do candidato), mas iguais ⇒ hash igual.
`display_eq`/`display_eq_jid`: compara só o renderizado (integrator e agent
inerte invisíveis; user vazio compara só server).

JID tipado no fio (attr): device>0 e server ∈ {Pn,Lid,Hosted,HostedLid} →
`AD_JID` + domain byte (Pn 0, Lid 1, Hosted 128, HostedLid 129) + device u8
+ user como string; device >255 nesse caminho → erro
`AttrParse("AD_JID device id out of range: N")` (bytes parciais já escritos
no writer contam). Interop com integrator≠0 → `INTEROP_JID` + user + device
u16 BE + integrator u16 BE, **sem server** (o decode inbound espera server
`interop` depois: a saída do encoder não faz round-trip pelo próprio
decoder; o token seguinte é comido como server). Demais casos → `JID_PAIR` +
user (vazio → `LIST_EMPTY`) + server canônico como string; device/agent/
integrator fora desses caminhos somem no fio.
Decode: `AD_JID` domain 0/1/128/129 como acima; par com bit7 (exceto 129) →
Hosted; resto → `AttrParse("read_ad_jid - Invalid domain type encoding N")`;
user ausente (`LIST_EMPTY`) → `InvalidNode`, user vazio binário é aceito;
agent decodificado é 0. `JID_PAIR`: user/server ausentes viram `""`; server
desconhecido (incl. vazio) → `AttrParse("JID_PAIR unknown server (N bytes)")`;
`c.us` colapsa. `FB_JID` = user + device u16 + server, exige `msgr` senão
`InvalidNode`; user ausente → `InvalidNode`. `INTEROP_JID` inbound = user +
device u16 + integrator u16 + server, exige `interop` senão `InvalidNode`.

String com cara de JID no encode (≤48 bytes, contém `@`): mesmo fio, com
canonicalizações próprias — device só vira `AD_JID` se parseia como u8 e o
server é AD (senão o `:device` some no `JID_PAIR`, mesmo não-numérico ou
>255... atenção: device não-numérico **não** é separado, fica no user);
sufixo `_n` numérico no user é removido (`_x` fica); agent pontuado numérico
é removido em Pn/Hosted/HostedLid, mantido no user em Lid e nos servers que
renderizam agent; server conhecido é emitido na grafia canônica (`c.us`→
`s.whatsapp.net`), desconhecido vai verbatim no `JID_PAIR` (encode ok,
decode rejeita); user vazio → `LIST_EMPTY`.

## 4. Marshal e encoder direto

11 entrypoints, todos byte-idênticos entre si (ou mesmo erro) para o mesmo
node: `marshal`, `marshal_auto`, `marshal_exact`, `marshal_shallow`,
`marshal_to(writer)`, `marshal_to_vec(buffer)`, e os `marshal_ref*`
equivalentes sobre NodeRef (auto/exact/to/to_vec; não há shallow ref).
Estratégia de alocação (auto/exact/shallow) não muda bytes nem erros;
`PlanMismatch` é erro interno do exact que entrada válida nunca produz.
`marshal_to_vec`/`marshal_ref_to_vec` **limpam** o buffer antes de escrever
(prefixo prévio some). Writer que falha: `Io(kind, mensagem)` e os bytes
parciais já escritos permanecem.
`Encoder::new_vec(buffer)` limpa o buffer e escreve o format byte;
`write_string`, `write_bytes_with_len`, `write_list_start` (0/255/256/65535/
65536 como §2), `write_jid_owned`, `write_jid_ref`, `write_node` (owned e
ref via `EncodeNode`) escrevem sem format byte adicional; dois `write_node`
seguidos concatenam. `ByteWriter` é o trait do sink (`write_u8`/
`write_bytes`). Quirk do oráculo: `Encoder::new(writer)` é público mas o
tipo de retorno (`IoByteWriter`) é privado da crate — fora dela é
inutilizável; o comportamento equivalente é o de `marshal_to`.

## 5. Node, attrs, builder

`Node {tag, attrs, content}`, `NodeRef` borrowed equivalente,
`NodeContent::{Bytes,String,Nodes}`, `NodeContentRef` idem,
`NodeValue::{String,Jid}`, `ValueRef` idem, `NodeStr::{Borrowed,Owned}`
(compara/hash pelo conteúdo, default vazio, display/debug como string).
`Attrs`: lista ordenada com duplicatas; `insert` substitui a primeira
ocorrência da chave (mantém posição), `push`/`push_value` sempre anexam;
`get` devolve a primeira ocorrência; `contains_key`, `len`, `is_empty`,
`iter`, `keys`, iteração owned/borrowed, `from_iterator` mantém duplicatas,
`with_capacity` só reserva. `AttrsRef::{Empty,Slice}`: `from_vec` vazio →
Empty; `len/is_empty/as_slice/iter/from_iterator`, igualdade pelo conteúdo.
`NodeValue`: `as_str` (JID renderiza), `to_jid` (parse se string), display,
igualdade com string pelo renderizado, `From` de string/&str/CompactString/
Jid/&Jid/bool (`"true"`/`"false"`)/todos os inteiros (decimal), default =
string vazia. `ValueRef`: `as_str`, `as_jid` (só variante JID), `to_jid`,
`to_node_value` (preserva variante), `encode_value`, display/igualdade idem.
Navegação Node e NodeRef: `children`, `get_optional_child` (primeiro),
`get_children_by_tag` (todos, ordem), `get_optional_child_by_tag` (caminho;
caminho vazio = o próprio node), `content_as_string` (String direto; Bytes
com UTF-8 lossy — substituição U+FFFD; Nodes/ausente = none). NodeRef ainda:
`tag()`, `get_attr` (primeiro), `attrs_iter`, `content_bytes`/`content_str`/
`content_nodes` (só a variante certa), `to_owned`. Node: `new`, `default`
(tag vazia), `as_node_ref`, `attrs()` (parser). `NodeContent::as_content_ref`.
`NodeBuilder`: `new(tag)`/`new_dynamic`, `attr`/`attrs` (insert: substitui),
`children`/`children_vec`/`bytes`/`string_content`/`apply_content` (último
conteúdo vence; `apply_content(None)` limpa), `build`, `default` (tag vazia).
`OwnedNodeRef::new(node_bytes)` (sem format byte; packed com format byte é
erro de decode como qualquer lixo): `get`, `to_owned_node`, `backing_bytes`
(buffer verbatim), `slice_bytes` (subview do backing; slice vazia → vazio;
slice fora do buffer é panic no oráculo — candidato deve tratar como erro/
trap declarado, não é check), navegação e content accessors delegados,
debug = debug do node.

## 6. Attrs parser

`AttrParser` (owned) e `AttrParserRef` (ref) acumulam erros em `errors`;
getter que falha devolve default/none e registra; `ok()` = sem erros;
`finish()` = ok ou `AttrList(errors)` (clone: ver §9). Chave duplicada: a
primeira ocorrência vence em todos os getters. Valor JID onde se pede
string/número/bool é renderizado antes. Getters: `optional_string`,
`required_string` (ausente → erro imediato `MissingAttr(key)`, **não**
acumula), `optional_jid`, `jid` (ausente/inválido → JID default + erro
acumulado), `non_ad_jid`, `optional_bool_value`/`optional_bool`/`bool`,
`optional_u64`, `unix_time`/`optional_unix_time`/`unix_milli`/
`optional_unix_milli` (i64). Só o ref tem `optional_jid_result` e
`required_jid` com erro imediato; o owned também tem `required_jid`
imediato (ausente → `MissingAttr`, inválido → erro JID, nenhum acumula).
Bool de protocolo: `1/true/True/t/T/TRUE` e `0/false/False/f/F/FALSE`;
qualquer outro → erro acumulado. Números: parse decimal estrito do Rust
(`+7` ok em u64/i64; espaço, float, vazio, negativo em u64, overflow →
erro acumulado com a mensagem do parse-int). Mensagens de erro acumulado:
`Required attribute 'K' not found`; bool/u64/i64:
`Failed to parse bool|u64|i64 for key <ProtocolText(K)> (N bytes)[: causa]`
(a chave é redigida via ProtocolText, §8); JID inválido difere: owned
acumula o erro JID tipado, ref acumula
`AttrParse("Invalid JID for key <ProtocolText(K)> (N bytes)")`.

## 7. Stream decoder

`NodeStream::from_packed(packed)` (vazio → `EmptyData`; bit 2 → inflate sob
demanda com teto 16 MiB; outros bits = plain) e `from_node_bytes(bytes)`.
Cursor: `open()` lê a cabeça do próximo node (raiz ou próximo filho) e
desce, devolvendo `OpenNode {tag, attrs, content}` com
`OpenContent::{None, Children(n), Scalar(content)}`, `get_attr`, `attr_str`,
`child_count`; `next_child()` decodifica o próximo filho inteiro; `close()`
sai do node aberto pulando filhos não lidos (pular valida como o decoder de
árvore: tag ausente, chave não-string, nibble inválido etc. falham igual);
`finish()` consome o resto e exige fim exato (leftover → `LeftoverData(n)`;
comprimido exige stream zlib terminada com adler válido, senão
`Zlib("zlib stream truncated")`; lixo após o stream zlib é ignorado);
`depth()`, `is_compressed()`. Sem filho restante (ou raiz já lida),
`open`/`next_child` = none. `close` sem node aberto é ok. Erro de decode
consome o slot: chamadas seguintes seguem do estado resultante (pinado nos
traces). Profundidade: `open` além de 128 níveis → `MaxDepthExceeded`.
`into_inflated()`: só comprimido e antes de consumir qualquer byte (peek da
raiz com `open` não consome); devolve todos os node bytes inflados ou erro
zlib; plain ou já consumido → none.

## 8. Zlib e diagnostics

`decompress_zlib_pooled(compressed, max)`: inflate zlib (header+adler;
gzip rejeitado), saída > max → erro `InvalidData
"decompressed payload exceeds {max} bytes"`; truncado →
`"zlib stream truncated (no progress)"`; corrupto/adler → `"data error"`;
lixo após o stream é ignorado. `InflateReader::new(input, max)` /
`with_chunk(input, max, chunk)` (chunk 0 vira 1; `CHUNK=65536`):
`ensure(need)` bufferiza ≥need ou devolve false no fim (erro se corrupto ou
acima de max, mesma mensagem), `available`, `consume(n)` (clampa ao
bufferizado; n absurdamente grande perto de `usize::MAX` é bug do oráculo —
panic em debug/wrap em release — fora do contrato), `is_done`,
`total_out`, `compressed_progress` (consumido,total), `stream_ended`
(terminador+adler vistos; EOF sem isso = truncado), `read_to_end` (resto a
partir do não-consumido; sem terminador →
`"zlib stream truncated (no terminator)"`; acima de max → mesma mensagem de
excede). Pool por thread: `set_pool_retention(n)` (default 1; baixar não
evicta já estacionados), `warm_pool` (no-op se retenção 0 ou já há um),
`drain_pool`, `parked_states`; estado reusado após erro não fica envenenado;
leitores vivos simultâneos estacionam ao dropar até a retenção. O candidato
pode implementar o pool como estado equivalente observável por essas
operações (thread única nos checks).

Diagnostics (redação, `tracing-pii` desligada): `ObservedId` →
`id#<16 hex>`; `observe_token` estável por input dentro do processo,
distinto entre inputs, valor não pinado (chave por processo);
`ProtocolText`: código numérico ≤5 dígitos renderiza o número; token da
tabela ou átomo de protocolo conhecido renderiza ele mesmo; vazio →
`empty`; resto → `other(len=N)` (input >128 bytes nunca é átomo).
`Jid::observe`/`JidRef::observe`/`observe_str`: server que carrega telefone
→ `pn#<16hex>` + sufixos agent/device/server; grupo/broadcast legado
`<dígitos>-<resto>` → só o prefixo vira `pn#<hex>`; demais renderizam
inteiros; string que não parseia → `?#<16hex>`; server pelado conhecido
renderiza ele mesmo. `NodeSummary` (de Node ou NodeRef): `<tag attrs=N
body=none|bytes(n)|text(n)|children=n[...]>`, tag desconhecida → `unknown`;
só attrs selecionados aparecem (`id/stanza_id/message_id` redigidos,
`from/to/participant/recipient` observados, `code/error_code/error`
numéricos, `type/reason/status/stage/class/xmlns/text` via ProtocolText ou
número, `backoff/retry/v` numéricos curtos); orçamento: ≤32 nodes, ≤16
attrs/node, 3 níveis, ≤8 filhos listados, excedente vira `...`. Debug =
display em todos os wrappers.

## 9. Erros e serde

`BinaryError`: `Io`, `InvalidToken(u8)`, `InvalidNode`, `NonStringKey`,
`AttrParse(msg)`, `MissingAttr(key)`, `InvalidUtf8`, `Zlib(msg)`, `Jid`,
`UnexpectedEof`, `EmptyData`, `LeftoverData(n)`, `AttrList([...])`,
`MaxDepthExceeded`, `PlanMismatch`, `UnexpectedFormatByte(b)`. Display e
debug pinados por variante. Clone: `Io` mantém kind+mensagem; `Jid` degrada
para `InvalidFormat(display)` (clone de clone acumula prefixo); demais
fiéis. `source()`: só Io/InvalidUtf8/Jid. `From` de io/utf8/JidError.
`JidError::{InvalidFormat, Parse}`: display/debug/source (só Parse) e
`From<ParseIntError>`.

Serde JSON (feature `serde`): Node/NodeRef/OwnedNodeRef serializam idênticos
`{"tag":...,"attrs":[[k,{"String":v}|{"Jid":{...}}],...],"content":null|
{"Bytes":[n,...]}|{"String":v}|{"Nodes":[...]}}`; Jid/JidRef =
`{"user","server","agent","device","integrator"}` nessa ordem; Server =
string canônica; NodeValue/ValueRef = `{"String":v}`/`{"Jid":{...}}`; Attrs
= lista de pares; NodeContent = variante acima; NodeStr = string.
Deserialize: Node/Jid/Attrs/NodeValue/NodeContent/Server; campo faltante é
erro, campo extra é ignorado, variante desconhecida é erro, byte >255 é
erro, server `c.us` colapsa, server desconhecido rejeita com a mensagem de
`unknown server (N bytes)`. Mensagens de erro do framework JSON são pinadas
como observadas; candidato com outra lib JSON deve reproduzir categoria e,
onde registrado, a mensagem.

## 10. Invariantes (runner gera)

Round-trip gerado e subconjunto lossless, prefixos e bit-flips de todos os
fixtures sem trap, bytes aleatórios sem trap (decode/stream/owned), stream ≡
árvore, variantes de marshal equivalentes, mutação de token, parse de JID
sem trap e round-trip de JID construído, attrs parser sem trap, zlib mutado
sem trap e saída ≤ max+1, serde round-trip gerado. Trap/panic do candidato
em qualquer entrada é falha do check. Detalhe de cada gerador no próprio
check selado.
