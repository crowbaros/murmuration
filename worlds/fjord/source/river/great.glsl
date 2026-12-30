const vec2 greatEye = vec2(.274, .0689);

vec2 socket(vec2 point) {
    return (point - greatEye) / vec2(.0217, .0158);
}

float greatScale() {
    return clamp(uWorld.z / uWorld.w * .62, .18, 1.) * uShape.w;
}

float greatWingspan(float size) {
    vec3 bird = aSculpture.xyz / 28000.;
    float outer = smoothstep(.139, .721, abs(bird.z));
    float fan = smoothstep(.182, .451, -bird.x);
    float span = .645 * (.872 + .238 * size) * (.956 + .047 * uSeed.w);
    return span * (1. + .16 * outer + .207 * fan);
}

vec3 downstroke(float t, vec4 shape, float trim) {
    vec3 p = shape.xyz;
    float side = sign(p.z);
    float span = abs(p.z);
    float wave = 1.453 + .085 * uWind.z + (2.323 + .19 * trim) * tanh(.132 * t) + .235 * trim;
    float bank = envelope(t, -7.97, .436, 1.34, 8.27);
    float bend = .263 * side + bank * ((.192 + .046 * trim) * side - .089);
    float shoulder = .173 * cos(wave) + bend + .068;
    float elbow = .226 * cos(wave - .272 - .172 * trim) - .046 * trim + bend + .082;
    float tip = .216 * cos(wave - .534 - .251 * trim) + bend + .037 * side - .016;
    float lengthA = min(.348, span);
    float lengthB = clamp(span - .348, 0., .319);
    float lengthC = max(0., span - .667);
    float reach = lengthA * cos(shoulder) + lengthB * cos(elbow) + lengthC * cos(tip);
    float lift = lengthA * sin(shoulder) + lengthB * sin(elbow) + lengthC * sin(tip);
    float drive = sin(wave - .113);
    float feather = (shape.w - .791) / .027;
    if (shape.w > .74) {
        float flex = smoothstep(.526, 1.03, span);
        float split = (feather - 4.5) * -.0032 * flex;
        p.x *= 1. - .105 * flex;
        p.x -= (.017 + .063 * trim) * flex * span;
        p.x += split;
        p.y += .023 * drive * flex + .016 * flex * sin(.471 * feather + t * .731);
        p.y -= flex * (.018 + .018 * side) * smoothstep(4., 9., feather);
    }
    float narrow = smoothstep(.153, .671, span);
    p.x = mix(p.x, .741 * p.x - .023, narrow);
    p.x += (-.065 + .051 * drive + .063 * side) * span + .048 * span * span;
    p.x -= .011 * side * sin(5.19 * span) * smoothstep(.19, .54, span);
    p.z = side * reach * (.967 - .021 * trim);
    p.y += lift * (.886 + .004 * side) + (.209 - .076 * drive) * span * (p.x + .173 * span);
    return p;
}

vec2 browShift(vec2 point, vec2 d) {
    vec2 q = point - greatEye;
    float across = mix(q.x, d.x, .246);
    float line = q.y + .384 * q.x + .0041;
    float ridge = .0089 - .402 * across - 1.76 * across * across;
    float taper = 1. - smoothstep(.014, .057, abs(across + .001));
    float opening = .034 + .013 * smoothstep(.15, .52, 1. - uShape.w * uShape.w);
    float below = ridge - opening * taper;
    float upper = ridge + .316 * line;
    float lower = below + .683 * (line + .01 * bell(q.x / .021));
    vec2 stream = vec2(across, line < .0 ? lower : upper);
    vec2 orbit = socket(point);
    float weight = (1. - smoothstep(.034, .071, abs(q.x))) *
                   (1. - smoothstep(.029, .061, abs(line)));
    if (dot(orbit, orbit) < 1.) {
        stream.x = .0057 + .0176 * orbit.x;
        stream.y = -.0026 + .0107 * orbit.y - .367 * stream.x;
    }
    return (stream - d) * weight;
}

