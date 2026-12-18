struct Vertex {
    @builtin(position) position: vec4f,
    @location(0) @interpolate(flat) tap: u32,
}

@vertex
fn triangle(@builtin(vertex_index) i: u32, @builtin(instance_index) tap: u32) -> Vertex {
    let xy = vec2f(f32((i << 1u) & 2u), f32(i & 2u));
    return Vertex(vec4f(2.0 * xy - 1.0, 0.0, 1.0), tap);
}

@group(0) @binding(0) var source: texture_2d<f32>;
@group(0) @binding(1) var previous: texture_2d<f32>;

@fragment
fn expose(input: Vertex) -> @location(0) vec4f {
    let pixel = vec2i(input.position.xy);
    let c = textureLoad(source, pixel, 0).rgb;
    let linear = select(c / 12.92, pow((c + 0.055) / 1.055, vec3f(2.4)), c > vec3f(0.04045));
    let light = vec4f(linear, 1.0);
    if (input.tap == 0u) {
        return light;
    }
    return light + textureLoad(previous, pixel, 0);
}

@fragment
fn develop(input: Vertex) -> @location(0) vec4f {
    let light = textureLoad(source, vec2i(input.position.xy), 0);
    let x = light.rgb / light.a;
    let rgb = select(x * 12.92, 1.055 * pow(x, vec3f(1.0 / 2.4)) - 0.055, x > vec3f(0.0031308));
    return vec4f(rgb, 1.0);
}
