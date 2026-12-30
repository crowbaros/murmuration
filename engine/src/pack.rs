use anyhow::{Context, Result, ensure};
use flate2::read::ZlibDecoder;
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{
    cmp::Reverse,
    collections::{HashMap, HashSet},
    fs::File,
    io::Read,
    path::Path,
    thread,
};

/// A stop request can interrupt preparation before the first view exists.
pub type LoadCheck<'a> = dyn Fn() -> Result<()> + Sync + 'a;

fn read_in_chunks(mut source: impl Read, limit: usize, check: &LoadCheck<'_>) -> Result<Vec<u8>> {
    let mut bytes = Vec::with_capacity(limit);
    while bytes.len() < limit {
        check()?;
        let count = (limit - bytes.len()).min(1024 * 1024);
        if source.by_ref().take(count as u64).read_to_end(&mut bytes)? < count {
            break;
        }
    }
    Ok(bytes)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Entry {
    name: String,
    size: usize,
    packed: usize,
    sha256: String,
}

impl Entry {
    fn unpack(&self, bytes: &[u8], check: &LoadCheck<'_>) -> Result<(String, Vec<u8>)> {
        let mut decoder = ZlibDecoder::new(bytes);
        let data = read_in_chunks(&mut decoder, self.size + 1, check)?;
        ensure!(
            data.len() == self.size && decoder.total_in() as usize == self.packed,
            "invalid length for {}",
            self.name
        );
        ensure!(
            self.sha256 == format!("{:x}", Sha256::digest(&data)),
            "bad digest for {}",
            self.name
        );
        Ok((self.name.clone(), data))
    }
}

#[derive(Deserialize)]
struct Header {
    version: u32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Study {
    #[serde(rename = "version")]
    _version: u32,
    #[serde(rename = "title")]
    _title: Option<String>,
    #[serde(rename = "treatment")]
    _treatment: Option<String>,
    #[serde(rename = "credits")]
    _credits: Option<String>,
    #[serde(rename = "landscape")]
    _landscape: Option<serde::de::IgnoredAny>,
    #[serde(rename = "moon")]
    _moon: Option<serde::de::IgnoredAny>,
    files: Vec<Entry>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: u32,
    id: String,
    pack_version: u32,
    required_capabilities: Vec<String>,
    dependencies: Vec<String>,
    title: String,
    licence: String,
    attribution: String,
    credits: String,
    treatment: String,
    landscape: serde_json::Value,
    moon: serde_json::Value,
    files: Vec<Entry>,
}

fn entries(text: &str) -> Result<Vec<Entry>> {
    let header: Header = serde_json::from_str(text)?;
    if header.version == 1 {
        let study: Study = serde_json::from_str(text)?;
        ensure!(study.files.len() == 32, "incompatible study");
        return Ok(study.files);
    }
    ensure!(header.version == 2, "unsupported manifest version");
    let scene: Manifest = serde_json::from_str(text)?;
    ensure!(
        scene.version == 2 && scene.id == "murmuration.fjord" && scene.pack_version == 1,
        "unsupported world or pack version"
    );
    ensure!(
        scene.required_capabilities == ["fjord.v1"] && scene.dependencies.is_empty(),
        "this player requires a self-contained Fjord pack"
    );
    ensure!(
        scene.licence == "CC-BY-4.0"
            && [
                &scene.title,
                &scene.attribution,
                &scene.credits,
                &scene.treatment
            ]
            .iter()
            .all(|s| !s.trim().is_empty()),
        "missing or incompatible art credits"
    );
    let sources = |json| serde_json::from_str::<serde_json::Value>(json);
    ensure!(
        scene.landscape == sources(include_str!("../../worlds/fjord/inputs/files.json"))?
            && scene.moon == sources(include_str!("../../worlds/fjord/inputs/lunar.json"))?,
        "unexpected source records for this edition"
    );
    let mut required: HashSet<_> = include_str!("../../worlds/fjord/fjord.assets")
        .lines()
        .collect();
    for file in &scene.files {
        ensure!(
            required.remove(file.name.as_str()),
            "unexpected or duplicate asset"
        );
    }
    ensure!(required.is_empty(), "incomplete Fjord pack");
    Ok(scene.files)
}

pub struct Pack {
    pub hash: String,
    pub manifest: String,
    items: HashMap<String, Vec<u8>>,
}

impl Pack {
    pub fn open(path: &Path) -> Result<Self> {
        Self::open_cancellable(path, &|| Ok(()))
    }

    pub fn open_cancellable(path: &Path, check: &LoadCheck<'_>) -> Result<Self> {
        ensure!(
            std::fs::metadata(path)
                .context("locating Fjord pack")?
                .is_file(),
            "expected a regular scene pack"
        );
        let file = File::open(path).context("opening Fjord pack")?;
        ensure!(file.metadata()?.is_file(), "expected a regular scene pack");
        let bytes = read_in_chunks(file, 96 * 1024 * 1024 + 1, check)?;
        ensure!(bytes.len() <= 96 * 1024 * 1024, "pack exceeds 96 MiB");
        Self::decode_cancellable(&bytes, check)
    }

    #[cfg(test)]
    fn decode(bytes: &[u8]) -> Result<Self> {
        Self::decode_cancellable(bytes, &|| Ok(()))
    }

    fn decode_cancellable(bytes: &[u8], check: &LoadCheck<'_>) -> Result<Self> {
        check()?;
        let mut rest = bytes.strip_prefix(b"FJORD01\n").context("unknown pack")?;
        let mut header = [0; 4];
        rest.read_exact(&mut header)?;
        let length = u32::from_le_bytes(header) as usize;
        ensure!(
            length <= 65536 && length <= rest.len(),
            "invalid manifest size"
        );
        let manifest = String::from_utf8(rest[..length].to_vec())?;
        let files = entries(&manifest)?;
        rest = &rest[length..];
        let mut budget = 160 * 1024 * 1024usize;
        let mut names = HashSet::new();
        let mut entries = Vec::with_capacity(files.len());
        for entry in &files {
            let name = &entry.name;
            ensure!(
                name.split_once('.')
                    .is_some_and(|(stem, ext)| !stem.is_empty()
                        && stem.bytes().all(|b| b.is_ascii_lowercase())
                        && matches!(ext, "webp" | "bin" | "ao"))
                    && names.insert(name),
                "invalid asset name"
            );
            ensure!(
                (1..=32 * 1024 * 1024).contains(&entry.size)
                    && entry.size <= budget
                    && entry.packed > 0,
                "invalid asset size"
            );
            ensure!(
                entry.sha256.len() == 64
                    && entry
                        .sha256
                        .bytes()
                        .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)),
                "malformed digest for {name}"
            );
            budget -= entry.size;
            let source = rest
                .split_off(..entry.packed)
                .with_context(|| format!("incomplete asset {name}"))?;
            entries.push((entry, source));
        }
        ensure!(rest.is_empty(), "trailing data");
        entries.sort_by_key(|(entry, _)| Reverse(entry.size));
        let workers = thread::available_parallelism().map_or(1, |n| n.get().min(4));
        let (hash, items) = thread::scope(|scope| -> Result<_> {
            let mut jobs = Vec::with_capacity(workers);
            for i in 0..workers {
                let batch = entries.iter().skip(i).step_by(workers);
                jobs.push(scope.spawn(move || {
                    batch
                        .map(|(entry, source)| entry.unpack(source, check))
                        .collect::<Result<Vec<_>>>()
                }));
            }
            let hash = format!("{:x}", Sha256::digest(bytes));
            let mut items = HashMap::with_capacity(entries.len());
            for job in jobs {
                items.extend(job.join().unwrap()?);
            }
            Ok((hash, items))
        })?;
        Ok(Self {
            hash,
            manifest,
            items,
        })
    }

    pub fn get(&self, name: &str) -> Result<&[u8]> {
        self.items
            .get(name)
            .map(Vec::as_slice)
            .with_context(|| format!("missing {name}"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cancellation_stops_a_large_read_before_it_consumes_the_whole_asset() {
        use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
        let limit = 3 * 1024 * 1024;
        let source = vec![1; limit + 1];
        let mut reader = std::io::Cursor::new(&source);
        let polls = AtomicUsize::new(0);
        let interrupted = read_in_chunks(&mut reader, limit, &|| {
            ensure!(polls.fetch_add(1, Relaxed) == 0, "withdrawn");
            Ok(())
        });
        assert_eq!(interrupted.unwrap_err().to_string(), "withdrawn");
        assert!((1..limit as u64).contains(&reader.position()));
        let all = read_in_chunks(source.as_slice(), limit, &|| Ok(())).unwrap();
        assert_eq!(all, &source[..limit]);
    }

    #[test]
    fn truncated_and_impossible_headers_fail_before_decoding() {
        for invalid in [
            b"".as_slice(),
            b"FJORD02\n",
            b"FJORD01\n\x01",
            b"FJORD01\n\xff\xff\xff\xff",
            b"FJORD01\n\x02\0\0\0{}",
        ] {
            assert!(Pack::decode(invalid).is_err());
        }
    }

    fn fixture(name: &str, digest: &str, cut: bool) -> Vec<u8> {
        use flate2::{Compression, write::ZlibEncoder};
        use std::io::Write;
        let mut deflate = ZlibEncoder::new(Vec::new(), Compression::fast());
        deflate.write_all(b"bird").unwrap();
        let mut data = deflate.finish().unwrap();
        if cut {
            data.pop();
        }
        let files = (0..32)
            .map(|i| {
                let file = if i == 0 {
                    name.to_string()
                } else {
                    format!(
                        "{}{}.bin",
                        char::from(b'a' + i / 26),
                        char::from(b'a' + i % 26)
                    )
                };
                serde_json::json!({"name":file,"packed":data.len(),"size":4,"sha256":digest})
            })
            .collect::<Vec<_>>();
        let meta = serde_json::json!({"version":1,"files":files}).to_string();
        let mut bytes = b"FJORD01\n".to_vec();
        bytes.extend((meta.len() as u32).to_le_bytes());
        bytes.extend(meta.as_bytes());
        bytes.extend(data.repeat(32));
        bytes
    }

    #[test]
    fn whole_pack_and_asset_integrity() {
        let hash = format!("{:x}", Sha256::digest(b"bird"));
        let valid = fixture("bird.bin", &hash, false);
        assert_eq!(
            Pack::decode(&valid).unwrap().get("bird.bin").unwrap(),
            b"bird"
        );
        for name in ["../bird.bin", "ab.bin", "bird.js", "/bird.bin"] {
            assert!(Pack::decode(&fixture(name, &hash, false)).is_err());
        }
        for invalid in ["wrong".into(), hash.to_uppercase(), "x".repeat(64)] {
            let error = Pack::decode(&fixture("bird.bin", &invalid, false))
                .err()
                .unwrap();
            assert_eq!(error.to_string(), "malformed digest for bird.bin");
        }
        assert!(Pack::decode(&valid[..valid.len() - 1]).is_err());
        let mut extended = valid;
        extended.push(0);
        assert!(Pack::decode(&extended).is_err());
        assert!(Pack::decode(&fixture("bird.bin", &hash, true)).is_err());
    }

    #[test]
    fn every_entry_is_checked_even_at_the_end_of_the_pack() {
        let digest = format!("{:x}", Sha256::digest(b"bird"));
        let mut bytes = fixture("bird.bin", &digest, false);
        let pack = Pack::decode(&bytes).unwrap();
        assert_eq!(pack.items.len(), 32);
        assert_eq!(pack.hash, format!("{:x}", Sha256::digest(&bytes)));
        assert_eq!(pack.get("bf.bin").unwrap(), b"bird");
        let last = bytes
            .windows(digest.len())
            .rposition(|s| s == digest.as_bytes())
            .unwrap();
        bytes[last] = if bytes[last] == b'0' { b'1' } else { b'0' };
        let error = Pack::decode(&bytes).err().unwrap();
        assert_eq!(error.to_string(), "bad digest for bf.bin");
    }

    #[test]
    fn non_regular_sources_are_rejected_before_reading() {
        assert!(Pack::open(Path::new(".")).is_err());
        assert!(Pack::open(Path::new("/dev/null")).is_err());
        let fifo = std::env::temp_dir().join(format!("fjord-pack-{}.fifo", std::process::id()));
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&fifo)
                .status()
                .unwrap()
                .success()
        );
        let path = fifo.clone();
        let (tx, rx) = std::sync::mpsc::channel();
        thread::spawn(move || {
            let _ = tx.send(Pack::open(&path).is_err());
        });
        let rejected = rx.recv_timeout(std::time::Duration::from_secs(2));
        std::fs::remove_file(fifo).unwrap();
        assert_eq!(rejected, Ok(true));
    }

    fn fixture_from_writer(legacy: bool) -> Vec<u8> {
        let script = r#"
import contextlib, io, sys, tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[2])
import assets

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    for name in assets.ASSETS:
        (root / name).write_bytes(name.encode())
    with contextlib.redirect_stdout(io.StringIO()):
        assets.build(root, root / "Fjord.pack", legacy=sys.argv[1] == "true")
    sys.stdout.buffer.write((root / "Fjord.pack").read_bytes())
"#;
        let result = std::process::Command::new("python3")
            .args([
                "-I",
                "-B",
                "-c",
                script,
                &legacy.to_string(),
                env!("CARGO_MANIFEST_DIR"),
            ])
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        result.stdout
    }

    fn edited(bytes: &[u8], edit: impl FnOnce(&mut serde_json::Value)) -> Vec<u8> {
        let end = 12 + u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize;
        let mut manifest = serde_json::from_slice(&bytes[12..end]).unwrap();
        edit(&mut manifest);
        let json = serde_json::to_vec(&manifest).unwrap();
        let mut result = bytes[..8].to_vec();
        result.extend((json.len() as u32).to_le_bytes());
        result.extend(json);
        result.extend(&bytes[end..]);
        result
    }

    #[test]
    fn offline_packer_and_reader_agree_on_the_world_and_credits() {
        let bytes = fixture_from_writer(false);
        assert_eq!(bytes, fixture_from_writer(false));
        let legacy = Pack::decode(&fixture_from_writer(true)).unwrap();
        let previous: serde_json::Value = serde_json::from_str(&legacy.manifest).unwrap();
        assert_eq!(previous["version"], 1);
        let pack = Pack::decode(&bytes).unwrap();
        assert_eq!(pack.hash, format!("{:x}", Sha256::digest(&bytes)));
        assert_eq!(pack.items, legacy.items);
        assert_eq!(pack.get("tracks.bin").unwrap(), b"tracks.bin");
        assert_eq!(pack.get("ledge.ao").unwrap(), b"ledge.ao");
        let info: serde_json::Value = serde_json::from_str(&pack.manifest).unwrap();
        assert_eq!(info["version"], 2);
        assert_eq!(info["id"], "murmuration.fjord");
        assert!(info["credits"].as_str().unwrap().contains("Poly Haven"));
        assert_eq!(info["moon"]["title"], "CGI Moon Kit");
    }

    #[test]
    fn incompatible_packs_fail_before_activation() {
        use serde_json::json;
        let bytes = fixture_from_writer(false);
        assert!(Pack::decode(&edited(&bytes, |_| {})).is_ok());
        for (field, value) in [
            ("version", json!(1)),
            ("version", json!(3)),
            ("id", json!("other.world")),
            ("pack_version", json!(0)),
            ("required_capabilities", json!(["fjord.v1", "executable"])),
            ("required_capabilities", json!([])),
            ("dependencies", json!(["remote"])),
            ("attribution", json!(" ")),
            ("licence", json!("")),
            ("credits", json!("")),
            ("moon", json!({})),
            ("landscape", json!(null)),
            ("code", json!("start.js")),
        ] {
            let edited = edited(&bytes, |doc| doc[field] = value);
            assert!(Pack::decode(&edited).is_err(), "accepted {field}");
        }
        for name in [
            "../stone.webp",
            "/stone.webp",
            "stone.sh.bin",
            "file:stone.webp",
            "other.webp",
            "wind.webp",
        ] {
            let edited = edited(&bytes, |doc| doc["files"][0]["name"] = json!(name));
            assert_eq!(
                Pack::decode(&edited).err().unwrap().to_string(),
                "unexpected or duplicate asset",
                "{name}"
            );
        }
        for (field, value) in [
            ("size", json!(0)),
            ("size", json!(33 * 1024 * 1024)),
            ("packed", json!(0)),
            ("packed", json!(u64::MAX)),
            ("sha256", json!("0".repeat(64))),
            ("url", json!("https://example.org")),
        ] {
            let edited = edited(&bytes, |doc| doc["files"][0][field] = value);
            assert!(Pack::decode(&edited).is_err(), "accepted {field}");
        }
    }
}