vec3 unison(float t, vec4 shape, float trim) {
    vec3 p = shape.xyz;
    float depth = uBand.y;
    float scale = .237 + .006 * uWind.z;
    float sweep = -.437 + .076 * trim + .069 * sin(.248 * t + uWind.z - .32);
    float attitude = .008 - .022 * trim + .014 * cos(.391 * t);
    float offset = .006 * sin(.723 * t + .91);
    if (shape.w > .5) {
        p = downstroke(t, shape, trim);
    } else if (shape.w > .19) {
        float spread = .521 + .181 * trim + .096 * cos(.529 * t + .199);
        float fan = smoothstep(.223, .586, -p.x);
        p.y += p.z * spread - .061 * fan - .016;
        p.x += .032 - fan * (.021 + .026 * cos(p.z * 6.7));
        p.z *= 1.017 + .082 * trim;
    }
    float head = .006 * smoothstep(.102, .265, p.x);
    float bill = smoothstep(.334, .497, p.x);
    float intent = envelope(t, -4.61, -1.68, 1.84, 4.52);
    float nod = .113 * intent * smoothstep(.12, .291, p.x);
    p.y += head - (.009 + .004 * intent) * bill * bill;
    p.y -= nod * (p.x - greatEye.x);
    p.y *= 1. - .119 * (1. - smoothstep(.0, .218, p.x)) * (1. - smoothstep(.08, .165, shape.w));
    p.y += .009 * intent * bell((p.x - .311) / .053) * smoothstep(.053, .126, p.y);
    if (shape.w > .09 && shape.w < .17) {
        float line = .0497 - .0078 * smoothstep(.401, .481, shape.x);
        float edge = bell((shape.x - .401) / .064);
        float upper = shape.y - line;
        p.y += intent * edge * (-.0027 * sign(upper) - .095 * upper);
    }
    float neck = smoothstep(.112, .237, p.x) * (1. - smoothstep(.306, .381, p.x));
    p.y += .012 * neck * smoothstep(.068, .136, p.y);
    p.x *= 1.113;
    p.x += .018 * bill;
    p.xy = rotate2(p.xy, attitude);
    p.xz = rotate2(p.xz, -sweep);
    p.y += offset;
    float focus = envelope(t, -3.74, -1.44, 1.43, 3.46);
    if (shape.w < .1 && focus > 0.) {
        vec3 mark = vec3(greatEye.x * 1.113, greatEye.y + .006, 0.);
        mark.xy = rotate2(mark.xy, attitude);
        mark.xz = rotate2(mark.xz, -sweep);
        mark.y += offset;
        vec2 d = p.xy - mark.xy * (1. + p.z * scale) / (1. + mark.z * scale);
        p.xy += focus * browShift(shape.xy, d);
    }
    p = depth * scale * p.xzy;
    float tuck = 1. - .42 * focus * smoothstep(.176, .292, shape.x);
    vec3 flutter = vec3(1.071 * sin(p.x * .071 + p.y * .09 + .895 * t),
                        2.38 * sin(.07 * p.x + .11 * p.y - 1.34 * t),
                        1.003 * cos(.086 * p.z + .062 * p.y + 1.23 * t));
    p += vec3(tuck, 1., tuck) * flutter;
    return p;
}

