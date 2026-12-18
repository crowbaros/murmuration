uniform sampler2D uRelief;
vec3 mountainSun() {
    float east = mix(uBeam.x * .754 + .661 * (uMountain.z - .5), uBeam.x, uBeam.w);
    return normalize(vec3(east, 1., uBeam.y + .013));
}
float openSky(vec3 start, vec3 beam, float space) {
    float cover = 1.;
    for (int i = 0; i < 19; i++) {
        float t = (float(i) + .83) / 19.;
        float d = 13. + t * (263. + t * 5361.);
        vec3 probe = start + beam * d;
        vec2 st = probe.xy / vec2(16384., 13312.) + vec2(.5, .0);
        float resolution = .88 + 2.81 * t;
        float height = 1632. * textureLod(uRelief, st, resolution).x;
        float radius = space + d * .047;
        float slope = (probe.z - height) / radius;
        cover = min(cover, smoothstep(-1.23, .56, slope));
        if (cover < .001) break;
    }
    return cover;
}
