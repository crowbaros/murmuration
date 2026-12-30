vec4 maskBird() {
    return aFace / vec4(120000., 120000., 120000., 32000.);
}

float headTurn(float t) {
    float q = (t - .568) * (.927 + .043 * (uWind.z - .5));
    float pause = .631 * exp(-.215 * q * q);
    return .997 * tanh(.284 * q * (1. - pause)) + .078 * (uWind.z - .5);
}

float nearSide(float yaw, float side) {
    return 1. - smoothstep(.079, .57, yaw * side);
}

float blinkAt(float t, float side) {
    float close = t - .038 * side - .15 * (uWind.z - .5);
    return envelope(close, 1.137, 1.725, 1.825, 2.47);
}

vec2 orbitAt(vec3 head) {
    return vec2(-sign(head.y) * head.x / .01029, (head.z - .09135 * head.x) / .01013);
}

vec3 look(vec3 point, float pitchAngle, float yaw, float tilt) {
    vec3 p = vec3(point.y, -point.x, point.z);
    p.yz = rotate2(p.yz, pitchAngle);
    p.xy = rotate2(p.xy, yaw);
    p.xz = rotate2(p.xz, tilt);
    return p;
}

vec3 awaken(float t, vec3 h) {
    vec4 face = maskBird();
    vec3 head = face.xyz;
    float side = sign(head.y);
    float phase = uWind.z;
    float pitchAngle = .238 + .146 * cos(.474 * t - .252) + .043 * phase;
    float yaw = headTurn(t);
    float tilt = .049 * sin(.467 * t - .38) + .079 * (phase - .5);
    float settle = smoothstep(-6.7, -2.3, t) * (1. - smoothstep(2.4, 6., t));
    head.z -= .019 * smoothstep(.109, .212, head.x) * settle;
    vec3 p = look(head, pitchAngle, yaw, tilt);
    p.z *= 1. - .121 * smoothstep(.012, .12, p.z);
    if (face.w > .17 && face.w < .24) {
        float shoulder = smoothstep(.071, .14, abs(head.y));
        p.x += side * shoulder * (.089 + .034 * sin(phase + .417 * t));
        p.z += shoulder * (.036 * cos(.467 * t + .237 * side) - .013 - .039 * h.x);
    }
    float close = blinkAt(t, side);
    float nearEye = nearSide(yaw, side);
    float clear = envelope(t, -3.62, -.83, 1.88, 4.74) * nearEye;
    vec3 frame = uFlockView.w > .0 ? uFlockView.yzw : uWorld.xzw;
    float aspect = frame.y / frame.z;
    float portrait = 1. - smoothstep(.71, 1.43, aspect);
    float dual = smoothstep(2.52, 3.1, aspect) * (1. - smoothstep(4.1, 4.85, aspect));
    float stacked = smoothstep(.64, .846, aspect) * (1. - smoothstep(.937, 1.17, aspect));
    bool framed = uShape.w > .0;
    float panorama = min(1., 5.41 / aspect);
    float span = framed ? uShape.w : clamp(aspect / .998, .356, 1.) * (1. - .19 * stacked) * panorama;
    float mixed = mixedPanels(aspect);
    float scale = (2.27 + .13 * phase) * span;
    vec3 orbit = look(vec3(.0087, .0623 * side, -.0033), pitchAngle, yaw, tilt);
    vec2 iris = vec2(.01358, .0083);
    if (face.w > .54) {
        vec2 disk = orbitAt(head);
        disk.x *= .952 - .237 * yaw * side;
        disk.y -= .073 * disk.x * side + .074 * square(disk.x);
        disk.y = min(disk.y, .311 + .272 * disk.x * side + .284 * disk.y);
        disk.y *= 1. - .706 * close;
        disk.y -= .086 * close;
        disk = rotate2(disk, tilt + .254 * side);
        vec2 anchor = orbit.xz * (1. + p.y * scale / lens) / (1. + orbit.y * scale / lens);
        vec3 scatter = vec3(.028, .032, .021) * sin(h * turn + head.yzx * 241. + .374 * t);
        scatter.x -= .031 * side;
        scatter.z -= .016;
        p.y += .037 * (h.x - .5) + .018 * sin(h.z * turn + t * .694);
        float blend = nearEye * envelope(t, -5.3, -1.84, 2.35, 5.3);
        p.xz = mix(p.xz, anchor + iris * disk, blend);
        p += scatter * (1. - blend);
    } else if (face.w < -.17) {
        float line = (face.w + .31) / .08;
        float along = (line - .553) * .061;
        float end = smoothstep(.46, 1., line);
        float top = .0018 + .329 * along + .212 * head.z + .0039 * sin(3.4 * line) - .004 * end;
        vec2 leading = vec2(side * along, top);
        leading = rotate2(leading, tilt);
        vec2 root = orbit.xz * (1. + p.y * scale / lens) / (1. + orbit.y * scale / lens);
        vec2 sweep = root + leading + vec2(.0051, .0068 + .011 * end) * vec2(h.z - .5, h.x - .5);
        p.xz = mix(p.xz, sweep, (.796 - .661 * end - .21 * h.z) * clear);
    } else {
        vec2 relative =
            (p.xz - orbit.xz * (1. + p.y * scale / lens) / (1. + orbit.y * scale / lens)) / iris;
        relative = rotate2(relative, -.272 * side);
        float r = sqrt(.731 + dot(relative, relative));
        float hole = 1.235 * clear * (1. - .231 * close);
        vec2 offset = relative * (sqrt(r * r + hole * hole) / r - 1.);
        p.xz += iris * rotate2(offset, .272 * side) * bell(r / 3.27);
    }
    vec4 key = aFirst / 5500.;
    float along = .694 * key.x + .98 * head.y + .061 * (h.x - .5);
    float wave = 3.84 * along + .129 * t + uShape.y;
    vec2 strand = rotate2(key.yz, .141 * t + 3.47 * along + uSeed.z);
    float west = .382 * along + .086 * sin(1.76 * wave) + .038 * key.y;
    float air = .239 + .093 * sin(wave) + .076 * cos(.191 * t + 1.48 * along) + .031 * strand.y;
    float folds = .162 * sin(3.09 * along - .179 * t) + .103 * strand.x + .017 * key.w;
    float approach = framed ? uWind.x - .212 * span : .245 + .121 * stacked + .041 * (1. - panorama);
    vec3 flight = vec3(west, folds, air - .245) * span + vec3(.0, .0, approach);
    float sweep = 2.21 * head.y + .216 * key.x + .289 * (h.z - .5);
    float form = smoothstep(-12.76, -1.38, t - sweep);
    float stream = .5 + .5 * sin(149.5 * head.y + 39. * head.x + 16.1 * head.z);
    float delay = 1.58 + 2.86 * head.y + 1.26 * stream + 1.08 * h.x;
    if (face.w > .17 && face.w < .24) delay -= 1.147;
    float lift = smoothstep(.0, 8.77, t - delay);
    float join = form * (1. - lift) * (1. - .96 * smoothstep(.991, 1., h.z));
    float release = smoothstep(-.417, 8.39, t - delay);
    flight.z += release * span * (.174 * sin(8.1 * head.y + wave * .71) + .026 * strand.x);
    flight.y += .137 * span * release * tanh(2.1 * key.y);
    float nod = .017 * cos(.385 * t - .092);
    float height = framed ? uWind.x + span * nod : .457 + nod + .059 * dual + .121 * stacked;
    if (!framed && panorama < 1.) height = .286 + (.171 + nod) * panorama;
    vec3 target = p * scale;
    target.z += height * (1. + target.y / lens);
    target.x += release * span * .112;
    target.z += release * span * (.106 - .242 * stream);
    vec3 flock = mix(flight, target, join);
    float depth = uBand.y / span;
    float pace = t - (1. - .611) * 8.61 * atan(t / 8.61);
    float pan = pace * uBand.z * lens / depth + .018 * span;
    float hold = envelope(t, -14., -3.1, 3.4, 14.);
    float anticipate = framed ? .16 * span * yaw : .189 * portrait * span * yaw + .158 * mixed * yaw;
    float offset = (framed ? uShape.z : .611 * dual + portrait * frame.x) - uBand.w * hold * anticipate;
    flock.x = uBand.w * (flock.x + pan) + offset * (1. + flock.y / lens);
    flock *= depth / lens;
    flock.y += depth;
    flock.z += eye.z;
    float eyeDetail = face.w > .54 ? clear : .0;
    flock += mix(1., .27, eyeDetail) * vec3(.916, 1.104, .824) *
             sin(t * vec3(1.51, 1.68, 1.47) + h * turn * 2.6);
    flock += .494 * sin(head.yzx * 75. + .97 * t + turn * h.z);
    float rise = flock.z - 8.;
    flock.z = 7.4 + .5 * (rise + sqrt(rise * rise + 87.));
    return flock;
}

