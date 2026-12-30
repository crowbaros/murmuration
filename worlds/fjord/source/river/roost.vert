layout(location = 0) in vec4 aLocation;
layout(location = 1) in vec4 aNormal;
layout(location = 2) in vec2 aBarb;
layout(location = 3) in vec4 aBend;
layout(location = 4) in vec4 aSpread;
layout(location = 5) in vec2 aLight;
layout(location = 6) in vec3 aLift;
layout(location = 7) in vec4 aPlane;
centroid out vec2 exposure;
uniform vec4 uCentre;
uniform vec4 uBody;
uniform vec4 uHead;
uniform vec4 uBreath;
uniform vec4 uPoise;
uniform vec4 uReach;
uniform vec4 uHeading;
uniform vec4 uVigil;
uniform vec4 uGroom;
uniform vec4 uDrive;
uniform vec4 uDeparture;
uniform vec3 uLookout;
uniform vec3 uLookLens;
uniform vec4 uLookBody;
uniform vec4 uLookHead;
uniform vec4 uLookFan;
uniform vec4 uLookNear;
uniform vec4 uLookFar;
uniform vec4 uLookLift;
centroid out vec3 plumeNormal;
centroid out vec3 toLens;
centroid out vec2 signal;
centroid out vec3 vane;
centroid out float dorsal;
centroid out vec3 localPosition;
flat out int kind;

vec3 spin(vec4 q, vec3 p) {
    return p + 2. * cross(q.xyz, cross(q.xyz, p) + q.w * p);
}
vec2 tilt(vec2 p, float theta) {
    float c = cos(theta), s = sin(theta);
    return mat2(c, s, -s, c) * p;
}

void lowerBrow(inout vec3 p, inout vec3 n) {
    float x = p.x * 54.5 - 11.402;
    float z = p.z * 54.5 - 32.867 + .16 * x - .451;
    if (abs(x) >= 4. || abs(z) >= 3.) return;
    vec2 offset = vec2((x - .31) / .915, z / .435);
    float drop = .139 * ellipse(offset);
    p.z -= drop / 54.5;
    float dz = 2. * drop * offset.y / .435;
    float dx = 2. * drop * offset.x / .915 + .16 * dz;
    n.z /= 1. + dz;
    n.x -= dx * n.z;
    n = normalize(n);
}

// Compact vertical displacement and its gradient in the resting bird's
// coordinates. Both vanish at the boundary, including under the tail.
vec4 contourLift(vec3 p, vec3 radius, float amount) {
    vec3 d = p / radius;
    float t = max(.0, 1. - dot(d, d));
    return amount * t * vec4(-4. * d / radius, t);
}
void tuckBelly(inout vec3 p, inout vec3 n) {
    if (p.z >= .31 || p.x > .202) return;
    vec4 lift = contourLift(p - vec3(-.005, .0, .095), vec3(.195, .182, .208), .028);
    if (lift.w == .0) return;
    // Leave the tips of the flank feathers overlapping the two offset shanks.
    if (kind == 1 || kind == 3) {
        vec3 joint = p.y < .0 ? vec3(-.032, -.055, .115) : vec3(-.069, .055, .127);
        float tip = sat(aBend.w / 127.);
        lift -= contourLift(p - joint, vec3(.045, .032, .059), .023 * tip);
    }
    p.z += lift.w;
    n = normalize(n - lift.xyz * (n.z / (1. + lift.z)));
}

void applyPortrait(int region, float weight, vec3 rest, vec3 normal, inout vec3 p, inout vec3 n) {
    vec3 posed = rest;
    vec3 surface = normal;
    if (region == 0) {
        float neck = aBend.x / 127.;
        vec3 hinge = vec3(.107, .0, .47);
        vec3 rise = vec3(uLookBody.z, .0, uLookBody.w);
        posed = mix(rest, hinge + spin(uLookHead, rest - hinge) + rise, neck);
        surface = mix(normal, spin(uLookHead, normal), neck);
    } else if (region == 2) {
        vec3 hinge = vec3(-.111, .0, .169);
        posed = hinge + spin(uLookFan, rest - hinge);
        surface = spin(uLookFan, normal);
    } else if (region == 3) {
        vec3 hinge = vec3(.086, rest.y < .0 ? -.08 : .08, .387);
        vec4 fold = rest.y < .0 ? uLookNear : uLookFar;
        posed = hinge + spin(fold, rest - hinge);
        posed.yz += rest.y < .0 ? uLookLift.xy : uLookLift.zw;
        surface = spin(fold, normal);
    }
    vec2 pivot = vec2(.012, .052);
    posed.xz = tilt(posed.xz - pivot, -uLookBody.x) + pivot;
    posed.z += uLookBody.y;
    surface.xz = tilt(surface.xz, -uLookBody.x);
    p = mix(p, mix(rest, posed, weight), uLookout.y);
    n = mix(n, mix(normal, surface, weight), uLookout.y);
}

