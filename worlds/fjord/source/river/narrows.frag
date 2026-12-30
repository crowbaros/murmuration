uniform sampler2D uRock;
uniform sampler2D uFronds;
uniform sampler3D uWeather;
uniform float uBelow;
#include "strait.glsl"
in vec3 surfacePoint;
in vec4 biology;
in vec3 towards;
in vec4 ambient;
in vec3 slope;
out vec4 result;

#include "rapids.glsl"
vec3 fault(vec3 p, vec3 blend, float lod) {
    vec3 a = textureLod(uRock, p.yz, lod).rgb;
    vec3 b = textureLod(uRock, p.xz, lod).rgb;
    vec3 c = textureLod(uRock, p.xy, lod).rgb;
    return a * blend.x + b * blend.y + c * blend.z;
}

vec3 slate(vec3 p, vec3 n, vec3 v, float pitch, vec3 light) {
    vec3 q = p * vec3(.171, .161, .137);
    q.x += q.z * .127;
    q.z += q.y * .13;
    vec3 blend = n * n;
    blend *= blend;
    blend /= dot(blend, vec3(1.));
    float lod = log2(max(.1, pitch * 319.)) + .76 * (1. - abs(dot(n, v)));
    vec3 blocks = fault(q, blend, lod);
    vec3 sheets = fault(q * 2.41 + .239, blend, lod + 1.26);
    vec3 grit = fault(q * 7.27 - .213, blend, lod + 2.86);
    vec3 native = blocks * .37 + sheets * .39 + grit * .24;
    float igneous = biology.x;
    float broken = dot(vec3(blocks.g, sheets.g, grit.r) - .27, vec3(.63, .71, .423));
    vec3 axis = abs(n.z) < .87 ? vec3(.0, .0, 1.) : vec3(1., .0, .0);
    vec3 tangent = normalize(cross(axis, n));
    vec3 across = cross(n, tangent);
    float delta = max(pitch * .67, .0014) * .383;
    float du = fault(q * 2.41 + .239 + tangent * delta, blend, lod + 1.26).g;
    float dv = fault(q * 2.41 + .239 + across * delta, blend, lod + 1.26).g;
    vec3 local = (sheets.g - du) * tangent + (sheets.g - dv) * across;
    vec3 worn = normalize(n + local * 4.06 + 1.47 * (vec3(grit.g, blocks.g, sheets.b) - .259));
    float open = ambient.r;
    float side = sat(.5 + .633 * uBeam.x * uStrait.w);
    vec3 access = mix(vec3(1., .0, .0), vec3(.0, .0, 1.), side);
    access = mix(access, vec3(.0, 1., .0), 1. - abs(2. * side - 1.));
    float direct = dot(ambient.gba, access);
    vec3 sun = normalize(vec3(uBeam.x, 1., uBeam.y));
    float incidence = sat(dot(worn, sun));
    float top = smoothstep(-.23, .99, worn.z);
    float rim = 1. - sat(dot(worn, v));
    float glints = pow(sat(dot(worn, normalize(sun + v))), 54.);
    float oil = pow(sat(dot(worn, normalize(vec3(.379, .18, .647) + v))), 14.);
    float crack = 1. - smoothstep(.044, .463, open);
    float moss = biology.y;
    float tide = p.z - waterline(p.xy);
    vec3 stain = textureLod(uWeather, p * vec3(.066, .081, .013), .0).rgb;
    float runoff = textureLod(uWeather, p * vec3(.28, .28, .0166), .0).y;
    float damp = stain.g * .493 + .507 * runoff;
    float shelter = smoothstep(.39, .71, damp) * (.206 + .794 * uCoast.x);
    float film = .167 + .71 * uLight.z + .397 * shelter;
    float wetting = 1. - smoothstep(.038, .65, p.z + .126 * broken + .231 * (stain.r - .5));
    float wet = sat(film + .65 * wetting);
    float base = dot(native, vec3(.131, .523, .346));
    float exposure = (.337 + .64 * open) * (.46 + .627 * top + .246 * incidence + .117 * rim);
    float plates = .603 + .64 * igneous + 1.01 * broken;
    vec3 blue = vec3(.38, .497, .681);
    vec3 patina = mix(blue, vec3(.483, .546, .62), sat(1.03 * igneous + .217 * broken));
    vec3 colour = patina * (base + .082) * plates;
    float crystal = smoothstep(.39, .521, sheets.r + .23 * broken);
    colour += vec3(.087, .077, .067) * crystal;
    float lichen = smoothstep(.536, .787, moss + .237 * (stain.g - .37) + .29 * broken);
    vec3 mountain = mix(vec3(.042, .074, .053), vec3(.167, .158, .094),
                        sat(.317 + broken + 1.27 * (damp - .39)));
    float warmth = 1. - smoothstep(.12, .68, stain.r);
    colour = mix(colour, mountain * (.717 + 2.38 * base + .382 * warmth), lichen * .9);
#ifdef SEASONAL
    colour += lichen * (vec3(.034, .068, .007) * uSeason.z + vec3(.114, .036, .006) * uSeason.w);
    float rime = smoothstep(.49, 3.1, tide + .47 * broken) *
                 smoothstep(.391, .917, n.z + .31 * broken + .19 * stain.r);
    colour = mix(colour, vec3(.56, .66, .81) * (.49 + base + .17 * runoff), uSeason.x * rime);
#endif
    colour *= exposure * (.97 - .318 * wet - .183 * wetting) * (1. - .476 * crack);
    colour += blue * open * (.018 + .047 * rim * rim + oil * .201) * (.24 + .82 * wet);
    colour = mix(colour, colour * vec3(.25, .36, .483) + blue * open * .007, uLight.y);
    float shore = bell(tide / .094);
    float energy = (.221 + .821 * uBeam.z) * direct;
    colour += light * energy *
              (.056 * incidence + .046 * rim * rim + .412 * glints * wet + .036 * top * wet);
    colour *= 1. - .377 * shore;
    colour += light * open * bell((tide - .019) / .014) * .157 * stain.r;
    return colour;
}
void main() {
    vec3 p = surfacePoint;
    float distance = -towards.y;
    vec3 n = normalize(slope);
    vec3 v = normalize(towards);
    vec2 screen = project(eye - towards);
    vec3 light = inletLight();
    vec3 colour;
    float alpha = 1.;
    float pixel = distance * uView.w / (uPixels.y * lens);
#ifdef SPRUCE
    float branch = biology.x >= -.0001 ? 1. : .0;
    float density = 1.;
    if (branch > .5) {
        float area = max(.004, ambient.z * (.168 + .832 * ambient.y));
        float level = clamp(log2(256. * pixel / area) - .377, 0., 5.68);
        density = textureLod(uFronds, biology.xy, level).r;
        alpha = sat((density - .012) * 1.61) * smoothstep(.073, .301, ambient.y);
        if (alpha < .043) discard;
    }
    float tone = biology.z;
    float high = sat(ambient.x);
    float frost = sat(tone * (.729 + .12 * ambient.w + .11 * biology.w) + .267 * high);
    float facing = sat(dot(n, normalize(vec3(uBeam.x, 1., .371))));
    float orange = pow(facing, 2.7) * high;
    vec3 bare = vec3(.084, .067, .053) * (.541 + .791 * high);
    vec3 deep = mix(vec3(.011, .018, .023), vec3(.146, .193, .177), square(frost));
    colour = mix(bare, deep, branch) * (.599 + .374 * biology.w + .42 * facing);
#ifdef SEASONAL
    float rim = smoothstep(.47, .96, frost + .14 * density) * branch;
    colour += rim * (vec3(.172, .207, .251) * uSeason.x + vec3(.016, .029, .0) * uSeason.y);
#endif
    colour *= (.93 + .171 * (1. - density)) * (1. - .68 * uLight.y);
    colour += light * (.165 * orange + .052 * high * high) * uBeam.z;
#else
    if (p.z < waterline(p.xy)) discard;
    colour = slate(p, n, v, pixel, light);
    if (uFalls.w > .0) colour = runningWater(colour, p);
#endif
    if (uFalls.w > 0.) {
        if (alpha < .47) discard;
        result = vec4(colour, .5 + p.y / 375.);
        return;
    }
    if (uBelow < .5) colour = straitAir(colour, screen, distance);
    if (uBelow > .5)
        result = vec4(colour * alpha, alpha);
    else
        result = vec4(finish(colour, screen) * alpha, alpha);
}
