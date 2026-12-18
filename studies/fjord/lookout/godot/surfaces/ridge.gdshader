shader_type spatial;
render_mode cull_disabled, unshaded, fog_disabled;

uniform sampler2D shale : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool pines = false;
uniform float sea_mist : hint_range(0.2, 2.0) = 1.0;
uniform vec3 air = vec3(0.018, 0.054, 0.167);

varying vec3 shore;

void vertex() {
    vec3 point = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
    shore = vec3(point.x, -point.z, point.y + 5.3);
}

void fragment() {
    float distance_m = length(shore.xy);
    float near_bank = 1.0 - smoothstep(399.0, 679.0, distance_m);
    float damp = mix(0.34 + 0.66 * smoothstep(0.0, 134.0, shore.z), 1.0, near_bank);
    float spread = mix(mix(118.0, 186.0, smoothstep(2390.0, 2950.0, distance_m)), 24.0, near_bank);
    vec3 p = shore / spread;
    vec2 q = vec2(p.x + 0.47 * p.y, p.z + 0.137 * p.x + 0.38 * p.y);
    vec3 fault = texture(shale, q * 0.37).rgb;
    vec3 cliff = texture(slate, q + 0.19 * fault.gr).rgb;
    vec3 scree = texture(shale, q * 3.71).rgb;
    vec3 layers = mix(cliff, scree, 0.09 + 0.41 * fault.r);
    vec3 bed = mix(vec3(0.383, 0.398, 0.417), vec3(0.166, 0.197, 0.112), COLOR.b * fault.b);
    float vein = max(0.02, layers.r + 0.43 * (fault.g - 0.5));
    vec3 rock = bed * (0.28 + COLOR.r) * vein * damp;
    float snow = smoothstep(0.014, 0.15, COLOR.g) * smoothstep(0.13, 0.638, COLOR.g + (fault.r - 0.309) * 0.88 + (cliff.g - 0.5) * 1.42);
    vec3 granite = mix(rock, vec3(0.79, 0.85, 0.91), snow);
    vec3 face = granite * mix(vec3(0.127, 0.192, 0.297), vec3(0.067, 0.093, 0.148), near_bank);
    if (pines) {
        face = vec3(0.0027, 0.0051, 0.0091) * (0.38 + 0.91 * COLOR.r);
    }
    float ground = exp(-max(0.0, shore.z) / 141.0);
    float down_channel = clamp(distance_m / 10700.0, 0.0, 1.0);
    float depth = pow(distance_m / 5000.0, 1.14);
    float opacity = 1.0 - exp(-sea_mist * (depth * (0.666 + 0.329 * ground) + 0.0008 + 0.042 * ground * smoothstep(220.0, 820.0, distance_m)));
    float channel = (shore.x / max(1.0, shore.y) + 0.025) / 0.17;
    float sun = exp(-channel * channel) * (down_channel * down_channel * 1.49 + 0.155 * ground);
    vec3 light = air + down_channel * vec3(0.058, 0.127, 0.226) + sun * vec3(0.125, 0.096, 0.043);
    ALBEDO = mix(face, light, opacity);
}
