struct Vertex {
    @builtin(position) position: vec4f,
    @location(0) uv: vec2f,
}

@vertex
fn triangle(@builtin(vertex_index) index: u32) -> Vertex {
    let xy = vec2f(f32((index << 1u) & 2u), f32(index & 2u));
    return Vertex(vec4f(2.0 * xy - 1.0, 0.0, 1.0), xy);
}

@group(0) @binding(0) var source: texture_2d<f32>;
@group(0) @binding(1) var filtering: sampler;

@fragment
fn reduce(@location(0) uv: vec2f) -> @location(0) vec4f {
    return textureSampleLevel(source, filtering, vec2f(uv.x, 1.0 - uv.y), 0.0);
}

@fragment
fn display(@location(0) uv: vec2f) -> @location(0) vec4f {
    return vec4f(textureSampleLevel(source, filtering, uv, 0.0).rgb, 1.0);
}

fn to_linear(c: vec3f) -> vec4f {
    return vec4f(select(c / 12.92, pow((c + 0.055) / 1.055, vec3f(2.4)), c > vec3f(0.04045)), 1.0);
}

@fragment
fn srgb(@location(0) uv: vec2f) -> @location(0) vec4f {
    return to_linear(textureSampleLevel(source, filtering, uv, 0.0).rgb);
}

// Apply the capture table in encoded SDR, before any surface conversion.
@group(0) @binding(2) var<uniform> gains: array<vec4u, 64>;

fn limited(uv: vec2f) -> vec3f {
    let rgb = vec3u(round(textureSampleLevel(source, filtering, uv, 0.0).rgb * 255.0));
    let peak = max(max(rgb.r, rgb.g), rgb.b);
    let gain = gains[peak / 4u][peak % 4u];
    return vec3f((rgb * gain + vec3u(32768u)) >> vec3u(16u)) / 255.0;
}

@fragment
fn limited_display(@location(0) uv: vec2f) -> @location(0) vec4f {
    return vec4f(limited(uv), 1.0);
}

@fragment
fn limited_srgb(@location(0) uv: vec2f) -> @location(0) vec4f {
    return to_linear(limited(uv));
}
