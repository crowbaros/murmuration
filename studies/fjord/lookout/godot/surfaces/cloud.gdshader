shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;

uniform sampler2D clouds : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float seconds = 0.0;
uniform float light : hint_range(0.01, 4.0) = 1.0;

void fragment() {
    vec3 radiance = texture(clouds, UV - vec2(seconds * 0.00007969, 0.0)).rgb;
    ALBEDO = light * vec3(1.031, 0.964, 0.906) * radiance / max(vec3(0.01), 1.0 - radiance);
}
