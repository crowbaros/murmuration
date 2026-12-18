shader_type spatial;
render_mode cull_disabled;

uniform sampler2D slate : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D veins : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float rain : hint_range(0.0, 1.0) = 0.5;

varying vec3 stone;

void vertex() {
    stone = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec3 p = (vec3(stone.x, -stone.z, stone.y + 5.3)) * 3.64;
    vec3 weight = pow(abs(normalize(cross(dFdx(p), dFdy(p)))), vec3(4.0));
    weight /= max(0.01, dot(weight, vec3(1.0)));
    vec3 cut = weight.x * texture(slate, p.yz * vec2(1.0, -1.0)).rgb
             + weight.y * texture(slate, p.xz * vec2(1.0, -1.0)).rgb
             + weight.z * texture(slate, p.xy * vec2(1.0, -1.0)).rgb;
    vec3 streak = texture(veins, UV).rgb;
    float level = dot(streak, vec3(0.32, 0.49, 0.19));
    vec3 base = vec3(0.114, 0.138, 0.174) * (0.086 + 0.968 * cut.r) * (0.82 + 0.88 * level);
    ALBEDO = mix(base, base * vec3(1.21, 0.95, 0.67), smoothstep(0.174, 0.395, level)) * (0.27 + 0.73 * COLOR.a);
    ROUGHNESS = 0.491 + 0.22 * cut.b - 0.12 * streak.g - rain * 0.3;
    SPECULAR = 0.29 + 0.15 * rain;
    AO = 0.24 + 0.76 * COLOR.a;
    NORMAL_MAP = vec3(0.5 + 0.61 * dFdx(cut.g), 0.5 + 0.42 * dFdy(cut.g), 1.0);
}
