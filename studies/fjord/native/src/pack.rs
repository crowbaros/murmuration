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

#[derive(Deserialize)]
struct Entry {
    name: String,
    size: usize,
    packed: usize,
    sha256: String,
}

impl Entry {
    fn unpack(&self, bytes: &[u8]) -> Result<(String, Vec<u8>)> {
        let mut decoder = ZlibDecoder::new(bytes);
        let mut data = Vec::with_capacity(self.size);
        decoder
            .by_ref()
            .take(self.size as u64 + 1)
            .read_to_end(&mut data)?;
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
struct Manifest {
    version: u32,
    files: Vec<Entry>,
}

pub struct Pack {
    pub hash: String,
    pub manifest: String,
    items: HashMap<String, Vec<u8>>,
}

impl Pack {
    pub fn open(path: &Path) -> Result<Self> {
        let mut bytes = vec![];
        File::open(path)
            .with_context(|| format!("opening {}", path.display()))?
            .take(96 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)?;
        ensure!(bytes.len() <= 96 * 1024 * 1024, "pack exceeds 96 MiB");
        Self::decode(&bytes)
    }

    fn decode(bytes: &[u8]) -> Result<Self> {
        let mut rest = bytes.strip_prefix(b"FJORD01\n").context("unknown pack")?;
        let mut header = [0; 4];
        rest.read_exact(&mut header)?;
        let length = u32::from_le_bytes(header) as usize;
        ensure!(
            length <= 65536 && length <= rest.len(),
            "invalid manifest size"
        );
        let manifest = String::from_utf8(rest[..length].to_vec())?;
        let meta: Manifest = serde_json::from_str(&manifest)?;
        ensure!(
            meta.version == 1 && meta.files.len() == 32,
            "incompatible scene"
        );
        rest = &rest[length..];
        let mut budget = 160 * 1024 * 1024usize;
        let mut names = HashSet::new();
        let mut entries = Vec::with_capacity(meta.files.len());
        for entry in &meta.files {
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
                entry.size <= 32 * 1024 * 1024 && entry.size <= budget,
                "asset too large"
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
                        .map(|(entry, source)| entry.unpack(source))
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
        assert!(Pack::decode(&fixture("bird.bin", "wrong", false)).is_err());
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
        bytes[last] = b'x';
        let error = Pack::decode(&bytes).err().unwrap();
        assert_eq!(error.to_string(), "bad digest for bf.bin");
    }
}
