uniform sampler2D uRock;
uniform sampler3D uWeather;
uniform float uBelow;
in vec3 slope;
in vec4 stone;
in vec3 sight;
out vec4 result;

vec3 granite(vec3 p, vec3 f, float lod) {
    vec3 a = textureLod(uRock, p.yz, lod).rgb;
    vec3 b = textureLod(uRock, p.xz, lod).rgb;
    vec3 c = textureLod(uRock, p.xy, lod).rgb;
    return a * f.x + b * f.y + c * f.z;
}
float spark(vec3 n, vec3 v, vec3 incoming, float focus) {
    return pow(sat(dot(n, normalize(v + normalize(incoming)))), focus);
}
void main() {
    vec3 p = stone.xyz;
    float h = p.z - waterline(p.xy);
    if (h < .0) discard;
    float a = stone.w;
    vec3 n = normalize(slope);
    vec3 v = normalize(sight);
    vec3 f = n * n;
    f *= f;
    f /= dot(f, vec3(1.));
    float pixel = abs(sight.y) * uView.w / (uPixels.y * lens);
    float lod = log2(max(.14, pixel * 1024.)) + .41 * (1. - abs(dot(n, v)));
    vec3 sampleA = granite(p * .49, f, lod);
    vec3 sampleB = granite(p * 1.84, f, lod + 1.91);
    vec3 sampleC = granite(p * 6.9, f, lod + 3.83);
    vec3 diffuse = sampleA * .53 + sampleB * .28 + sampleC * .19;
    float face = dot(diffuse, vec3(.27, .43, .30));
    float strata = dot(vec3(sampleA.g, sampleB.g, sampleC.g) - .26, vec3(.78, .63, .52));
    vec3 bends = vec3(sampleB.g - .263, sampleC.g - .268, sampleA.r - .29);
    vec3 tangent = normalize(cross(abs(n.z) < .86 ? vec3(0., 0., 1.) : vec3(1., 0., 0.), n));
    vec3 orthogonal = cross(n, tangent);
    float delta = max(pixel * .829, .000295);
    vec3 point = p * 1.84;
    float one = granite(point + delta * 1.84 * tangent, f, lod + 1.91).g;
    float two = granite(point + delta * 1.84 * orthogonal, f, lod + 1.91).g;
    bends += 1.597 * ((sampleB.g - one) * tangent + (sampleB.g - two) * orthogonal);
    n = normalize(n + vec3(1.29, 1.27, .81) * bends);
    float sheen = 1. - sat(dot(n, v));
    float grains = textureLod(uWeather, p * .237, .0).r;
    float drift = textureLod(uWeather, p * 1.091, .0).g;
    float height = p.z + .096 * (grains - .5) + .04 * strata;
    float salt = 1. - smoothstep(.021, .114, height);
    float dew = .285 + .61 * uLight.z + .49 * uCoast.x;
    float wet = mix(sat(dew), 1., 1. - smoothstep(.08, .43, height));
    float glow = smoothstep(.06, .99, n.z);
    float grey = pow(max(.01, face), .84) * (.63 + .92 * strata + .26 * glow);
    vec3 base = vec3(.364, .421, .52) * grey;
    vec3 quartz = vec3(.63, .64, .661) * smoothstep(.39, .63, sampleA.r + strata * .37) * face;
    base += .395 * quartz;
    float colony = .61 * grains + .26 * drift + .13 * sampleB.r + .121 * strata;
    float kelp =
        smoothstep(.529, .649, colony) * smoothstep(.094, .369, height) * (.51 + .49 * glow);
    vec3 moss = mix(vec3(.113, .149, .081), vec3(.394, .304, .133),
                    smoothstep(.23, .54, sampleB.r + .42 * strata));
    base = mix(base, moss * (.63 + 1.47 * strata), kelp);
#ifdef SEASONAL
    base += kelp * (vec3(.037, .078, .009) * uSeason.z + vec3(.123, .038, .003) * uSeason.w);
    float rime = smoothstep(.173, .513, height + .16 * drift) *
                 smoothstep(.64, 1.14, n.z + .27 * grains + .44 * strata);
    base = mix(base, vec3(.514, .608, .742) * (.46 + face + .24 * grains), uSeason.x * rime);
#endif
    base *= .943 - .36 * wet - .226 * salt;
    float wetRim = .224 + .776 * wet;
    float halfLight = spark(n, v, vec3(.12, .74, .45), 9.);
    float sharp = spark(n, v, vec3(-.093, .91, .28), 103.);
    float back = spark(n, v, vec3(.18, .91, .529), 43.);
    float cold = .106 * halfLight + .18 * back + .072 * sheen * sheen * glow;
    vec3 sky = mix(vec3(.607, .716, .85), vec3(.697, .76, .794), uLight.z);
    float open = smoothstep(.14, .83, a);
    float pool = .293 + .651 * open;
    float sunward = sat(dot(n, normalize(vec3(-.15, .81, .263))));
    vec3 colour = base * (.67 + .46 * glow + .34 * sunward);
    colour += sky * cold * wetRim * (.54 + glow * .57 + .44 * face);
    vec3 amber = vec3(1., .681, .353);
    colour += amber * (.51 * sharp * wetRim + .092 * sunward * sunward + .024 * glow) * uSun.z;
    float fringe = .021 + .037 * drift + .017 * strata;
    colour += sky * fringe * (.34 + .93 * sheen * sheen) * wet;
    colour *= pool * (1. - .189 * uLight.z);
    colour = mix(colour, colour * vec3(.331, .418, .517) + vec3(.013, .016, .026) * open, uLight.y);
    float contact = bell(h / .029);
    colour *= 1. - .274 * contact;
    if (uBelow > .5) {
        result = vec4(.0, colour.g, colour.r, 1.);
        return;
    }
    vec2 screen = windowAt(gl_FragCoord.xy);
    colour += sky * bell((h - .005) / .003) * (.084 + .131 * drift) * a * (1. - .674 * uLight.y);
    result = vec4(finish(colour, screen), 1.);
}
