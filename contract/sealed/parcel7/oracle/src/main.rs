mod common;
mod enc;
mod errors;
mod info;
mod jids;
mod padding;
mod phash;
mod retry_keys;
mod status;

use common::Checks;

fn main() {
    let out = std::env::args()
        .nth(1)
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| std::path::PathBuf::from("../fixtures"));
    std::fs::create_dir_all(&out).unwrap();
    let mut checks = Checks::new();
    jids::gen(&out, &mut checks);
    info::gen(&out, &mut checks);
    enc::gen(&out, &mut checks);
    padding::gen(&out, &mut checks);
    phash::gen(&out, &mut checks);
    status::gen(&out, &mut checks);
    retry_keys::gen(&out, &mut checks);
    errors::gen(&out, &mut checks);
    checks.reg(
        "invariant.phash_order_independent",
        "phash.json",
        None,
        "reversing the participant list does not change the hash",
    );
    checks.reg(
        "invariant.unpad_never_traps",
        "padding.json",
        None,
        "seeded random inputs: unpad result is in range, version 3 keeps length",
    );
    checks.reg(
        "invariant.jid_render_reparses",
        "jids.json",
        None,
        "rendered form of every valid fixture jid reparses to the same render",
    );
    let contract = out.parent().unwrap();
    checks.finish(contract);
    println!("wrote fixtures + checks ({} checks)", checks.list.len());
}
