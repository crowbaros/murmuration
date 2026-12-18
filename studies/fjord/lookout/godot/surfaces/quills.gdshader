shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D silk : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool blue = false;
uniform float gloss : hint_range(0.0, 1.0) = 0.32;
uniform vec3 shadow : source_color = vec3(0.06, 0.075, 0.10);
uniform vec3 sheen : source_color = vec3(0.175, 0.205, 0.24);

void fragment() {
    float type_id = round(UV2.x);
    float long_feather = step(17.5, type_id);
    float across = abs(COLOR.b * 2.0 - 1.0);
    float incline = 0.61 + COLOR.r * 0.38 + 0.41 * COLOR.g;
    float along = UV.x - incline * abs(UV.y);
    vec3 dapple = texture(silk, UV * vec2(2.42, 3.45) + COLOR.rg * vec2(1.0, 0.13)).rgb - 0.5;
    float rake = along + dapple.r * 0.0019 + 0.0009 * cos(along * 183.6 + UV.y * 168.0 + COLOR.r * 24.6);
    vec3 twill = texture(silk, vec2(rake * 2.034, UV.y * 1.47) + COLOR.rg * vec2(0.77, 0.18)).rgb - 0.5;
    float strand = rake * mix(718.0, 457.0, long_feather);
    float visible = 1.0 - smoothstep(0.125, 0.48, fwidth(strand));
    float barb = (0.67 * sin(TAU * strand) + 0.33 * cos(3.83 * strand + 1.13)) * visible;
    float shaft = (1.0 - smoothstep(0.00018, 0.00087, abs(UV.y))) * long_feather;
    float grain = dot(twill, vec3(0.61, 0.53, 0.37)) + dapple.r * 0.37;
    float grain_line = texture(silk, vec2(rake * 0.577, UV.y * 0.84) + COLOR.rg).b - 0.5;
    float overlap = mix(1.0, 0.73 + 0.29 * smoothstep(0.24, 0.92, COLOR.g) + grain_line * 0.38, long_feather);
    float shelter = blue ? 1.0 : 0.77 + 0.23 * UV2.y;
    float grazing = 1.0 - abs(dot(normalize(NORMAL), VIEW));
    vec3 tint = mix(shadow, sheen, COLOR.r * COLOR.r);
    tint *= 0.9 + COLOR.g * 0.19 + across * 0.06;
    if (type_id == 4.0 || type_id == 9.0) { tint *= 0.49; }
    if (type_id == 0.0) { tint *= 0.32; }
    if (type_id == 18.0 || type_id == 25.0) { tint *= 0.44; }
    if (type_id == 16.0) { tint *= 2.41; }
    tint *= 1.32 + 1.31 * long_feather;
    if (type_id == 3.0) { tint *= 1.12; }
    tint += vec3(0.006, 0.009, 0.014) * shaft;
    vec3 flash = mix(vec3(0.006, 0.017, 0.022), vec3(0.015, 0.006, 0.026), smoothstep(0.24, 0.7, grazing + dapple.g * 0.4));
    tint += flash * grazing * grazing * (0.45 + 0.74 * COLOR.r);
    if (blue) {
        tint = mix(vec3(0.004, 0.048, 0.096), vec3(0.021, 0.303, 0.445), smoothstep(0.39, 0.97, COLOR.g));
        tint *= (1.86 + 1.46 * COLOR.b) * (1.0 - 0.42 * smoothstep(0.55, 1.0, across));
        tint += vec3(0.011, 0.082, 0.13) * shaft;
    }
    float clump = 0.23 * grain_line + 0.203 * barb + 1.03 * grain;
    ALBEDO = tint * max(0.26, 1.0 + clump) * mix(0.30, 1.0, COLOR.a) * overlap * shelter;
    ROUGHNESS = clamp(0.641 - 0.145 * COLOR.r + 0.045 * barb + 0.108 * grain - 0.078 * long_feather - 0.04 * shaft + 0.06 * across, 0.31, 0.78);
    SPECULAR = gloss * (0.5 + 0.5 * COLOR.r) * (0.55 + 0.45 * COLOR.a) * shelter;
    AO = 0.29 + COLOR.a * 0.71;
    float bump = 0.074 * barb + 0.18 * grain + 0.067 * grain_line;
    vec2 vane = vec2(bump, sign(UV.y) * (0.076 * across + 0.81 * bump));
    NORMAL_MAP = vec3(0.5 + vane * mix(0.21, 0.47, long_feather), 1.0);
}
