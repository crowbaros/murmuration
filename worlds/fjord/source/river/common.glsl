#version 300 es
precision highp float;
precision highp int;
precision highp sampler3D;
uniform vec4 uView;
uniform vec4 uWorld;
uniform vec4 uFilm;
uniform vec2 uPixels;
uniform vec2 uFocus;
uniform vec4 uLight;
uniform vec4 uMoon;
uniform vec4 uOrbit;
uniform vec4 uLunarLight;
uniform vec4 uPole;
uniform vec4 uSolarDisc;
uniform vec4 uAir;
uniform vec4 uGustFront;
uniform vec4 uVeil;
uniform vec4 uDrift;
uniform vec4 uComfort;
uniform vec4 uCoast;
uniform vec4 uSun;
uniform vec4 uBank;
uniform vec4 uFront;
uniform vec4 uBeam;
uniform vec4 uScatter;
uniform vec4 uAnvil;
uniform vec4 uBankView;
uniform vec4 uInversion;
uniform vec4 uShaft;
uniform float uStill;
uniform sampler2D uShelter;
uniform sampler2D uCape;
uniform sampler2D uSpur;
uniform vec4 uTravel;
uniform vec4 uBrush;
uniform vec3 uWaterFocus;
uniform vec4 uFalls;
uniform vec4 uTorrent;
uniform vec4 uSummit;
uniform vec4 uMountain;
uniform vec4 uThermal;
uniform sampler2D uPeaks;
uniform sampler2D uShelf;
uniform vec4 uStrait;
uniform vec4 uReachMist;
const float pi = 3.14159265359;
const float turn = 6.28318530718;
const float horizon = .786;
const float lens = 2.85;
const vec3 eye = vec3(0., 0., 5.3);
float sat(float x) {
    return clamp(x, 0., 1.);
}
float square(float x) {
    return x * x;
}
float bell(float x) {
    return exp(-x * x);
}
float ellipse(vec2 p) {
    return exp(-dot(p, p));
}
float rand(vec2 p) {
    vec3 a = fract(vec3(p.xyx) * vec3(.1031, .103, .0973));
    a += dot(a, a.yzx + 33.33);
    return fract((a.x + a.y) * a.z);
}
vec2 windowAt(vec2 pixel) {
    vec2 st = (pixel + uFilm.xy) / uFilm.zw;
    return uWorld.xy + (st - .5) * uWorld.zw * vec2(1., -1.);
}
vec2 pixelAt(vec2 p) {
    return (.5 + (p - uWorld.xy) / uWorld.zw * vec2(1., -1.)) * uFilm.zw;
}
vec2 cameraAt(vec2 p) {
    return (pixelAt(p) - uFilm.xy) / uPixels;
}
vec2 raster(vec2 p) {
    vec2 globalPixel = roundEven(pixelAt(p) * 256.) / 256.;
    return (globalPixel - uFilm.xy) / uPixels;
}
vec2 project(vec3 a) {
    return vec2(a.x, eye.z - a.z) * (lens / max(.005, a.y)) + vec2(0., horizon);
}
vec2 coast(vec2 p) {
    vec2 at = vec2(p.x * 2160. + 6144., (p.y - .5) * 2160. + 1224.);
    if (at.x >= 6144.) at += vec2(-6144., 2512.);
    return (at + 32.) / vec2(6208., 5024.);
}
float pitch() {
    return log2(max(1., 2160. * (uView.w / uPixels.y)));
}
float depthAt(float mark) {
    return 64. * exp2(mark * 8.);
}
const float capeDepth = 277.;
float spurDepth(vec2 p) {
    return mix(mix(1640., 1100., smoothstep(1.06, 1.32, p.x)), 2026., uFalls.w);
}
vec3 parallax(float depth) {
    return uTravel.xyz * max(0., 1. - depth / 2890.);
}
vec2 plane(vec2 p, float depth, float mirrored) {
    vec3 offset = parallax(depth);
    if (uFalls.w > .0) {
        vec3 shift = uFalls.xyz + vec3(350., 1813., -eye.z);
        offset = mix(offset, shift, uFalls.w);
        offset.y = min(offset.y, depth * .994);
    }
    vec2 centre = vec2(.0, horizon);
    float z = mix(-offset.z, 2. * eye.z + offset.z, mirrored);
    return p + ((p - centre) * (-offset.y) + vec2(offset.x, z) * lens) / depth;
}
vec2 riverPlate(vec2 p) {
    if (uFalls.w <= .0) return p;
    vec2 centre = vec2(0., horizon);
    vec2 offset = p - centre;
    vec2 move = vec2(350. + uFalls.x, eye.z - uFalls.z);
    vec2 plate = p + (lens * move - offset * (1813. + uFalls.y)) / 2101.;
    return mix(p, plate, uFalls.w);
}
float behindRiver(float distance) {
    return uFalls.w * smoothstep(.06, .98, (1813. + uFalls.y) / distance);
}
// The exposed leaders on the Blender headland plate. Each triple gives
// the east coordinate, fixed base and flexible height in metres on the
// cape plane. The support of each bend ends before the next tree.
vec3 nearestStem(float x, vec3 a, vec3 b, vec3 c, vec3 d) {
    if (2. * x < b.x + c.x) return 2. * x < a.x + b.x ? a : b;
    return 2. * x < c.x + d.x ? c : d;
}
vec3 spruceAt(float x) {
    if (x < -139.45)
        return nearestStem(x, vec3(-166.8, 21.1, 8.1), vec3(-160.0, 22.7, 8.1),
                           vec3(-155.6, 28.1, 9.6), vec3(-145.9, 44.0, 10.4));
    if (x < -115.55)
        return nearestStem(x, vec3(-133.0, 50.9, 8.9), vec3(-129.2, 56.4, 8.6),
                           vec3(-124.1, 55.5, 8.4), vec3(-117.6, 61.3, 5.4));
    if (x < -99.10)
        return nearestStem(x, vec3(-113.5, 64.3, 8.6), vec3(-109.5, 65.7, 5.8),
                           vec3(-105.4, 68.8, 8.2), vec3(-102.1, 69.4, 4.3));
    if (x < -77.55)
        return nearestStem(x, vec3(-96.1, 67.9, 7.2), vec3(-89.8, 65.1, 6.2),
                           vec3(-87.2, 63.3, 4.0), vec3(-80.5, 54.5, 8.1));
    if (x < -59.55)
        return nearestStem(x, vec3(-74.6, 49.7, 7.0), vec3(-71.1, 47.6, 3.9),
                           vec3(-65.7, 44.1, 9.4), vec3(-62.1, 41.7, 6.7));
    if (x < -42.45)
        return nearestStem(x, vec3(-57.0, 38.6, 8.4), vec3(-52.0, 36.8, 5.3),
                           vec3(-47.1, 32.8, 9.7), vec3(-43.6, 30.8, 5.7));
    return nearestStem(x, vec3(-41.3, 29.2, 5.7), vec3(-35.9, 24.6, 3.4),
                       vec3(-31.6, 20.7, 5.9), vec3(-26.7, 20.0, 3.4));
}
float leaderBend(vec2 q) {
    vec2 p = vec2(q.x, horizon - q.y) * (capeDepth / lens) + vec2(.0, eye.z);
    if (p.x < -169. || p.x > -25. || p.y < 20. || p.y > 79.) return .0;
    vec3 stem = spruceAt(p.x);
    vec2 crown = (p - stem.xy) / stem.z;
    if (crown.y <= .0 || crown.y > 1.15 || abs(crown.x) >= .18) return .0;
    float taper = 1. - smoothstep(.07, .18, abs(crown.x));
    float weight = square(sat(crown.y)) * taper * (1. - smoothstep(1.01, 1.15, crown.y));
    float front = dot(vec2(stem.x, capeDepth), uGustFront.xy) + uGustFront.z;
    float push = sign(uGustFront.x) * uGustFront.w * bell(front);
    float phase = stem.x * .42 + stem.z * .67;
    float swing = sin(turn * uTorrent.x - .125 * stem.x) +
                  .53 * cos(3. * turn * uTorrent.z + phase + crown.y);
    float tilt = .009 * uCoast.z + .018 * push + (.0026 + .007 * uAir.w) * swing;
    return weight * stem.z * tilt * uComfort.y * (lens / capeDepth);
}
vec4 headland(vec2 p, float mirrored, float lod) {
    vec2 q = plane(p, capeDepth, mirrored);
    q.x -= leaderBend(q);
    vec2 st = vec2(1., .5) + (q - vec2(.0, .36)) * 2160. / vec2(4608., 2592.);
    if (any(greaterThan(abs(st - .5), vec2(.5)))) return vec4(0.);
    return textureLod(uCape, st, lod) * (1. - uFalls.w * smoothstep(273., 279., 1813. + uFalls.y));
}
// The Rain coast lies between the viewer and the lower falls. Open the
// ravine on that same plane so its sides can still hide the river from
// an oblique view. Use the same cut for reflection and bird occlusion.
float gorge(vec2 q, vec4 rock, float lod) {
    if (q.y < .661 || q.y > .821 || abs(q.x - .53) > .113) return .0;
    float h = sat((.797 - q.y) / .094);
    float west = .508 - .032 * h * h - .013 * bell((h - .41) / .164);
    float east = .552 + .026 * h * h - .022 * bell((h - .325) / .19);
    west += .0037 * sin(19. * h) + .0021 * sin(53. * h) + .0011 * cos(96. * h);
    east += .0039 * cos(13. * h) - .0026 * sin(42. * h) + .0016 * cos(127. * h);
    float stone = clamp(.486 * (rock.g - .165 * rock.a), -.006, .006);
    float edge = min(q.x - west, east - q.x) + stone;
    float softness = .003 + min(.024, exp2(lod) / 1392.);
    float band = smoothstep(.661, .69, q.y) * (1. - smoothstep(.799, .821, q.y));
    return band * smoothstep(-softness, softness, edge);
}

