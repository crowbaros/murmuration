shader_type spatial;
render_mode cull_disabled;

uniform float softness : hint_range(0.0, 1.0) = 0.53;

void fragment() {
    if (!FRONT_FACING) { NORMAL = -NORMAL; }
    ALBEDO = vec3(0.016, 0.021, 0.029) * (0.58 + 0.65 * COLOR.r) * (0.59 + 0.41 * COLOR.a);
    ROUGHNESS = softness;
    SPECULAR = 0.32;
    AO = 0.28 + 0.72 * COLOR.a;
}
