shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform float membrane : hint_range(0.0, 1.0) = 0.0;
uniform float wetness : hint_range(0.0, 1.0) = 0.71;

void fragment() {
    float r = length(UV);
    float phi = atan(UV.x, UV.y);
    float iris = smoothstep(0.57, 0.7, r) * (1.0 - smoothstep(0.83, 0.98, r));
    vec3 umber = vec3(0.034, 0.019, 0.010) * (0.84 + 0.13 * sin(phi * 34.0) + 0.10 * cos(phi * 79.0));
    vec3 pigment = vec3(0.0012, 0.0017, 0.0027) + umber * iris * (0.78 - 0.61 * UV.y);
    float edge = UV.x + UV.y * (0.128 - 0.211 * UV.y) + membrane * 2.626 - 1.284;
    vec3 veil = mix(vec3(0.04, 0.057, 0.076), vec3(0.158, 0.199, 0.253), smoothstep(-0.81, 0.91, UV.y));
    ALBEDO = mix(pigment, veil, 0.88 * smoothstep(-0.115, 0.096, edge));
    vec3 ray = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, normalize(NORMAL));
    vec3 sun = normalize(vec3(-0.767, 0.476, -0.409));
    vec3 difference = ray - sun;
    float spread = dot(dFdx(ray), dFdx(ray)) + dot(dFdy(ray), dFdy(ray));
    float variance = 0.0144 + 0.08 * spread + 0.082 * membrane;
    float patch = exp(-dot(difference, difference) / variance) * (0.0144 / variance);
    float gap = ray.y + 0.095 * ray.x - 0.211;
    float horizon = 1.0 - smoothstep(0.045, 0.122, abs(gap));
    float channel = smoothstep(-0.22, 0.065, ray.z) * (1.0 - smoothstep(0.695, 0.91, ray.x));
    float shine = smoothstep(0.19, 0.72, ray.y) * smoothstep(0.27, 0.65, ray.z);
    float fresnel = pow(1.0 - abs(dot(NORMAL, VIEW)), 3.0);
    vec3 air = vec3(0.032, 0.044, 0.061) * (horizon * channel + 3.31 * shine + 0.28 * fresnel);
    EMISSION = wetness * (1.0 - 0.72 * membrane) * (vec3(3.43, 2.51, 2.02) * patch * smoothstep(-0.695, -0.392, UV.x) + air);
    SPECULAR = 0.0;
    ROUGHNESS = 0.143 + 0.16 * membrane;
}
