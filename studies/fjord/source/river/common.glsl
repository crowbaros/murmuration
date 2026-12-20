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
vec4 headland(vec2 p, float mirrored, float lod) {
    vec2 q = plane(p, capeDepth, mirrored);
    vec2 st = vec2(1., .5) + (q - vec2(.0, .36)) * 2160. / vec2(4608., 2592.);
    if (any(greaterThan(abs(st - .5), vec2(.5)))) return vec4(0.);
    return textureLod(uCape, st, lod) * (1. - uFalls.w * smoothstep(273., 279., 1813. + uFalls.y));
}
vec4 lowerRidges(vec2 p, float mirrored, float lod) {
    vec2 q = plane(p, spurDepth(p), mirrored);
    vec2 st = .5 + (q - vec2(.0, .54)) * 1392. / vec2(8064., 1008.);
    if (any(greaterThan(abs(st - .5), vec2(.5)))) return vec4(0.);
    return textureLod(uSpur, st, max(0., lod - .624)) *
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
    float lod = max(0., log2(max(1., footprint * 1.1)));
    vec3 a = textureLod(uGust, xy / 48. + uLightSwell.xy, lod).rgb - .5;
    vec3 b = textureLod(uGust, xy / 24. + uLightSwell.zw, lod + .85).rgb - .5;
    vec3 c = textureLod(uGust, xy / 9. + uShortSwell.xy, lod + 1.94).rgb - .5;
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
vec3 tideAt(vec2 m) {
    const vec3 x = vec3(.878, -1.79, .596);
    const vec3 y = vec3(3.121, 2.43, 8.871);
    vec3 wave = m.x * x + m.y * y + uShallows.y * vec3(106., 82., 144.);
    vec3 energy = vec3(.0063, .0047, .00152) * (.617 + .916 * uAir.w);
    vec3 d = energy * cos(wave);
    return vec3(-dot(x, d), -dot(y, d), dot(energy, sin(wave)));
}
float waterline(vec2 m) {
    return uShallows.w + tideAt(m).z;
}
