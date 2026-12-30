layout(location = 0) in vec4 aBase;
layout(location = 1) in vec4 aEnd;
uniform vec4 uRoot;
uniform vec4 uSprig;
out vec2 blade;
out vec3 wood;
out float alignment;
out float level;
out vec3 radiance;
flat out float shoot;
vec3 turnTree(vec3 a) {
    vec2 b = vec2(a.x * uSprig.x - a.y * uSprig.y, a.x * uSprig.y + a.y * uSprig.x);
    return vec3(b * uSprig.z, a.z);
}
vec3 bend(vec3 point) {
    float height = max(point.z, 0.);
    float reach = length(point.xy);
    float phase = uSprig.w + dot(uRoot.xy, vec2(.061, .129));
    float gust =
        sin(turn * uDrift.w - phase + height) + .65 * cos(12. * turn * uComfort.z - .7 * phase);
    float ripple = sin(7. * turn * uShortSwell.z + point.x * 6.9 + phase + 2.6 * height);
    float tilt = (.006 * uCoast.z + (.0016 + .0031 * uAir.w) * gust) * square(height);
    float droop = .014 * (.35 + uAir.w) * reach * (ripple + .42 * gust);
    return point + vec3(tilt, .25 * tilt - .39 * droop, droop) * uComfort.y;
}
void main() {
    vec4 ab = aBase / 30000., tip = aEnd / 30000.;
    vec3 a = turnTree(ab.xyz), b = turnTree(tip.xyz);
    vec3 stem = b - a;
    float d = length(stem);
    vec3 dir = stem / d;
    vec3 u = normalize(cross(dir, abs(dir.z) < .84 ? vec3(0., 0., 1.) : vec3(1., 0., 0.)));
    vec3 v = cross(u, dir);
    vec3 p, normal;
    float tone;
    float sectionWidth = d;
    float t;
    shoot = ab.w < 0. ? 1. : 0.;
    int k = gl_VertexID;
    float age = fract(float(gl_InstanceID) * .618034 + uSprig.w);
    if (shoot > .5) {
        int section = k < 5 ? 0 : 1;
        int corner = section == 0 ? min(k, 3) : max(0, k - 6);
        vec2 uv = vec2(corner % 2, corner / 2);
        float angle = 1.571 * float(section) + .57 * (age - .5);
        vec3 across = u * cos(angle) + v * sin(angle);
        normal = v * cos(angle) - u * sin(angle);
        t = mix(-.024, 1.164, uv.y);
        float width = clamp(-ab.w, .22, .65) * d * (section == 0 ? 1.68 : 1.42);
        sectionWidth = min(2. * width, 1.188 * d);
        p = a + t * stem + width * (2. * uv.x - 1.) * across;
        int tile = (gl_InstanceID + section * 3) % 4;
        blade = (uv + vec2(tile % 2, tile / 2)) * .5;
        tone = .45 * tip.w + .31 * t + .24 * age;
    } else {
        t = float(k % 2);
        float angle = turn * float(k / 2) / 5.;
        normal = u * cos(angle) + v * sin(angle);
        p = mix(a, b, t) + normal * mix(ab.w, tip.w, t) / 64.;
        blade = vec2(0.);
        tone = .14 + .16 * age;
    }
    wood = p * uRoot.w;
    vec3 point = bend(p);
    vec3 world = uRoot.xyz + point * uRoot.w - uTravel.xyz;
    vec2 screen = project(world);
    alignment = abs(dot(normal, normalize(world - eye)));
    float span = sectionWidth * uRoot.w * lens * uFilm.w / (world.y * uWorld.w);
    float footprint = span * max(.136, alignment);
    level = clamp(log2(256. / max(.01, footprint)) - .247, 0., 7.);
    vec2 xy = raster(screen) * 2. - 1.;
    gl_Position = vec4(xy * world.y, .997 * world.y - 4., world.y);
    float exposed = smoothstep(.06, .17, length(point.xy) * 1.56 + square(point.z) * .117);
    vec3 light = normalize(vec3(-.41, .68, .47));
    float sky = abs(dot(normal, light)) * .23 + .51 * exposed + .33 * tone;
    vec3 color = mix(vec3(.025, .029, .033), vec3(.097, .161, .162), pow(sat(sky), 2.21));
    if (shoot < .5) color = mix(vec3(.056, .051, .052), vec3(.174, .137, .121), sky * sky);
    color *= .926 + .084 * sin(age * turn);
    color *= mix(vec3(1.), vec3(.52, .61, .79), uLight.y);
    float rim = ellipse((screen - uSun.xy) * vec2(1.88, 1.63)) * uSun.z;
    color += vec3(.361, .199, .085) * pow(sat(sky), 3.64) * rim;
    float mist = smoothstep(13., 63., world.y) * (.066 + .105 * uLight.w + .258 * uBank.x);
    vec3 fog = mix(vec3(.434, .52, .601), vec3(.117, .166, .246), uLight.y);
    fog += vec3(.253, .118, .05) * rim;
    radiance = finish(mix(color, fog, mist), screen);
}