void main() {
    int tag = int(aLocation.w);
    int region = tag / 1024;
    kind = tag % 32;
    vec3 p = aLocation.xyz / 28000.;
    vec3 n = aNormal.xyz / 127.;
    if (region == 0 && uLookout.x > .5) lowerBrow(p, n);
    vec2 skirt = vec2(.0);
    float extension = 0.;
    if (region == 5) {
        vec2 span = vec2(.95846, .65);
        vec2 reach = (p.xy + vec2(.15231, .06539)) / span;
        vec2 bevel = clamp((abs(reach) - .674) / .326, .0, 1.);
        vec2 fall = bevel * bevel * bevel;
        float depth = uLookout.z > .0 ? 3.42 : max(3.42, 1.68 * uWorld.w / uWorld.z);
        float side = fall.x + fall.y - fall.x * fall.y;
        float slope = depth * side;
        extension = max(0., uLookout.z - depth) * side;
        vec2 gradient = (3. * depth / .326) * sign(reach) * bevel * bevel / span;
        n.xy += n.z * gradient * (1. - fall.yx);
        skirt = .317 * (slope + extension) * reach;
        p.z -= slope;
        float adjust = .069 * sin(5.41 * p.y) + .053 * p.y;
        float shelf = slope + adjust;
        float ridge = smoothstep(.319, .447, shelf) + .55 * smoothstep(.89, 1.13, shelf);
        float crack = 4.91 * slope + 3.6 * p.y;
        float drift = .299 * reach.x - .097;
        float flake = slope * drift + .048 * (sin(crack) - sin(3.6 * p.y));
        p.x += flake + .177 * reach.x * ridge;
        n.x /= 1. + (slope * .299 + .177 * ridge) / span.x;
        n.z += n.x * (drift + .236 * cos(crack));
        n = normalize(n);
    }
    localPosition = p;
    if (region == 0) tuckBelly(p, n);
    vec3 original = p;
    vec3 originalNormal = n;
    float weight = aBend.y / 127.;
    float head = aBend.x / 127.;
    vec3 articulation = vec3(.107, .0, .47);
    if (region == 0) {
        if (kind <= 3) {
            float turn = smoothstep(.119, .512, abs(uHead.z)) * (1. - uGroom.x);
            float collar = p.z + .137 * (p.x - .107);
            float swivel = smoothstep(.315, .561, collar);
            head = mix(head, swivel, turn);
        }
        if (kind == 3) {
            float tuck =
                uGroom.x * head * smoothstep(.327, .515, p.z) * smoothstep(-.04, .064, -p.y);
            p.xy -= tuck * vec2(.296, .58) * (p.xy - vec2(.129, 0.));
        }
        vec4 neck = normalize(mix(vec4(.0, .0, .0, 1.), uHead, head));
        n = spin(neck, n);
        p = articulation + spin(neck, p - articulation);
        p.z += uPoise.w * head;
        p.y -= .018 * uGroom.x * head;
        p.x -= .021 * uGroom.x * head;
        float barb = sat(aBend.w / 127.);
        float flutter = sin(48. * p.z + 17. * p.x + uBreath.z) * smoothstep(.09, .33, p.z);
        float pulse = uBreath.x * (1. - head) * weight;
        p += (.003 + .0032 * barb) * uGroom.w * (1. - head) * normalize(vec3(p.xy, p.z - .302));
        float ripple = kind <= 4 ? uBreath.y * barb * barb * flutter * (1. - head) : .0;
        p += (ripple + .0021 * pulse) * normalize(vec3(1., sign(p.y), -.24));
    } else if (region == 2) {
        vec2 root = vec2(-.111, .169);
        float rudder = uPoise.y - .372;
        p.xz = tilt(p.xz - root, rudder) + root;
        n.xz = tilt(n.xz, rudder);
        p.y += (root.x - p.x) * uPoise.z;
    } else if (region == 3) {
        float span = sign(p.y);
        float handover = smoothstep(.015, .129, abs(p.y));
        float lift = (span < 0. ? uGroom.y : .0) * handover;
        float press = (span < 0. ? uGroom.z : .0) * handover;
        float freeEdge = uGroom.w * handover;
        p.y += span * (lift * .017 + .009 * freeEdge);
        float raise = .037 * lift + .011 * freeEdge - .017 * press;
        p.xz = tilt(p.xz - vec2(.086, .387), -raise) + vec2(.086, .387);
        n.xz = tilt(n.xz, -raise);
        p.y += span * (.0012 * uBreath.x + .0021 * uPoise.y);
        p.z += uPoise.y * (p.x - .127) * -.39;
    }
    if (region != 5) {
        vec2 pivot = vec2(.012, .052);
        p.xz = tilt(p.xz - pivot, uPoise.x * weight) + pivot;
        n.xz = tilt(n.xz, uPoise.x * weight);
        p.z += uBreath.w * weight;
    }
    vec3 back = vec3(0., 0., 1.);
    if (region != 5 && (uReach.x > 0. || uReach.y > 0.)) {
        float deploy = uReach.x;
        float stretch = uReach.y;
        float retract = uReach.z;
        vec3 centre = vec3(-.016, 0., .308);
        vec3 dest = aLift / 28000.;
        vec3 normal = aPlane.xyz / 127.;
        if (region == 3) {
            float sign_ = sign(dest.y);
            float arm = abs(dest.y);
            float root = .057;
            float elbow = .255;
            float wrist = .47;
            float hinge = smoothstep(.16, .38, arm);
            float drive = mix(uDrive.x, uDrive.y, hinge);
            float outer = max(0., arm - wrist);
            float span = smoothstep(wrist, 1.02, arm);
            float tip = uDrive.y - .133 + span * uDrive.z;
            float lift = smoothstep(.014, .128, arm);
            float angle = lift * mix(drive, tip, smoothstep(.426, .83, arm));
            float fore = clamp(arm - root, 0., elbow - root);
            float middle = clamp(arm - elbow, 0., wrist - elbow);
            vec2 sweep = vec2(min(root, arm), 0.);
            sweep += tilt(vec2(fore, 0.), uDrive.x);
            sweep += tilt(vec2(middle, 0.), uDrive.y);
            sweep += tilt(vec2(outer, 0.), mix(uDrive.y - .13, tip, .61));
            sweep += tilt(vec2(0., dest.z - .024), angle);
            dest.yz = vec2(sign_ * sweep.x, .024 + sweep.y);
            dest.x -= outer * uDrive.w;
            normal.yz = tilt(normal.yz, sign_ * angle);
            back.yz = tilt(back.yz, sign_ * angle);
            float lag = (.53 - span) * .148 * deploy * (1. - deploy);
            float open = sat(deploy + lag);
            float lever = 4. * open * (1. - open);
            float swing = lever * smoothstep(.076, .534, arm);
            float reach = max(0., abs(p.y) - .061) * .19;
            p = mix(p - centre, dest, open);
            p.y += sign_ * swing * (.165 + reach);
            p.z += swing * (.057 + .136 * span);
            p.x -= swing * (.046 + .017 * span);
            n = mix(n, normal * (dot(normal, n) < 0. ? -1. : 1.), open);
        } else {
            float align = region == 4 ? retract : stretch;
            if (region == 0 && uVigil.y > 0.) {
                vec4 turn = normalize(mix(vec4(.0, .0, .0, 1.), uHead, head * uVigil.y));
                vec3 at = vec3(.169, 0., .069);
                dest = at + spin(turn, dest - at);
                normal = spin(turn, normal);
            }
            if (region == 2) {
                float rudder = uPoise.y * (1. - stretch) + .121 * stretch - .052 * uVigil.y;
                dest.xz = tilt(dest.xz - vec2(-.13, 0.), rudder) + vec2(-.13, 0.);
                normal.xz = tilt(normal.xz, rudder);
                dest.y *= 1. + .167 * stretch + .472 * uVigil.y;
            }
            vec3 v = p - centre;
            if (region == 4) {
                if (uVigil.w > .0) {
                    vec2 ankle = vec2(p.y < .0 ? -.06 : -.108, .18) - centre.xz;
                    v.xz = ankle + tilt(v.xz - ankle, -uVigil.w);
                    n.xz = tilt(n.xz, -uVigil.w);
                } else {
                    v.x += (.073 * retract + .051 * uVigil.z) * (1. - weight);
                    v.z -= .092 * sin(pi * retract) * (1. - weight);
                }
            }
            p = mix(v, dest, align);
            n = mix(n, normal * (dot(normal, n) < 0. ? -1. : 1.), align);
        }
        p = centre + spin(uHeading, p) + uDeparture.xyz;
        if (region == 4) p = mix(original, p, max(weight, uReach.w));
        n = spin(uHeading, n);
        back = spin(uHeading, back);
    }
    if (uLookout.y > .0 && region != 5)
        applyPortrait(region, weight, original, originalNormal, p, n);
    vec3 world = uCentre.xyz + spin(uBody, p) * uCentre.w;
    world.z -= extension * uCentre.w;
    plumeNormal = spin(uBody, n);
    toLens = eye - world;
    dorsal = mix(1., dot(normalize(toLens), spin(uBody, back)), uReach.x);
    exposure = mix(aLight / 63., vec2(.7995), region == 3 ? uReach.x * .81 : .0);
    signal = aBarb / 16384. + skirt;
    vane = vec3(aBend.w, aSpread.w, aNormal.w) / 127.;
    vec2 screen = uLookLens.z > .0
        ? uLookLens.xy + vec2(world.x, eye.z - world.z) * (uLookLens.z / max(.005, world.y))
        : project(world);
    vec2 xy = raster(screen) * 2. - 1.;
    gl_Position = vec4(xy * world.y, world.y * .997 - .44, world.y);
}
