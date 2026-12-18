layout(location = 0) in vec4 aLocation;
layout(location = 1) in vec4 aNormal;
layout(location = 2) in vec2 aBarb;
layout(location = 3) in vec4 aBend;
layout(location = 4) in vec4 aSpread;
layout(location = 5) in vec2 aLight;
uniform vec4 uJoints[22];
centroid out vec2 exposure;
uniform vec4 uFlex[7];
uniform vec4 uCentre;
uniform vec4 uPassing;
uniform vec4 uBody;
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
float flexAt(int id) {
    return uFlex[id / 4][id % 4];
}
vec3 shift(vec4 r, vec4 d) {
    return 2. * (r.w * d.xyz - d.w * r.xyz + cross(r.xyz, d.xyz));
}
vec3 baseOf(int flight, float side) {
    if (flight < 10) {
        float f = float(flight) / 9.;
        return vec3(.032 + .096 * f, side * (.455 + .061 * f), .022 + .007 * f);
    }
    float f = float(flight - 10) / 12.;
    return vec3(.055 + .021 * f, side * (.034 + .389 * f), .011);
}
void wing(int region, vec3 p, out vec4 real, out vec4 dual) {
    int i = region == 3 ? 6 : 14;
    float trail = smoothstep(.02, .32, -p.x);
    vec4 lo = mix(vec4(.026, .175, .387, .635), vec4(-.02, .025, .152, .451), trail);
    vec4 hi = mix(vec4(.136, .349, .571, .899), vec4(.157, .48, .943, 1.104), trail);
    vec4 reach = smoothstep(lo, hi, vec4(abs(p.y)));
    vec4 weights = reach - vec4(reach.yzw, 0.);
    real = (1. - reach.x) * uJoints[0] +
           mat4(uJoints[i], uJoints[i + 2], uJoints[i + 4], uJoints[i + 6]) * weights;
    dual = mat4(uJoints[i + 1], uJoints[i + 3], uJoints[i + 5], uJoints[i + 7]) * weights;
}
vec3 deform(inout vec4 real, vec4 dual, vec3 p) {
    float factor = inversesqrt(dot(real, real));
    real *= factor;
    dual *= factor;
    dual -= dot(real, dual) * real;
    return shift(real, dual) + spin(real, p);
}

void main() {
    int tag = int(aLocation.w);
    int region = tag / 1024;
    int flight = (tag / 32) % 32 - 1;
    kind = tag % 32;
    vec3 p = aLocation.xyz / 28000.;
    vec3 normal = aNormal.xyz / 127.;
    vec4 real, dual;
    if (region < 2) {
        float weight = region == 1 ? 1. : smoothstep(.158, .255, p.x);
        real = mix(uJoints[0], uJoints[2], weight);
        dual = mix(uJoints[1], uJoints[3], weight);
    } else if (region == 2) {
        real = uJoints[4];
        dual = uJoints[5];
        if (flight >= 0) {
            float latitude = (float(flight) - 5.5) / 5.5;
            vec2 root = vec2(-.135, .032 * latitude);
            float angle = -.253 * latitude * flexAt(0);
            mat2 swing = mat2(cos(angle), sin(angle), -sin(angle), cos(angle));
            p.xy = root + swing * (p.xy - root);
            p.z += aBend.z * flexAt(0) * .001;
            normal.xy = swing * normal.xy;
            p += aSpread.xyz * flexAt(1) * .001;
        }
    } else {
        int channel = region == 3 ? 2 : 14;
        wing(region, p, real, dual);
        if (flight >= 0) {
            float spread = flight < 10 ? smoothstep(-.5, 3.9, float(flight)) : 0.;
            float curl = flexAt(channel + 1);
            if (flight < 10) {
                curl = mix(curl, flexAt(channel + 2 + flight), spread);
                curl *= 1. - .52 * smoothstep(6., 9., float(flight));
            }
            p += (aBend.xyz * curl + aSpread.xyz * spread * flexAt(channel)) * .001;
            if (flight >= 10) {
                float row = float(flight - 10);
                float vaneAngle = .027 + .034 * smoothstep(4., 7., row);
                float ridge = .00062 * (6. - row) - .00166 * max(0., row - 10.);
                float overlap = ridge - sign(p.y) * vaneAngle * aBarb.y / 16384.;
                p.z += overlap * smoothstep(.193, .621, aBend.w / 127.);
            } else {
                float tip = smoothstep(.182, 1., aBend.w / 127.);
                float seam = 1. - smoothstep(.0, 3.6, float(flight));
                p.y += sign(p.y) * .012 * seam * tip;
                float finger = smoothstep(1.7, 5., float(flight));
                float vaneTwist = (.257 + .038 * curl + .021 * sin(float(flight) * 2.17)) * finger *
                                  smoothstep(.29, .67, aBend.w / 127.);
                float crossbar = sign(p.y) * aBarb.y / 16384.;
                float slope = (.105 - vaneTwist) * smoothstep(.19, .59, aBend.w / 127.);
                p.z += slope * crossbar + .010 * seam * smoothstep(.19, .59, aBend.w / 127.);
                normal.x += slope * (1. + .65 * finger) * normal.z;
            }
        }
    }
    vec3 position = deform(real, dual, p);
    if (region >= 3 && flight >= 0) {
        vec3 pin = baseOf(flight, sign(p.y));
        vec4 spinAtPin, offset;
        wing(region, pin, spinAtPin, offset);
        vec3 root = deform(spinAtPin, offset, pin);
        vec3 chord = position - root;
        float radius = length(aLocation.xyz / 28000. - pin);
        radius *= 1. - .25 * (1. - abs(dot(spinAtPin, real)));
        float tension = .905 * smoothstep(.046, .209, radius);
        position += tension * (radius / max(.001, length(chord)) - 1.) * chord;
    }
    vec3 world = uCentre.xyz + spin(uBody, position) * uCentre.w;
    if (uPassing.x > 3.5) world.z = -world.z - 2. * uTravel.z;
    normal *= inversesqrt(max(1.e-8, dot(normal, normal)));
    plumeNormal = spin(uBody, spin(real, normal));
    toLens = eye - world;
    dorsal = dot(normalize(toLens), spin(uBody, spin(real, vec3(0., 0., 1.))));
    exposure = aLight / 63.;
    signal = aBarb / 16384.;
    vane = vec3(aBend.w, aSpread.w, aNormal.w) / 127.;
    localPosition = p;
    vec2 xy = raster(project(world)) * 2. - 1.;
    gl_Position = vec4(xy * world.y, world.y * .997 - 4., world.y);
}
