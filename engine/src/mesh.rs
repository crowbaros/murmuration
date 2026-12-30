use crate::pack::Pack;
use anyhow::{Context, Result, ensure};
use std::collections::HashMap;
use wgpu::{VertexAttribute, VertexBufferLayout, VertexStepMode};

pub const SCHOOL_STRIDE: usize = 52;
const SCHOOL: [VertexAttribute; 6] = wgpu::vertex_attr_array![
    0=>Sint16x4, 1=>Sint16x4, 2=>Sint16x4, 5=>Sint16x4, 6=>Sint16x4,7=>Float32x3
];
const SCOUT: [VertexAttribute; 2] = wgpu::vertex_attr_array![3=>Float32x3, 4=>Float32x2];
const PLUMAGE: [VertexAttribute; 6] = wgpu::vertex_attr_array![
    0=>Sint16x4, 1=>Sint8x4, 2=>Sint16x2, 3=>Sint8x4, 4=>Sint8x4, 5=>Uint8x2
];
const LIFT: [VertexAttribute; 2] = wgpu::vertex_attr_array![6=>Sint16x4, 7=>Sint8x4];
const ROCK: [VertexAttribute; 3] = wgpu::vertex_attr_array![0=>Sint16x4, 1=>Sint8x4, 2=>Uint8x4];
const TREE: [VertexAttribute; 2] = wgpu::vertex_attr_array![0=>Sint16x4, 1=>Sint16x4];
const STAND: [VertexAttribute; 2] = wgpu::vertex_attr_array![3=>Sint16x4, 4=>Sint16x4];

pub fn layout(program: &str) -> Vec<VertexBufferLayout<'static>> {
    let points = |stride, attributes| VertexBufferLayout {
        array_stride: stride,
        step_mode: VertexStepMode::Vertex,
        attributes,
    };
    let instances = |stride, attributes| VertexBufferLayout {
        step_mode: VertexStepMode::Instance,
        ..points(stride, attributes)
    };
    match program {
        "birds" | "shadow" => vec![instances(SCHOOL_STRIDE as u64, &SCHOOL)],
        "scouts" => vec![instances(SCHOOL_STRIDE as u64, &SCHOOL), points(20, &SCOUT)],
        "flight" => vec![points(28, &PLUMAGE)],
        "rest" => vec![points(28, &PLUMAGE), points(12, &LIFT)],
        "divide" | "bank" => vec![points(16, &ROCK)],
        "pines" => vec![points(16, &TREE), instances(16, &STAND)],
        "canopy" => vec![instances(16, &TREE)],
        _ => vec![],
    }
}

pub struct Mesh {
    pub streams: Vec<Vec<u8>>,
    pub indices: Vec<u8>,
    pub short: bool,
    pub vertices: u32,
    pub instances: u32,
}

impl Mesh {
    fn plain(vertices: u32, instances: u32) -> Self {
        Self {
            streams: vec![],
            indices: vec![],
            short: false,
            vertices,
            instances,
        }
    }

    fn indexed(
        streams: Vec<Vec<u8>>,
        indices: &[u8],
        short: bool,
        vertices: usize,
        instances: u32,
    ) -> Result<Self> {
        let width = if short { 2 } else { 4 };
        ensure!(
            !indices.is_empty() && indices.len().is_multiple_of(3 * width),
            "incomplete faces"
        );
        for bytes in indices.chunks_exact(width) {
            let i = if short {
                u16::from_le_bytes(bytes.try_into()?) as usize
            } else {
                u32::from_le_bytes(bytes.try_into()?) as usize
            };
            ensure!(i < vertices, "index outside mesh");
        }
        Ok(Self {
            streams,
            indices: indices.to_vec(),
            short,
            vertices: (indices.len() / width) as u32,
            instances,
        })
    }
}

fn take<'a>(data: &mut &'a [u8], size: usize) -> Result<&'a [u8]> {
    data.split_off(..size).context("incomplete geometry")
}

fn count(data: &mut &[u8]) -> Result<u32> {
    let n = u32::from_le_bytes(take(data, 4)?.try_into()?);
    ensure!((1..=16_777_216).contains(&n), "bad mesh count");
    Ok(n)
}

