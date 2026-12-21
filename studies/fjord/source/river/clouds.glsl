// The lower deck is about 750 m above the inlet. Its broad shadows and
// the folds seen against the sky share horizontal positions in metres.
const float cloudHeight = 750.;
vec2 lowCloud(vec2 metres) {
    vec2 uv = metres * vec2(.000137, .000079);
    vec3 layer = vec3(uv, .467) + uAnvil.xyz;
    vec3 lower = vec3(uv * 1.61, .294) + uFront.xyz;
    vec2 shear = textureLod(uWeather, lower, .0).rg - .5;
    vec2 body = textureLod(uWeather, layer + vec3(.053 * shear, .0), .0).rg;
    float depth = dot(body, vec2(.73, .27)) + dot(shear, vec2(.237, .104));
    return vec2(smoothstep(.312, .683, depth), shear.y);
}
vec3 skySource() {
    vec2 source = mix(uSun.xy, uMoon.xy, uBeam.w);
    return vec3(source.x, lens, max(.113, horizon - source.y));
}
float cloudOver(vec3 hit) {
    vec3 ray = skySource();
    vec2 above = hit.xy + max(.0, cloudHeight - hit.z) * (ray.xy / ray.z);
    return lowCloud(above).x;
}
