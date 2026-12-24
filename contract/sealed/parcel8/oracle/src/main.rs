#![recursion_limit = "256"]

mod bizprofile;
mod blocklist;
mod botlist;
mod businessnotif;
mod callbuild;
mod callparse;
mod callproj;
mod groupbuild;
mod groupparse;
mod chatstate;
mod contacts;
mod common;
mod contextual;
mod devicenotif;
mod errors;
mod groupnotif;
mod groups;
mod infoquery;
mod jids;
mod mediaconn;
mod message_stanza;
mod mex;
mod newsletter;
mod prekeys;
mod props;
mod privacysettings;
mod receipt;
mod specs;
mod stanza_helpers;
mod tctoken;
mod usync;
mod wire_tags;

use common::Checks;

// Shims for the verbatim oracle contextual module loaded by
// contextual.rs. Its crate:: paths resolve to the oracle crate.
mod iq {
    pub mod spec {
        pub use wacore::iq::spec::*;
    }
}
mod request {
    pub use wacore::request::*;
}
use serde_json::json;

fn main() {
    let out = std::env::args()
        .nth(1)
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| std::path::PathBuf::from("../fixtures"));
    std::fs::create_dir_all(&out).unwrap();
    let mut checks = Checks::new();

    // constants fixture
    common::write_fixture(&out, "constants.json", &json!({
        "dirty_namespace": wacore::iq::dirty::DIRTY_NAMESPACE,
        "passive_namespace": wacore::iq::passive::PASSIVE_NAMESPACE,
        "newsletter_xmlns": wacore::iq::newsletter::NEWSLETTER_XMLNS,
        "max_relay_latency_entries": wacore::stanza::relay_latency::MAX_RELAY_LATENCY_ENTRIES,
    }));
    checks.reg("constants.table", "constants.json", None, "candidate constants equal the sealed table");

    jids::gen(&out, &mut checks);
    infoquery::gen(&out, &mut checks);
    specs::gen(&out, &mut checks);
    mediaconn::gen(&out, &mut checks);
    newsletter::gen(&out, &mut checks);
    chatstate::gen(&out, &mut checks);
    stanza_helpers::gen(&out, &mut checks);
    wire_tags::gen(&out, &mut checks);
    message_stanza::gen(&out, &mut checks);
    errors::gen(&out, &mut checks);
    tctoken::gen(&out, &mut checks);
    receipt::gen(&out, &mut checks);
    groups::gen(&out, &mut checks);

    checks.reg("invariant.parse_never_traps", "chatstate.json", None, "seeded random nodes fed to chatstate, message stanza and connect failure parses produce a value or a typed error, never a trap");
    checks.reg("invariant.mediaconn_sort_stable", "mediaconn.json", None, "primary hosts keep wire order and sort before fallback and other hosts");
    checks.reg("invariant.envelope_get_unexpected", "infoquery.json", None, "an iq node built for a get query reads as UnexpectedResponseType with got get through the envelope check");
    checks.reg("invariant.message_stanza_roundtrip", "message_stanza.json", None, "message stanza build then parse keeps every field");
    groupnotif::gen(&out, &mut checks);
    devicenotif::gen(&out, &mut checks);
    businessnotif::gen(&out, &mut checks);
    privacysettings::gen(&out, &mut checks);
    blocklist::gen(&out, &mut checks);
    contacts::gen(&out, &mut checks);
    prekeys::gen(&out, &mut checks);
    usync::gen(&out, &mut checks);
    props::gen(&out, &mut checks);
    mex::gen(&out, &mut checks);
    botlist::gen(&out, &mut checks);
    bizprofile::gen(&out, &mut checks);
    contextual::gen(&out, &mut checks);
    callbuild::gen(&out, &mut checks);
    callparse::gen(&out, &mut checks);
    groupbuild::gen(&out, &mut checks);
    groupparse::gen(&out, &mut checks);

    let contract = out.parent().unwrap();
    checks.finish(contract);
    println!("wrote fixtures + checks ({} checks)", checks.list.len());
}
