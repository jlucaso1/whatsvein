use crate::common::*;
use serde_json::{json, Value};
use waproto::protobuf::encoding::{Reader, Tag, WireType};
use waproto::protobuf::DecodeError;

#[derive(Clone, Debug)]
pub enum Raw {
    Varint(u64),
    Fixed64(u64),
    Len(Vec<u8>),
    Group(Vec<(u32, Raw)>),
    Fixed32(u32),
}

fn read_value(
    reader: &mut Reader<'_>,
    num: u32,
    wire: WireType,
    depth: u32,
) -> Result<Raw, DecodeError> {
    match wire {
        WireType::Varint => Ok(Raw::Varint(reader.varint()?)),
        WireType::Fixed64 => Ok(Raw::Fixed64(reader.fixed64()?)),
        WireType::LengthDelimited => Ok(Raw::Len(reader.bytes()?.to_vec())),
        WireType::Fixed32 => Ok(Raw::Fixed32(reader.fixed32()?)),
        WireType::StartGroup => {
            let depth = depth
                .checked_sub(1)
                .ok_or(DecodeError::RecursionLimitExceeded)?;
            let mut fields = Vec::new();
            loop {
                let child = reader.tag()?;
                if child.wire_type() == WireType::EndGroup {
                    if child.field_number() == num {
                        break;
                    }
                    return Err(DecodeError::InvalidEndGroup(child.field_number()));
                }
                let v = read_value(reader, child.field_number(), child.wire_type(), depth)?;
                fields.push((child.field_number(), v));
            }
            Ok(Raw::Group(fields))
        }
        WireType::EndGroup => Err(DecodeError::InvalidWireType(4)),
        _ => Err(DecodeError::InvalidWireType(4)),
    }
}

pub fn walk(input: &[u8]) -> Result<Vec<(u32, Raw)>, DecodeError> {
    let mut reader = Reader::new(input)?;
    let mut fields = Vec::new();
    while !reader.remaining().is_empty() {
        let tag = reader.tag()?;
        let v = read_value(&mut reader, tag.field_number(), tag.wire_type(), 100)?;
        fields.push((tag.field_number(), v));
    }
    Ok(fields)
}

pub fn encode_raw(fields: &[(u32, Raw)]) -> Vec<u8> {
    let mut out: Vec<u8> = Vec::new();
    for (num, val) in fields {
        encode_one(&mut out, *num, val);
    }
    out
}

fn encode_one(out: &mut Vec<u8>, num: u32, val: &Raw) {
    match val {
        Raw::Varint(v) => {
            Tag::new(num, WireType::Varint).encode(out);
            waproto::protobuf::encoding::put_varint(*v, out);
        }
        Raw::Fixed64(v) => {
            Tag::new(num, WireType::Fixed64).encode(out);
            out.extend_from_slice(&v.to_le_bytes());
        }
        Raw::Len(b) => {
            Tag::new(num, WireType::LengthDelimited).encode(out);
            waproto::protobuf::encoding::put_varint(b.len() as u64, out);
            out.extend_from_slice(b);
        }
        Raw::Fixed32(v) => {
            Tag::new(num, WireType::Fixed32).encode(out);
            out.extend_from_slice(&v.to_le_bytes());
        }
        Raw::Group(children) => {
            Tag::new(num, WireType::StartGroup).encode(out);
            for (n, v) in children {
                encode_one(out, *n, v);
            }
            Tag::new(num, WireType::EndGroup).encode(out);
        }
    }
}

fn raw_json(num: u32, val: &Raw) -> Value {
    match val {
        Raw::Varint(v) => json!({"num": num, "kind": "varint", "value": v.to_string()}),
        Raw::Fixed64(v) => json!({"num": num, "kind": "fixed64", "value": v.to_string()}),
        Raw::Len(b) => json!({"num": num, "kind": "len", "value": bytes_desc(b)}),
        Raw::Fixed32(v) => json!({"num": num, "kind": "fixed32", "value": v}),
        Raw::Group(children) => json!({
            "num": num, "kind": "group",
            "value": children.iter().map(|(n, v)| raw_json(*n, v)).collect::<Vec<_>>()
        }),
    }
}

fn fields_json(fields: &[(u32, Raw)]) -> Value {
    Value::Array(fields.iter().map(|(n, v)| raw_json(*n, v)).collect())
}

pub fn outcome(input: &[u8]) -> Value {
    match walk(input) {
        Ok(fields) => json!({"ok": {"fields": fields_json(&fields)}}),
        Err(e) => json!({"error": err_json_decode(&e)}),
    }
}

fn varint_bytes(mut v: u64) -> Vec<u8> {
    let mut out = Vec::new();
    loop {
        let b = (v & 0x7f) as u8;
        v >>= 7;
        if v == 0 {
            out.push(b);
            break;
        }
        out.push(b | 0x80);
    }
    out
}

fn tag_bytes(num: u32, wire: u8) -> Vec<u8> {
    varint_bytes(((num as u64) << 3) | u64::from(wire))
}

