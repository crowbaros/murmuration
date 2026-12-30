uniform sampler3D uWeather;
#include "clouds.glsl"
out vec4 result;

vec2 samplerAt(vec3 p) {
    return textureLod(uWeather, p, 0.).rg;
}

float depthInBank(float z, vec2 cloud, float moisture, float bulk) {
    float base = .08 + .071 * cloud.y;
    float upper = .367 + .621 * bulk;
    float deck = (z - base) / .146;
    float crown = (upper - z) / .46;
    float edge = .182 * sat(min(deck, crown));
    float outside = .093 * min(.0, min(deck, crown));
    return moisture + dot(cloud, vec2(.276, .111)) - .347 + edge + outside;
}

float lightAt(vec3 p, float z, vec3 dir, float moisture, float bulk) {
    vec3 q = p + dir * .031;
    vec2 d = samplerAt(q);
    vec2 a = samplerAt(q * 2. + vec3(.086, .038, .27));
    float tail = depthInBank(z + .213 * dir.z, d, moisture + .072 * (a.x - .5), bulk);
    vec2 b = samplerAt(p + .097 * dir);
    float high = depthInBank(z + .668 * dir.z, b, moisture, bulk);
    float shadow = 1.73 * smoothstep(-.035, .104, tail) + 2.37 * smoothstep(-.026, .123, high);
    return .894 * exp(-shadow) + .106 * exp(-shadow * .211);
}

void main() {
    vec2 p = windowAt(uBankView.xy + gl_FragCoord.xy * uBankView.z);
    float altitude = horizon - p.y;
    if (altitude < .082) {
        result = vec4(0.);
        return;
    }
    vec2 eyeRay = vec2(p.x, lens) / max(.141, altitude);
    float lengthRay = length(eyeRay);
    vec2 location = uTravel.xy * .000113;
    float rise = .001 * uTravel.z;
    vec2 ground = eyeRay * (.682 - rise);
    vec2 deck = lowCloud(uTravel.xy + eyeRay * (cloudHeight - eye.z - uTravel.z), .0);
    vec2 profile = vec2(.181, .089);
    vec3 origin = vec3(location + ground * profile, .417) + uAnvil.xyz;
    vec3 delta = vec3(eyeRay * .174 * profile, .149);
    vec3 sun = normalize(vec3(mix(uSun.x, uMoon.x, uBeam.w) / lens, 1., uBeam.y * 4.41));
    vec3 base = origin + .39 * delta;
    vec2 large = samplerAt(base);
    vec2 weather = samplerAt(vec3(ground * profile * .227, .4) + uFront.xyz);
    float turbulence = dot(weather, vec2(.699, .301));
    float water = .196 * (uSun.w - .476) + .123 * (turbulence - .57);
    float moon = ellipse((p - uMoon.xy) / vec2(.139, .107)) * uMoon.z;
    float dawn = ellipse((p - vec2(-.122, .59)) / vec2(.332, .097));
    float opening = .116 * moon + .077 * dawn;
    float bulk = sat(.61 * large.r + .47 * turbulence + .31 * (deck.x - .5));
    float moisture = water + .171 * (bulk - .478) - opening + .072 * (deck.x - .5);
    float density = .442 * pow(lengthRay * .231, .71);
    vec2 q0 = vec2(p.x - .03 * p.y, p.y + .037 * p.x) * vec2(.36, .511);
    vec3 largeFlow = vec3(q0, .42) + uAnvil.xyz;
    vec2 swirl = samplerAt(largeFlow * 2.);
    vec2 twist = samplerAt(largeFlow * 4. + vec3((swirl - .5) * .103, .25));
    vec2 strand = samplerAt(largeFlow * 8. + vec3((twist - .5) * .079, .109));
    vec2 shear = .028 * (swirl - .5) + .022 * (twist - .5) + .017 * (strand - .5);
    float ragged = .053 * (twist.y - .5) + .056 * (strand.x - .5);
    vec4 integral = vec4(0.);
    const int steps = 23;
    for (int i = 0; i < steps; i++) {
        float z = (float(i) + .5) / float(steps);
        vec3 q = origin + z * delta;
        // Faster air at the base draws a lobe out from its parent cloud.
        // The top builds up and erodes on the slower clock above it.
        q.xy += shear + vec2(.079 * deck.y, .029 * (deck.x - .5)) * (1. - z);
        q.z += .023 * deck.y * z;
        vec2 bank = samplerAt(q);
        float layer = depthInBank(z, bank, moisture, bulk);
        if (layer < -.168) continue;
        vec2 high = samplerAt(q * 2. + vec3(.086, .038, .27));
        vec2 tuft = samplerAt(q * 5. + vec3(.059 * (high - .5), .381));
        vec2 lint = samplerAt(q * 11. + vec3(.069 * (tuft - .5), .268));
        float curl = dot(high - .5, vec2(.112, .079)) + dot(tuft - .5, vec2(.089, .047));
        curl += .049 * (lint.y - .5) + ragged;
        float f = smoothstep(-.039, .102, layer + curl);
        if (f <= .001) continue;
        float light = lightAt(q, z, sun, moisture, bulk);
        float ahead = density * f;
        float opacity = 1. - exp(-ahead);
        float remaining = 1. - integral.a;
        integral += vec4(light, z, f, 1.) * (remaining * opacity);
        if (integral.a > .998) break;
    }
    result = integral;
}
