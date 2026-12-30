vec3 runningWater(vec3 colour, vec3 p) {
    bool source = p.z > 140.9;
    float q = source ? (142. - p.z) / 21. : (57. - p.z) / 23.;
    if (source ? (q < -1.15 || q > .052) : (q < -.31 || q > 1.13)) return colour;
    float bed = source ? -94.5 * q : -18.49 - 26. * q;
    float course = source ? 9. - 26.46 * q : -13.861 - 10. * q + 1.1 * sin(7. * q);
    float offset = p.x - course;
    float high = source ? smoothstep(.0, .61, -q) : 0.;
    float shelf = source ? 0. : 1. - smoothstep(.0, .254, q);
    float width = 2.21 + 1.429 * uCoast.x + 2.16 * shelf + 4.97 * high;
    float d = offset / width;
    float plain = square(d) + square((p.y - bed - .27) / (3.017 + high));
    if (plain > 6.1) return colour;
    float elapsed = source ? q * (8.63 - 3.91 * q) : 4.02 + q * (2.76 - .36 * q);
    float now = elapsed / 10.911 - uTorrent.z;
    float near = elapsed / 19.497 - uTorrent.y;
    vec2 bends = textureLod(uWeather, vec3(.008 * offset, now, .132), 0.).rg;
    float side = offset + .291 * (bends.g - .52);
    vec2 wake = textureLod(uWeather, vec3(.076 * side, 3. * near, .137), 0.).rg;
    vec2 white =
        textureLod(uWeather, vec3(.171 * side, 4. * now + .019 * wake.x, .018 * p.y), 0.).rg;
    vec2 grain = textureLod(uWeather, vec3(.42 * offset, 9. * near, .057 * p.y), 0.).rg;
    float field = .29 * bends.x + .12 * bends.y + .39 * wake.x + .2 * white.g;
    float flash = grain.r + .39 * white.r + .17 * grain.g;
    float lip = source ? 1. - smoothstep(.0, .137, -q) : smoothstep(.81, 1.041, q);
    float foam = smoothstep(.19, .711, field + .247 * (flash - .76) + .36 * lip);
    float spark = .16 * smoothstep(.83, 1.23, flash);
    float head = source ? .71 : 1.;
    float light = .487 + .39 * field + .267 * white.x + spark;
    vec3 froth = mix(vec3(.447, .462, .501), vec3(.497, .446, .37), .6 * uLight.x);
    vec3 tint = mix(vec3(.067, .174, .216), froth, min(.989, foam * (head + lip * .39)));
    tint *= mix(vec3(1.), vec3(.293, .407, .563), uLight.y) * light;
    float foamWidth = exp(-plain) * (.881 + .46 * wake.y + .37 * field);
    float weight = smoothstep(.063, .787, foamWidth);
    weight *= source ? smoothstep(-1.14, -.74, q) * (1. - smoothstep(.0, .05, q))
                     : smoothstep(-.31, -.04, q) * (1. - smoothstep(.971, 1.121, q));
    return mix(colour, tint * mix(.91, 1.39, 1. - smoothstep(58., 139., p.z)), weight);
}
