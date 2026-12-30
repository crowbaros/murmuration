use super::*;

mod capture;
mod studio;
mod visit;
mod world;

#[test]
fn invalid_requests_do_not_reach_the_driver() {
    for arg in [
        ["--at", "NaN"],
        ["--size", "0x600"],
        ["--panel-size", "0x600"],
        ["--panel-size", "8192x8192"],
        ["--size", "32768x32768"],
        ["--fps", "0"],
        ["--panels", "100x100+1"],
        ["--feedback", "feedback.csv"],
    ] {
        assert!(Options::try_parse_from(["fjord", arg[0], arg[1]]).is_err());
    }
    let diagnostics =
        Options::try_parse_from(["fjord", "bench", "--diagnostics", "trace.csv"]).unwrap();
    assert!(diagnostics.check().is_err());
    let diagnostics =
        Options::try_parse_from(["fjord", "watch", "--diagnostics", "trace.csv"]).unwrap();
    assert!(diagnostics.check().is_ok());
    let args = Options::try_parse_from([
        "fjord",
        "still",
        "--size",
        "7680x2160",
        "--panels",
        "3840x2160+0+0,3840x2160+3840+0",
    ])
    .unwrap();
    assert_eq!(args.layout().unwrap().panels.len(), 2);
}
