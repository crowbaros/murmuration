shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;

uniform sampler2D clouds : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ripple : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D snowline : source_color, filter_linear_mipmap, repeat_disable;
uniform float seconds = 0.0;
uniform float breeze : hint_range(0.0, 2.0) = 0.7;

void fragment() {
    vec2 basin = UV * 400.0;
    float motion = seconds * breeze;
    vec2 swell = (basin + motion * vec2(0.0056, -0.036)) / 48.0;
    float lod = clamp(log2(max(0.001, length(dFdy(swell)))) + 9.1, 0.0, 9.0);
    float near_water = 1.0 - smoothstep(64.0, 482.0, basin.y);
    float crest = textureLod(ripple, swell, lod).r - 0.5;
    float crosswind = textureLod(ripple, (basin + motion * vec2(-0.0057, -0.017)) / 24.0, lod + 0.96).g - 0.5;
    float shimmer = textureLod(ripple, (basin + motion * vec2(0.0062, -0.011)) / 9.0, lod + 2.1).b - 0.5;
    vec2 slope = vec2(crosswind * 0.057 + 0.0031 * sin(dot(basin, vec2(0.48, 0.37)) + motion * 0.22),
            crest * mix(0.089, 0.179, near_water) + near_water * (crosswind * 0.098 + shimmer * 0.051));
    vec3 ray = mat3(INV_VIEW_MATRIX) * -VIEW;
    vec3 normal = normalize(vec3(slope.x, 1.0, -slope.y));
    vec3 reflected = reflect(ray, normal);
    vec2 sight = reflected.xy / max(0.1, -reflected.z);
    vec3 heights = textureLod(snowline, vec2(clamp(0.5 + sight.x, 0.002, 0.998), 0.5), 1.2).rgb / 3.0;
    vec3 exposed = smoothstep(heights - vec3(0.006, 0.006, 0.021), heights + vec3(0.006, 0.006, 0.009), vec3(sight.y));
    vec2 chart = vec2(0.25 + (2.15 - atan(1.51 * sight.x)) / TAU - seconds * 0.00007969,
                      0.5 - atan(2.16 * max(sight.y, 0.002), length(vec2(1.51 * sight.x, 1.0))) / PI);
    vec3 sky = textureLod(clouds, chart, 4.5).rgb;
    vec3 cloud = sky / max(vec3(0.035), 1.0 - sky);
    vec3 mountains = mix(vec3(0.061, 0.114, 0.188), cloud, exposed.b);
    vec3 water = mix(vec3(0.038, 0.077, 0.124), mountains, exposed.g);
    water = mix(vec3(0.016, 0.028, 0.042), water, exposed.r);
    float fresnel = 0.0204 + 0.9796 * pow(1.0 - clamp(dot(normal, -ray), 0.0, 1.0), 5.0);
    ALBEDO = water * (0.047 + 0.233 * fresnel) * vec3(0.667, 0.837, 0.962);
}