vec4 lowerRidges(vec2 p, float mirrored, float lod) {
    vec2 q = plane(p, spurDepth(p), mirrored);
    vec2 st = .5 + (q - vec2(.0, .54)) * 1392. / vec2(8064., 1008.);
    if (any(greaterThan(abs(st - .5), vec2(.5)))) return vec4(0.);
    vec4 rock = textureLod(uSpur, st, max(0., lod - .624));
    return rock * (1. - gorge(q, rock, lod)) *
           (1. - uFalls.w * smoothstep(.933, 1., (1813. + uFalls.y) / spurDepth(p)));
}
float summitDepth(float depth) {
    return sat(1. - log2(1. + depth / 96.) / 7.5);
}
float valleyDepth(float value) {
    return 96. * (exp2((1. - value) * 7.5) - 1.);
}
float cliffDepth(float a) {
    return 375. * (a - .5) - uFalls.y;
}
float ridgeCover(vec3 p) {
    float edge = 1. - smoothstep(102., 204., abs(p.x + 5.));
    float high = 1. - smoothstep(162., 208., p.z + .031 * p.x);
    float low = smoothstep(.0, 2.2, p.z);
    return uFalls.w * edge * high * low;
}
vec2 peaksAt(vec2 p) {
    return .5 + (p - uWorld.xy) / uWorld.zw * vec2(1., -1.);
}
float inFront(vec2 p, float distance) {
    float lod = pitch();
    vec3 mask = textureLod(uShelter, coast(riverPlate(p)), lod).rgb;
    float range = depthAt(mask.b);
    float clear = 1. - mask.r * smoothstep(range - 5., range + 5., distance);
    float middle = spurDepth(p) - uTravel.y;
    if (distance > middle - 5.)
        clear *= 1. - lowerRidges(p, .0, lod).a * smoothstep(middle - 5., middle + 5., distance);
    float near = capeDepth - uTravel.y;
    if (distance > near - 5.)
        clear *= 1. - headland(p, .0, lod).a * smoothstep(near - 5., near + 5., distance);
    if (uFalls.w > 0.) {
        float a = textureLod(uPeaks, peaksAt(p), 0.).a;
        float depth = cliffDepth(a);
        vec3 spot = uFalls.xyz + vec3(p.x / lens, 1., (horizon - p.y) / lens) * depth;
        float cover = a > 0. ? ridgeCover(spot) : 0.;
        clear = mix(clear, 1. - smoothstep(depth - 2., depth + 1., distance), cover);
    }
    if (uSummit.w > .0) {
        vec2 uv = peaksAt(p);
        float range = valleyDepth(textureLod(uPeaks, uv, 0.).a);
        float fog = textureLod(uShelf, uv, 0.).a;
        float gap = uSummit.z - uMountain.x;
        float clouded = smoothstep(uThermal.w - 51., uThermal.w + 16., uSummit.z) *
                        (1. - smoothstep(-53., 31., gap));
        float ahead = (1. - exp(-.0061 * max(.0, distance - 13.))) * clouded;
        float ascent = mix(clear, 1. - smoothstep(range - 24., range + 12., distance), uThermal.z);
        float mist = sat(fog * (.19 * smoothstep(38., 507., distance) + .948 * ahead));
        clear = mix(clear, ascent * (1. - mist), uSummit.w);
    }
    return clear;
}
const vec4 screens = vec4(153., 308., 476., 697.);
const vec2 penumbraSize = vec2(1024., 256.);
vec2 beamAt(vec3 p) {
    return .5 + (p.xz - uBeam.xy * p.y) / (1.875 * penumbraSize);
}
vec3 shoulder(vec3 c) {
    vec3 clip = max(vec3(.0), c - .842);
    return c - clip + .155 * (1. - exp(-clip / .155));
}
vec3 finish(vec3 rgb, vec2 p) {
    float lensEdge = 1. - .104 * square(p.x / 2.87) - .027 * square((p.y - .44) * 1.72);
    return clamp(rgb * lensEdge, vec3(.0), vec3(1.)) * uComfort.x;
}
uniform sampler2D uGust;
uniform vec4 uLightSwell;
uniform vec4 uShortSwell;
vec2 surface(vec2 xy, float footprint) {
    float lod = log2(max(1., footprint * 16.));
    vec3 a = textureLod(uGust, xy / 48. + 4. * uLightSwell.xy, lod).rgb - .5;
    vec3 b = textureLod(uGust, xy / 24. + 5. * uLightSwell.zw, lod + .85).rgb - .5;
    vec3 c = textureLod(uGust, xy / 9. + 4. * uShortSwell.xy, lod + 1.94).rgb - .5;
    return vec2(.37 * a.y + .41 * b.x - .26 * c.y, 1.07 * a.x + .84 * b.y + .61 * c.z) * .091;
}

uniform vec4 uShallows;
const float grid = .0225;
vec2 reefAt(vec2 p) {
    return (vec2(p.x * uShallows.z, p.y - 6.) / grid + vec2(832.5, .5)) / vec2(1664., 896.);
}
float relief(vec3 data) {
    return dot(data.rg, vec2(256., 1.) * 255. / 24576.) - .1875;
}
vec3 tideAt(vec2 m, vec3 span) {
    const vec3 x = vec3(.878, -1.79, .596);
    const vec3 y = vec3(3.121, 2.43, 8.871);
    vec3 wave = m.x * x + m.y * y + uShallows.y * vec3(106., 82., 144.);
    vec3 energy = vec3(.0063, .0047, .00152) * (.617 + .916 * uAir.w);
    vec3 step = x * span.x + y * span.y;
    vec3 side = x * span.z;
    energy *= exp(-.17 * (step * step + side * side));
    vec3 d = energy * cos(wave);
    return vec3(-dot(x, d), -dot(y, d), dot(energy, sin(wave)));
}
vec3 tideAt(vec2 m) {
    return tideAt(m, vec3(.0));
}
float waterline(vec2 m) {
    return uShallows.w + tideAt(m).z;
}