fn field_varint(num: u32, v: u64) -> Vec<u8> {
    let mut b = tag_bytes(num, 0);
    b.extend(varint_bytes(v));
    b
}

fn field_len(num: u32, payload: &[u8]) -> Vec<u8> {
    let mut b = tag_bytes(num, 2);
    b.extend(varint_bytes(payload.len() as u64));
    b.extend_from_slice(payload);
    b
}

fn concat(parts: &[Vec<u8>]) -> Vec<u8> {
    parts.iter().flatten().copied().collect()
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    fn decode_case(cases: &mut Vec<Value>, checks: &mut Checks, id: &str, input: Vec<u8>) {
        let expect = outcome(&input);
        cases.push(json!({
            "id": id, "op": "decode_fields",
            "input": bytes_desc(&input), "expect": expect,
        }));
        checks.reg("wire.decode_fields", "wire.json", Some(id),
            "decode_fields(input) matches expected raw fields or typed error byte-for-byte");
    }
    fn encode_case(cases: &mut Vec<Value>, checks: &mut Checks, id: &str, fields: Vec<(u32, Raw)>) {
        let wire = encode_raw(&fields);
        cases.push(json!({
            "id": id, "op": "encode_fields",
            "fields": fields_json(&fields),
            "expect": {"ok": bytes_desc(&wire)},
        }));
        checks.reg("wire.encode_fields", "wire.json", Some(id),
            "encode_fields(expected fields) matches expected wire bytes");
    }

    decode_case(&mut cases, checks, "wire.empty", vec![]);
    decode_case(&mut cases, checks, "wire.varint.zero", field_varint(1, 0));
    decode_case(&mut cases, checks, "wire.varint.small", concat(&[field_varint(1, 1), field_varint(2, 127)]));
    decode_case(&mut cases, checks, "wire.varint.boundaries", concat(&[
        field_varint(1, 128), field_varint(2, 300), field_varint(3, 16_384),
        field_varint(4, u64::MAX),
    ]));
    decode_case(&mut cases, checks, "wire.varint.noncanonical_value", vec![0x08, 0x80, 0x00]);
    decode_case(&mut cases, checks, "wire.varint.noncanonical_tag", vec![0x88, 0x00, 0x01]);
    decode_case(&mut cases, checks, "wire.varint.ten_bytes", {
        let mut b = tag_bytes(1, 0);
        b.extend([0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x01]);
        b
    });
    decode_case(&mut cases, checks, "wire.varint.ten_bytes_high_bits", {
        let mut b = tag_bytes(1, 0);
        b.extend([0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x7f]);
        b
    });
    decode_case(&mut cases, checks, "wire.varint.too_long", {
        let mut b = tag_bytes(1, 0);
        b.extend([0x80; 10]);
        b.push(0x01);
        b
    });
    decode_case(&mut cases, checks, "wire.varint.truncated", vec![0x08, 0x80]);
    decode_case(&mut cases, checks, "wire.tag.truncated", vec![0x80]);
    decode_case(&mut cases, checks, "wire.tag.field_zero", vec![0x00, 0x01]);
    decode_case(&mut cases, checks, "wire.tag.wire6", vec![0x0e, 0x01]);
    decode_case(&mut cases, checks, "wire.tag.wire7", vec![0x0f, 0x01]);
    decode_case(&mut cases, checks, "wire.tag.wire4_top", vec![0x0c]);
    decode_case(&mut cases, checks, "wire.tag.above_u32", {
        let mut b = varint_bytes(1u64 << 35);
        b.push(0x01);
        b
    });
    decode_case(&mut cases, checks, "wire.tag.max_field", field_varint(536_870_911, 9));
    decode_case(&mut cases, checks, "wire.tag.reserved_fields", concat(&[
        field_varint(19_000, 1), field_varint(19_999, 2),
    ]));
    decode_case(&mut cases, checks, "wire.fixed32", {
        let mut b = tag_bytes(3, 5);
        b.extend(0xDEADBEEFu32.to_le_bytes());
        b
    });
    decode_case(&mut cases, checks, "wire.fixed64", {
        let mut b = tag_bytes(4, 1);
        b.extend(0x0102030405060708u64.to_le_bytes());
        b
    });
    decode_case(&mut cases, checks, "wire.fixed32.truncated", vec![0x1d, 0x01, 0x02]);
    decode_case(&mut cases, checks, "wire.fixed64.truncated", {
        let mut b = tag_bytes(4, 1);
        b.extend([1, 2, 3, 4, 5, 6, 7]);
        b
    });
    decode_case(&mut cases, checks, "wire.len.empty", field_len(2, b""));
    decode_case(&mut cases, checks, "wire.len.payload", field_len(2, b"hello\x00\xff"));
    decode_case(&mut cases, checks, "wire.len.truncated", {
        let mut b = tag_bytes(2, 2);
        b.extend(varint_bytes(5));
        b.extend_from_slice(b"ab");
        b
    });
    decode_case(&mut cases, checks, "wire.len.huge_declared", {
        let mut b = tag_bytes(2, 2);
        b.extend(varint_bytes(u64::MAX));
        b.extend_from_slice(b"ab");
        b
    });
    decode_case(&mut cases, checks, "wire.mixed_order", concat(&[
        field_len(9, b"x"), field_varint(1, 5),
        { let mut b = tag_bytes(7, 5); b.extend(42u32.to_le_bytes()); b },
        field_varint(1, 6),
    ]));
    decode_case(&mut cases, checks, "wire.group.basic", concat(&[
        tag_bytes(2, 3), field_varint(1, 7), tag_bytes(2, 4),
    ]));
    decode_case(&mut cases, checks, "wire.group.nested", concat(&[
        tag_bytes(2, 3), tag_bytes(5, 3), field_varint(1, 7),
        tag_bytes(5, 4), tag_bytes(2, 4),
    ]));
    decode_case(&mut cases, checks, "wire.group.mismatched_end", concat(&[
        tag_bytes(2, 3), field_varint(1, 7), tag_bytes(3, 4),
    ]));
    decode_case(&mut cases, checks, "wire.group.unterminated", concat(&[tag_bytes(2, 3), field_varint(1, 7)]));
    for (label, depth) in [("wire.group.depth_100", 100usize), ("wire.group.depth_101", 101usize)] {
        let mut b = Vec::new();
        for _ in 0..depth {
            b.extend(tag_bytes(2, 3));
        }
        b.extend(field_varint(1, 7));
        for _ in 0..depth {
            b.extend(tag_bytes(2, 4));
        }
        decode_case(&mut cases, checks, label, b);
    }

    encode_case(&mut cases, checks, "wire.enc.varint", vec![(1, Raw::Varint(0)), (2, Raw::Varint(u64::MAX))]);
    encode_case(&mut cases, checks, "wire.enc.mixed", vec![
        (9, Raw::Len(b"x".to_vec())),
        (1, Raw::Varint(5)),
        (7, Raw::Fixed32(42)),
        (4, Raw::Fixed64(0x0102030405060708)),
        (3, Raw::Len(vec![])),
    ]);
    encode_case(&mut cases, checks, "wire.enc.group", vec![
        (2, Raw::Group(vec![(1, Raw::Varint(7)), (5, Raw::Len(b"in".to_vec()))])),
    ]);
    encode_case(&mut cases, checks, "wire.enc.max_field", vec![(536_870_911, Raw::Varint(9))]);

    // sint32 decode pinned through Reader::sint32.
    let sint_cases: [(&str, u64); 7] = [
        ("wire.sint32.zero", 0),
        ("wire.sint32.neg1", 1),
        ("wire.sint32.pos1", 2),
        ("wire.sint32.neg2", 3),
        ("wire.sint32.max", 4_294_967_294),
        ("wire.sint32.min", 4_294_967_295),
        ("wire.sint32.truncated_u32", u64::MAX),
    ];
    for (id, raw) in sint_cases {
        let mut input = Vec::new();
        waproto::protobuf::encoding::put_varint(raw, &mut input);
        let mut reader = Reader::new(&input).unwrap();
        let expect = json!({"ok": reader.sint32().unwrap()});
        cases.push(json!({
            "id": id, "op": "sint32_decode",
            "input": bytes_desc(&input), "expect": expect,
        }));
        checks.reg("wire.sint32_decode", "wire.json", Some(id),
            "sint32 zigzag decode of the varint matches Reader::sint32");
    }

    // Cross-check: the generic walker agrees with generated decode on group framing.
    {
        use waproto::protobuf::Message as _;
        let mismatched = concat(&[tag_bytes(2, 3), field_varint(1, 7), tag_bytes(3, 4)]);
        let gen_err = waproto::whatsapp::SyncdValue::decode_from_slice(&mismatched).unwrap_err();
        assert_eq!(walk(&mismatched).unwrap_err(), gen_err);
        let top_end = vec![0x4c];
        let gen_err = waproto::whatsapp::SyncdValue::decode_from_slice(&top_end).unwrap_err();
        assert_eq!(walk(&top_end).unwrap_err(), gen_err);
        for depth in [100usize, 101] {
            let mut b = Vec::new();
            for _ in 0..depth {
                b.extend(tag_bytes(2, 3));
            }
            b.extend(field_varint(1, 7));
            for _ in 0..depth {
                b.extend(tag_bytes(2, 4));
            }
            let ours = walk(&b).map(|_| ()).map_err(|e| format!("{e:?}"));
            let theirs = waproto::whatsapp::SyncdValue::decode_from_slice(&b)
                .map(|_| ())
                .map_err(|e| format!("{e:?}"));
            assert_eq!(ours, theirs, "group depth {depth}");
        }
    }

    let doc = json!({"oracle": oracle_info(), "cases": cases});
    std::fs::write(
        dir.join("wire.json"),
        serde_json::to_string_pretty(&doc).unwrap() + "\n",
    )
    .unwrap();
}
