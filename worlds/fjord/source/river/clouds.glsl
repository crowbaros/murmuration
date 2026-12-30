// The lower deck is about 750 m above the inlet. Its broad shadows and
// the folds seen against the sky share horizontal positions in metres.
const float cloudHeight = 750.;
vec2 lowCloud(vec2 metres, float lod) {
    vec2 uv = metres * vec2(.000137, .000079);
    vec3 layer = vec3(uv, .467) + uAnvil.xyz;
    vec3 lower = vec3(uv * 1.61, .294) + uFront.xyz;
    vec2 shear = textureLod(uWeather, lower, lod).rg - .5;
    vec2 body = textureLod(uWeather, layer + vec3(.053 * shear, .0), lod).rg;
    float depth = dot(body, vec2(.73, .27)) + dot(shear, vec2(.237, .104));
    return vec2(smoothstep(.312, .683, depth), shear.y);
}
vec3 skySource() {
    vec2 source = mix(uSun.xy, uMoon.xy, uBeam.w);
    return vec3(source.x, lens, max(.113, horizon - source.y));
}
float cloudOver(vec3 hit) {
    vec3 ray = skySource();
    vec2 slope = ray.xy / ray.z;
    float gap = max(.0, cloudHeight - hit.z);
    vec2 above = hit.xy + gap * slope;
    // The Sun and Moon each span roughly .00465 radians from centre to
    // rim. Differentiate gap * cot(elevation) along the deck. At grazing
    // angles even one small fold would stripe the entire valley wall.
    float radius = .00465 * gap * (1. + dot(slope, slope));
    float lod = log2(max(1., radius / 245.));
    return lowCloud(above, lod).x;
}
