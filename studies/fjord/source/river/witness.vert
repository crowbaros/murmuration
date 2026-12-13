layout(location = 0) in vec4 aLocation;
layout(location = 1) in vec4 aNormal;
layout(location = 2) in vec2 aBarb;
layout(location = 3) in vec4 aBend;
layout(location = 4) in vec4 aSpread;
layout(location = 5) in vec2 aLight;
uniform vec4 uJoints[22];
out vec2 exposure;
uniform vec4 uFlex[7];
uniform vec4 uCentre;
uniform vec4 uPassing;
uniform vec4 uBody;
out vec3 plumeNormal;
out vec3 toLens;
out vec2 signal;
out vec3 vane;
out float dorsal;
out vec3 localPosition;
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
void main() {
    int tag = int(aLocation.w);
    int region = tag / 1024;
    int flight = (tag / 32) % 32 - 1;
    kind = tag % 32;
    vec3 p = aLocation.xyz / 28000.;
    int from = 0, to = 0;
    float weight = 0.;
    if (region < 2) {
        to = 1;
        weight = region == 1 ? 1. : smoothstep(.158, .255, p.x);
    } else if (region == 2) {
        from = 2;
        to = 2;
        p += (aBend.xyz * flexAt(0) + aSpread.xyz * flexAt(1)) * .001;
    } else {
        int start = region == 3 ? 3 : 7;
        int channel = region == 3 ? 2 : 14;
        float u = abs(p.y);
        if (u < .175) {
            to = start;
            weight = smoothstep(.026, .136, u);
        } else if (u < .387) {
            from = start;
            to = start + 1;
            weight = smoothstep(.175, .349, u);
        } else if (u < .635) {
            from = start + 1;
            to = start + 2;
            weight = smoothstep(.387, .571, u);
        } else {
            from = start + 2;
            to = start + 3;
            weight = smoothstep(.635, .899, u);
        }
        if (flight >= 0) {
            float curl = flight < 10 ? flexAt(channel + 2 + flight) : flexAt(channel + 1);
            p += (aBend.xyz * curl + aSpread.xyz * flexAt(channel)) * .001;
            if (flight >= 10) {
                float row = float(flight - 10);
                float vaneAngle = .103 + .026 * smoothstep(4., 7., row);
                float ridge = .00062 * (6. - row) - .00166 * max(0., row - 10.);
                float overlap = ridge - sign(p.y) * vaneAngle * aBarb.y / 16384.;
                p.z += overlap * smoothstep(.193, .621, aBend.w / 127.);
            } else {
                float tip = smoothstep(.182, 1., aBend.w / 127.);
                float seam = 1. - smoothstep(.0, 3.6, float(flight));
                p.y += sign(p.y) * .061 * seam * tip;
                p.z -= .034 * seam * tip;
            }
        }
    }
    vec4 a = uJoints[2 * from], b = uJoints[2 * to];
    float orientation = dot(a, b) < 0. ? -1. : 1.;
    vec4 real = mix(a, b * orientation, weight);
    vec4 dual = mix(uJoints[2 * from + 1], orientation * uJoints[2 * to + 1], weight);
    float factor = inversesqrt(dot(real, real));
    real *= factor;
    dual *= factor;
    dual -= dot(real, dual) * real;
    vec3 position = shift(real, dual) + spin(real, p);
    vec3 world = uCentre.xyz + spin(uBody, position) * uCentre.w;
    if (uPassing.x > 3.5) world.z = -world.z - 2. * uTravel.z;
    plumeNormal = spin(uBody, spin(real, aNormal.xyz / 127.));
    toLens = eye - world;
    dorsal = dot(normalize(toLens), spin(uBody, spin(real, vec3(0., 0., 1.))));
    exposure = aLight / 63.;
    signal = aBarb / 16384.;
    vane = vec3(aBend.w, aSpread.w, aNormal.w) / 127.;
    localPosition = p;
    vec2 xy = cameraAt(project(world)) * 2. - 1.;
    gl_Position = vec4(xy * world.y, world.y * .997 - 4., world.y);
}