vec3 dawnPlumage(vec3 colour, float t, vec3 h, float ventral, float sheen) {
    vec4 face = maskBird();
    float appear = envelope(t, -7.74, -1.47, 2.06, 7.46);
    float grain = .32 + .49 * sheen + .38 * ventral;
    float edge = smoothstep(.003, .057, face.z);
    float ray = envelope(t, -3.46, -1.1, 2.39, 3.88);
    float body = face.w;
    float silver = .046 * edge + .013 + .021 * body;
    if (body < -.17) silver = .017;
    if (body > .17) silver = .079 + .037 * sin(141. * face.y + 43. * face.z);
    if (body > .269) silver = .042;
    if (body > .32) {
        float glimmer = bell((face.x - .117 - .031 * t) / .059);
        float ridge = smoothstep(.44, .491, body);
        float rim = smoothstep(.064, .155, face.x) * smoothstep(.368, .404, body);
        silver = .011 + (.411 + .317 * glimmer) * ridge + .039 * rim;
    }
    if (body > .54) {
        vec2 disk = orbitAt(face.xyz);
        float close = blinkAt(t, sign(face.y));
        float yaw = headTurn(t);
        float visible = nearSide(yaw, sign(face.y));
        float flash = visible * ellipse((disk - vec2(-.152 * uBand.w, .094)) / vec2(.227, .261));
        float ring = smoothstep(.78, .97, length(disk));
        float wet = body < .67 ? .001 + .127 * ring : .091 + .161 * smoothstep(.761, .857, body);
        float lid = smoothstep(-.31, .43, 2.98 * close - 1.31 - disk.x * sign(face.y));
        float glint = flash * ray * (3.12 + .48 * sheen);
#ifdef SMALL_GROUP
        float vane = smoothstep(.227, .618, aFeather.y);
        float span = smoothstep(.217, .541, abs(aVertex.z));
        float reflectance = aFeather.x > .5 ? mix(.58, 1.19, span) : .072;
        glint *= .037 + 3.22 * reflectance * vane;
#endif
        silver = mix(wet + glint, .148 + .14 * h.y, lid);
        colour *= mix(1., .26, appear * (1. - close));
    }
    vec3 shade = mix(vec3(.393, .529, .714), vec3(.786, .566, .333), .58 * uLight.x);
    return colour + shade * silver * appear * grain * (1. - .65 * uLight.y);
}
