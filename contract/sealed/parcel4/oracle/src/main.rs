mod appstate;
mod common;
mod messages;
mod wire;

use common::Checks;

fn main() {
    let out = std::env::args()
        .nth(1)
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| std::path::PathBuf::from("../fixtures"));
    std::fs::create_dir_all(&out).unwrap();
    let mut checks = Checks::new();
    wire::gen(&out, &mut checks);
    messages::gen(&out, &mut checks);
    appstate::gen(&out, &mut checks);
    checks.finish(&out.parent().unwrap());
    println!("wrote fixtures + checks ({} checks)", checks.list.len());
}
