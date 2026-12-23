use libcrux_ml_kem::mlkem1024::{MlKem1024Ciphertext, MlKem1024PrivateKey, MlKem1024PublicKey};
use ml_kem::ml_kem_1024::{DecapsulationKey, EncapsulationKey};
use ml_kem::KeyExport;

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn seed_for(case: u64) -> [u8; 64] {
    let mut s = [0u8; 64];
    for (i, x) in s.iter_mut().enumerate() {
        *x = ((i as u64).wrapping_mul(53).wrapping_add(case.wrapping_mul(7) + 11)) as u8;
    }
    s
}

fn nist_seed() -> [u8; 64] {
    let h = "7c8871d318c2c067887104c7e51c86d10f91ce1ebbfdc1c05584468e878d1114ef0634e59c78932b723a17fd4053a08b61ceaa9abef3b2b16e0d4babee33a2a0";
    let mut out = [0u8; 64];
    for i in 0..64 {
        out[i] = u8::from_str_radix(&h[2 * i..2 * i + 2], 16).expect("hex");
    }
    out
}

fn main() {
    let cases: [(u64, [u8; 64]); 4] = [
        (0, nist_seed()),
        (1, seed_for(1)),
        (2, seed_for(2)),
        (3, seed_for(3)),
    ];
    let mut keygen = Vec::new();
    let mut encaps = Vec::new();
    let mut tamper = Vec::new();
    for &(case, seed) in cases.iter() {
        let (privk, pubk) = libcrux_ml_kem::mlkem1024::generate_key_pair(seed).into_parts();
        let ek = pubk.as_slice().to_vec();
        let dk = DecapsulationKey::from_seed(seed.into());
        let ek2 = dk.encapsulation_key().to_bytes();
        assert_eq!(ek.as_slice(), &ek2[..]);
        keygen.push(format!(
            "{{\"case\":{},\"seed\":\"{}\",\"ek\":\"{}\"}}",
            case,
            hex(&seed),
            hex(&ek)
        ));
        let ek_arr: [u8; 1568] = ek.as_slice().try_into().expect("ek len");
        let pubkey = MlKem1024PublicKey::from(&ek_arr);
        assert!(libcrux_ml_kem::mlkem1024::validate_public_key(&pubkey));
        let m: [u8; 32] = core::array::from_fn(|i| (i as u8).wrapping_add((case as u8).wrapping_mul(31)));
        let (ct, ss) = libcrux_ml_kem::mlkem1024::encapsulate(&pubkey, m);
        let ctb = ct.as_slice().to_vec();
        let ekk = EncapsulationKey::new((&ek_arr).into()).expect("valid ek");
        let (ct2, ss2) = ekk.encapsulate_deterministic((&m).into());
        assert_eq!(ctb.as_slice(), ct2.to_vec().as_slice());
        assert_eq!(ss.as_slice(), ss2.to_vec().as_slice());
        let ss_dec = decaps(&privk, &ctb);
        assert_eq!(ss_dec.as_slice(), ss.as_slice());
        encaps.push(format!(
            "{{\"case\":{},\"ek\":\"{}\",\"m\":\"{}\",\"ct\":\"{}\",\"ss\":\"{}\"}}",
            case,
            hex(&ek),
            hex(&m),
            hex(&ctb),
            hex(ss.as_slice())
        ));
        let mut tampered = ctb.clone();
        tampered[100 + (case as usize) * 137] ^= 1;
        let ss_rej = decaps(&privk, &tampered);
        assert_ne!(ss_rej.as_slice(), ss.as_slice());
        tamper.push(format!(
            "{{\"case\":{},\"seed\":\"{}\",\"ct\":\"{}\",\"ss\":\"{}\"}}",
            case,
            hex(&seed),
            hex(&tampered),
            hex(ss_rej.as_slice())
        ));
    }
    println!(
        "{{\"keygen\":[{}],\"encaps\":[{}],\"decaps_tamper\":[{}]}}",
        keygen.join(","),
        encaps.join(","),
        tamper.join(",")
    );
}

fn decaps(privk: &MlKem1024PrivateKey, ct: &[u8]) -> [u8; 32] {
    let ct_arr: [u8; 1568] = ct.try_into().expect("ct len");
    let shared = libcrux_ml_kem::mlkem1024::decapsulate(
        privk,
        &MlKem1024Ciphertext::from(&ct_arr),
    );
    let mut out = [0u8; 32];
    out.copy_from_slice(shared.as_slice());
    out
}
