use std::process::Command;

fn main() {
    for input in [
        "../worlds/fjord/source/river",
        "compile.py",
        "script/frame.js",
        "survey.glsl",
    ] {
        println!("cargo:rerun-if-changed={input}");
    }
    let result = Command::new("python3")
        .args(["compile.py", &std::env::var("OUT_DIR").unwrap()])
        .status()
        .expect("Python 3 is required to prepare the scene");
    assert!(result.success(), "Fjord shader compilation failed");
}