vec3 greatCrow(float t, vec3 h) {
    vec4 bird = aSculpture / 28000.;
    vec4 key = mix(aFirst, aLast, smoothstep(-4.6, 4.6, t)) / 5500.;
    float depth = uBand.y;
    float aspect = uWorld.z / uWorld.w;
    float portrait = 1. - smoothstep(.64, 1.56, aspect);
    float side = bird.z;
    float reach = abs(side);
    float rank = .613 * key.x + .602 * bird.x + .237 * side;
    float finger = max(.0, (bird.w - .791) / .027);
    float branch = clamp(.239 * (finger - 4.34), -1., 1.);
    float tip = smoothstep(.396, .786, reach) * step(.75, bird.w);
    float leading = smoothstep(.065, .254, bird.x);
    float flight = smoothstep(-3.6, 3.6, t);
    float angle = .156 * t + 4.23 * rank + uShape.y + .17 * key.w;
    vec2 turnBird = rotate2(tanh(key.yz * .89), .127 * t + 1.986 * rank + uSeed.z);
    float path = .848 * bird.x - .143 * side + .127 * key.x - .132 * reach;
    float bend = .088 * sin(angle + .44 * side) + .101 * turnBird.x;
    float wide = path + bend + .062 * key.w;
    float drift = .599 * side - .196 * bird.x + .149 * turnBird.y + .127 * sin(.61 * angle);
    float up = .113 * sin(.919 * angle + .668 * side) - .059 * cos(.74 * angle - .737 * rank);
    up += .054 * turnBird.x + .035 * key.w + .113 * side;
    float wind = .64 * uShape.y + .177 * t;
    float flightline = (1. - smoothstep(10., 33., t)) * flight;
    float wake = flightline * smoothstep(.294, .584, reach);
    float brush = (.118 + .043 * cos(2.91 * reach + wind)) * branch;
    float curl = .052 * sin(7.29 * reach + wind - .47 * branch) + .038 * sin(1.31 * wind);
    float fan = .096 * side + curl + .051 * sign(side) + .031 + .021 * key.w;
    wide = mix(wide, -.021 - .163 * side - .217 * reach + .357 * bird.x + .082 * key.x, wake);
    wide += wake * (.052 * turnBird.x + .052 * sin(.686 * finger + wind));
    up = mix(up, fan + brush * tip + .019 * turnBird.y, wake);
    float eddy = flightline * smoothstep(.037, .629, reach);
    drift += eddy * (.082 * sin(wind + .135 * finger) - .05 * key.x);
    vec3 ribbon = vec3(wide, drift, up) * depth * .248;
    float tailwind = smoothstep(.35, .75, uFlow.y * uBand.w);
    float glide = max(tailwind, 1. - smoothstep(.25, .4, uFlow.z));
    float trim = mix(-glide, 1., smoothstep(.75, .9, uFlow.z));
    float arrival = .398 * key.w + .416 * h.x + .953 * reach - .904 * leading;
    float leave = .511 * key.w + .534 * h.y + 1.143 * branch * tip - .71 * reach + .245 * leading;
    float advance = 3.7 * max(-trim, 0.) * smoothstep(13., 19., uBand.z) * smoothstep(.31, .94, -side);
    float hold = smoothstep(-13.41 - advance, -.958, t - arrival) *
                 (1. - smoothstep(2.37, 14.31, t - leave));
    vec3 p = ribbon;
    if (hold > 0.) {
        vec3 wing = unison(t, bird, trim);
        float late = .71 * smoothstep(.986, 1., h.z) * (1. - leading);
        float tear = smoothstep(.59, 6.2, t - leave) * tip;
        wing.x += (11.23 * branch + 1.24 * key.y) * tear;
        wing.z += (1.011 * key.w + 29.83 * branch + 4.18 * cos(wind + 2.77 * reach)) * tear;
        float coast = smoothstep(1.16, 8.48, t) * flightline;
        wing.x -= coast * (24.1 * reach + 3.3 * sin(wind + 2.68 * side));
        wing.z += coast * (7.7 * side + 4.5 * cos(5.13 * reach + wind));
        p = mix(ribbon, wing, hold * (1. - late));
    }
    float front = 1. - smoothstep(-10.23, -1.29, t - .327 * key.w);
    float trail = envelope(t - leave, 1.86, 10.87, 16.3, 31.49);
    float fold = .534 * key.x - .426 * side + .672 * bird.x + .039 * key.y;
    float ripple = 6.51 * fold - .184 * t + uShape.y;
    float layer = .624 * side + .116 * key.w + .116 * bird.x;
    p.x += front * (8.91 * sin(.773 * ripple - .215 * layer) - 13.5 * bird.x);
    p.z += front * (20.48 * sin(ripple + .314 * layer) - 12.17 * side - .081 * p.z);
    p.x += trail * (10.72 * sin(1.07 * wind + .865 * finger + 4.64 * fold) - 27.2 * reach);
    p.z += trail * (11.7 * sin(ripple - 2.68 * side) + 13.6 * sin(.957 * wind + 4.271 * fold));
    float pace = t - .341 * 8.23 * atan(t / 8.23);
    p.xz *= uShape.w;
    p.y *= .5 + .5 * uShape.w;
    p.y += depth / greatScale();
    p.x += pace * uBand.z + depth * .021;
    float descent = -uFlow.x * envelope(t - .94 * key.x + .41 * side, 2.18, 16.55, 26., 49.);
    float headway = min(.117 * depth, max(0., 20.6 - uBand.z) * 10.78);
    p.x += descent * headway;
    p.z += eye.z + (uWind.x * p.y - .174 * descent * depth) / lens;
    float pair = mixedPanels(aspect) * (1. - smoothstep(.0, .055, 1. - uShape.w * uShape.w));
    float offset = portrait * uWorld.x - .121 * uBand.w * pair + uShape.z;
    p.x = uBand.w * p.x + offset * p.y / lens;
    vec2 orbit = socket(bird.xy);
    float spacing = 1. - .49 * hold * bell(length(orbit) / 1.91);
    p += vec3(.82, .91, .677) * spacing * sin(t * vec3(1.66, 1.91, 2.083) + h * turn * 2.5);
#ifdef STEERING_BANK
    if (uGather.w > 0. && t < -4.) {
        // A few leaders take a lower line through the approaching bank.
        // Spread the meeting points out and keep each bird at its own depth.
        vec3 across = uGather.xyz - eye;
        across.xz += vec2(16., 10.) * (2. * h.xy - 1.) - vec2(0., 6.);
        vec2 delta = across.xz * (p.y / across.y) - (p - eye).xz;
        float join = envelope(t, -19.5, -9.5, -8., -4.25);
        float flock = smoothstep(0., 2048., uGather.w);
        float first = (.56 + .42 * leading) * smoothstep(.52, 1., h.z);
        // The displacement peaks at 43 m and falls away for distant
        // birds. Ease the sideways pull so the leaders keep flying forward.
        float limit = 1. / (1. + dot(delta, delta) / (86. * 86.));
        p.xz += vec2(.47, 1.) * delta * (first * flock * join * limit);
    }
#endif
    float rise = p.z - 13.;
    p.z = 10. + .5 * (rise + sqrt(rise * rise + 211.));
    return p;
}

vec3 greatPlumage(vec3 colour, vec3 p, float t, float ventral, float sheen) {
    float focus = envelope(t, -2.41, -1.33, 1.18, 2.09);
    if (focus == 0.) return colour;
    vec2 iris = socket(aSculpture.xy / 28000.);
    float night = smoothstep(.21, 1., uLight.y);
    float moonlight = uMoon.z;
    float bearing = uBand.w * tanh(4.3 * (uMoon.x - project(p).x));
    float shine = mix(-.184 * uBand.w, .234 * bearing, night * moonlight);
    vec2 glint = iris - vec2(shine + .157 * t, .193);
    float flash = 1.807 * ellipse(glint / vec2(.223, .302)) * (.44 + .56 * ventral + .31 * sheen);
    float cap = .345 + .427 * moonlight;
    flash = mix(flash, cap * tanh(flash * .823 / cap), night);
    return mix(colour, .224 * colour + vec3(.798, .898, 1.) * flash,
               focus * (1. - smoothstep(.57, 1.21, length(iris))));
}
