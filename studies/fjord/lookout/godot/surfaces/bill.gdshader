shader_type spatial;
render_mode cull_disabled;

uniform sampler2D silk : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float polish : hint_range(0.0, 1.0) = 0.326;

void fragment() {
    if (!FRONT_FACING) { NORMAL = -NORMAL; }
    float part = round(UV2.x);
    vec2 cone = vec2(UV.x * 1.89, UV2.y * 0.49 + abs(UV.y) * 0.43);
    vec3 fiber = texture(silk, cone).rgb;
    vec3 pitting = texture(silk, cone * vec2(1.56, 2.17) + fiber.rg * vec2(0.008, 0.004)).rgb;
    vec3 layers = texture(silk, cone * vec2(0.51, 0.84) + vec2(0.12, 0.079)).rgb;
    float growth = smoothstep(0.57, 0.71, layers.r) * smoothstep(0.43, 0.63, fiber.b);
    float wear = smoothstep(0.51, 0.73, fiber.r + 0.29 * (pitting.b - 0.5));
    float grooves = dot(vec3(fiber.b, pitting.b, layers.g) - 0.5, vec3(0.39, 0.27, 0.12));
    float tone = part == 12.0 ? 0.027 : (part == 13.0 ? 0.85 : (part == 15.0 ? 3.6 : 1.29));
    vec3 keratin = vec3(0.016, 0.019, 0.024) * tone * (0.33 + 0.36 * fiber.g + 0.29 * fiber.r + 0.31 * COLOR.a + 0.16 * pitting.b);
    ALBEDO = keratin * max(0.47, 1.0 + 0.81 * grooves) + vec3(0.013, 0.016, 0.022) * (0.46 * growth + wear * wear * 0.52);
    ROUGHNESS = clamp(0.522 - 0.14 * fiber.g + grooves * 0.62 + 0.038 * (1.0 - COLOR.a), 0.29, 0.63);
    SPECULAR = polish;
    NORMAL_MAP = vec3(0.5 + (pitting.b - 0.5) * 0.048, 0.5 + (fiber.g - 0.5) * 0.033 + 0.031 * grooves, 1.0);
}
