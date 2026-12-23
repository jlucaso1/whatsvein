use serde_json::{json, Value};
use sha2::{Digest, Sha256};

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn bytes_json(bytes: &[u8]) -> Value {
    let mut h = Sha256::new();
    h.update(bytes);
    json!({"hex": hex(bytes), "len": bytes.len(), "sha256": hex(&h.finalize())})
}

pub fn opt_bytes_json(v: &Option<Vec<u8>>) -> Value {
    match v {
        Some(b) => bytes_json(b),
        None => Value::Null,
    }
}

pub fn fill<const N: usize>(byte: u8) -> [u8; N] {
    [byte; N]
}

pub fn seq32(start: u8) -> [u8; 32] {
    let mut out = [0u8; 32];
    for (i, b) in out.iter_mut().enumerate() {
        *b = start.wrapping_add(i as u8);
    }
    out
}

pub fn fill32(byte: u8) -> [u8; 32] {
    [byte; 32]
}

pub fn tagged(public: &[u8; 32]) -> Vec<u8> {
    let mut out = vec![5u8];
    out.extend_from_slice(public);
    out
}

pub fn varint(out: &mut Vec<u8>, mut value: u64) {
    while value >= 128 {
        out.push(((value as u8) & 127) | 128);
        value >>= 7;
    }
    out.push(value as u8);
}

pub fn uint(out: &mut Vec<u8>, field: u32, value: u64) {
    varint(out, (field as u64) << 3);
    varint(out, value);
}

pub fn bytes_field(out: &mut Vec<u8>, field: u32, value: &[u8]) {
    varint(out, ((field as u64) << 3) | 2);
    varint(out, value.len() as u64);
    out.extend_from_slice(value);
}

pub fn fixed64_field(out: &mut Vec<u8>, field: u32, value: u64) {
    varint(out, ((field as u64) << 3) | 1);
    out.extend_from_slice(&value.to_le_bytes());
}

pub fn fixed32_field(out: &mut Vec<u8>, field: u32, value: u32) {
    varint(out, ((field as u64) << 3) | 5);
    out.extend_from_slice(&value.to_le_bytes());
}

#[derive(Clone, Debug, PartialEq)]
pub enum Val {
    Varint(u64),
    Bytes(Vec<u8>),
    Fixed64(u64),
    Fixed32,
}

pub fn parse_fields(input: &[u8]) -> Result<Vec<(u32, Val)>, String> {
    let mut pos = 0usize;
    let mut out = Vec::new();
    while pos < input.len() {
        let (tag, n) = read_varint(input, &mut pos)?;
        let number = tag >> 3;
        let value = match tag & 7 {
            0 => Val::Varint(read_varint(input, &mut pos)?.0),
            1 => {
                let end = pos + 8;
                if end > input.len() {
                    return Err("truncated".into());
                }
                let mut b = [0u8; 8];
                b.copy_from_slice(&input[pos..end]);
                pos = end;
                Val::Fixed64(u64::from_le_bytes(b))
            }
            2 => {
                let (size, n) = read_varint(input, &mut pos)?;
                let _ = n;
                let end = pos + size as usize;
                if end > input.len() || size > usize::MAX as u64 {
                    return Err("truncated".into());
                }
                let v = input[pos..end].to_vec();
                pos = end;
                Val::Bytes(v)
            }
            5 => {
                let end = pos + 4;
                if end > input.len() {
                    return Err("truncated".into());
                }
                pos = end;
                Val::Fixed32
            }
            w => return Err(format!("wire {w}")),
        };
        out.push((number as u32, value));
    }
    Ok(out)
}

fn read_varint(input: &[u8], pos: &mut usize) -> Result<(u64, usize), String> {
    let mut value: u64 = 0;
    let mut shift = 0u32;
    loop {
        if *pos >= input.len() {
            return Err("truncated varint".into());
        }
        let byte = input[*pos];
        *pos += 1;
        value |= ((byte & 127) as u64) << shift;
        if byte & 128 == 0 {
            return Ok((value, shift as usize));
        }
        shift += 7;
        if shift >= 70 {
            return Err("overflow".into());
        }
    }
}

pub fn last_bytes<'a>(fields: &'a [(u32, Val)], number: u32) -> Option<&'a [u8]> {
    fields.iter().rev().find_map(|(n, v)| {
        if *n == number {
            if let Val::Bytes(b) = v {
                Some(b.as_slice())
            } else {
                None
            }
        } else {
            None
        }
    })
}

pub fn submessage<'a>(encoded: &'a [u8], number: u32) -> Vec<u8> {
    let fields = parse_fields(encoded).expect("oracle output parses");
    last_bytes(&fields, number)
        .expect("oracle output has field")
        .to_vec()
}

pub fn canonical_message_key(index: u32, cipher: &[u8], mac: &[u8], iv: &[u8], seed: Option<&[u8]>) -> Vec<u8> {
    let mut out = Vec::new();
    uint(&mut out, 1, index as u64);
    bytes_field(&mut out, 2, cipher);
    bytes_field(&mut out, 3, mac);
    bytes_field(&mut out, 4, iv);
    if let Some(seed) = seed {
        bytes_field(&mut out, 100, seed);
    }
    out
}

pub fn canonical_seed_key(index: u32, seed: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    uint(&mut out, 1, index as u64);
    bytes_field(&mut out, 100, seed);
    out
}