fn model(pack: &Pack, name: &str, stride: usize) -> Result<Mesh> {
    let mut data = pack.get(&format!("{name}.bin"))?;
    let n = count(&mut data)? as usize;
    let faces = count(&mut data)? as usize;
    let raw = take(&mut data, n * stride)?;
    let short = name == "scouts";
    ensure!(
        data.len() == faces * if short { 2 } else { 4 },
        "bad index count in {name}"
    );
    let streams = match stride {
        24 => {
            let ao = pack.get(&format!("{name}.ao"))?;
            ensure!(ao.len() == n * 2, "wrong occlusion length");
            let mut body = vec![0u8; n * 28];
            for (i, point) in body.as_chunks_mut::<28>().0.iter_mut().enumerate() {
                point[..24].copy_from_slice(&raw[24 * i..24 * i + 24]);
                point[24..26].copy_from_slice(&ao[2 * i..2 * i + 2]);
            }
            let mut streams = vec![body];
            if matches!(name, "roost" | "ledge") {
                let mut pose = vec![0; n * 12];
                if name == "roost" {
                    let unfold = pack.get("unfold.bin")?;
                    ensure!(unfold.len() == n * 10, "wrong pose length");
                    for (point, src) in pose
                        .as_chunks_mut::<12>()
                        .0
                        .iter_mut()
                        .zip(unfold.as_chunks::<10>().0)
                    {
                        point[..6].copy_from_slice(&src[..6]);
                        point[8..].copy_from_slice(&src[6..]);
                    }
                }
                streams.push(pose);
            }
            streams
        }
        20 => vec![seeds(pack.get("school.bin")?), raw.to_vec()],
        _ => vec![raw.to_vec()],
    };
    Mesh::indexed(streams, data, short, n, 1)
}

pub fn seeds(school: &[u8]) -> Vec<u8> {
    let mut output = Vec::with_capacity(SCHOOL_STRIDE * 38170);
    for (id, bird) in school.as_chunks::<40>().0.iter().enumerate() {
        output.extend_from_slice(bird);
        let key = [0.53f32, 0.77, 0.731].map(|k| k * (id as f32));
        output.extend_from_slice(bytemuck::cast_slice(&key));
    }
    output
}

pub type Models = HashMap<String, Vec<Mesh>>;

pub fn load(pack: &Pack) -> Result<Models> {
    let mut models = Models::new();
    for (name, vertices, instances) in [("screen", 3, 1), ("spray", 4, 157), ("torrent", 4, 109500)]
    {
        models.insert(name.into(), vec![Mesh::plain(vertices, instances)]);
    }
    let school = pack.get("school.bin")?;
    ensure!(school.len() == 38170 * 40, "incompatible flock");
    let mut birds = Mesh::plain(4, 1);
    birds.streams.push(seeds(school));
    models.insert("school".into(), vec![birds]);
    for (name, stride) in [
        ("witness", 24),
        ("outlier", 24),
        ("roost", 24),
        ("ledge", 24),
        ("divide", 16),
        ("narrows", 16),
        ("cliff", 16),
        ("scouts", 20),
    ] {
        models.insert(name.into(), vec![model(pack, name, stride)?]);
    }
    models.insert(
        "reef".into(),
        vec![Mesh::indexed(
            vec![],
            pack.get("tide.bin")?,
            false,
            1664 * 896,
            1,
        )?],
    );
    for name in ["stands", "groves"] {
        let mut data = pack.get(&format!("{name}.bin"))?;
        let mut groups = vec![];
        while !data.is_empty() {
            let n = count(&mut data)? as usize;
            let trees = count(&mut data)?;
            let triangles = count(&mut data)? as usize;
            let points = take(&mut data, n * 16)?.to_vec();
            let roots = take(&mut data, trees as usize * 16)?.to_vec();
            let indices = take(&mut data, triangles * 2)?;
            groups.push(Mesh::indexed(vec![points, roots], indices, true, n, trees)?);
            ensure!(groups.len() <= 64, "too many tree models");
        }
        models.insert(name.into(), groups);
    }
    let mut data = pack.get("spruce.bin")?;
    let mut index = 0;
    while !data.is_empty() {
        let sizes = [count(&mut data)?, count(&mut data)?];
        for (part, n) in sizes.into_iter().enumerate() {
            let mut mesh = Mesh::plain([12, 10][part], n);
            mesh.streams
                .push(take(&mut data, 16 * n as usize)?.to_vec());
            models.insert(format!("tree{index}-{part}"), vec![mesh]);
        }
        index += 1;
        ensure!(index <= 64, "too many crowns");
    }
    Ok(models)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn index_ranges_are_checked_before_upload() {
        let invalid = [0, 0, 1, 0, 3, 0];
        assert!(Mesh::indexed(vec![], &invalid, true, 3, 1).is_err());
        assert!(Mesh::indexed(vec![], &invalid, true, 4, 1).is_ok());
        assert!(Mesh::indexed(vec![], &invalid, false, 4, 1).is_err());
    }
}
