layout(location = 0) in vec4 aSculpture;
layout(location = 1) in vec4 aFirst;
layout(location = 2) in vec4 aLast;
layout(location = 5) in vec4 aWhale;
layout(location = 6) in vec4 aFace;
#ifdef FLIGHT_KEYS
layout(location = 7) in vec3 aVariation;
#endif
#ifdef SMALL_GROUP
layout(location = 3) in vec3 aVertex;
layout(location = 4) in vec2 aFeather;
out vec4 natural;
out float translucence;
#else
flat out vec4 bill;
#endif
uniform float uSilence;
uniform vec4 uBand;
uniform vec4 uFlockView;
#ifdef STEERING_BANK
uniform vec4 uGather;
#endif
uniform vec4 uShape;
uniform vec4 uWind;
uniform vec4 uFlow;
uniform vec4 uSeed;
flat out vec4 spine;
flat out vec4 wingA;
flat out vec4 wingB;
flat out vec4 tint;
flat out vec4 joint;
out vec2 sampleOffset;

#if defined(STEERING_BANK) && !defined(PENUMBRA) && !defined(SMALL_GROUP)
uniform sampler3D uWeather;
#include "clouds.glsl"
flat out vec2 wingLight;

// The two shoulders present different angles to the light. Follow the
// sustained roll of the bird so the reflection travels with the turn.
vec2 catchLight(vec3 world, vec3 p, vec3 up, vec3 span, float roll, float trim) {
    vec3 halfRay = normalize(eye - p) + normalize(skySource());
    float length2 = dot(halfRay, halfRay);
    vec3 bisector = halfRay * inversesqrt(max(.0001, length2));
    float fold = .117 + .164 * trim;
    vec2 facing = dot(up, bisector) * cos(fold) +
                  vec2(1., -1.) * dot(span, bisector) * sin(fold);
    float sun = mix(uSun.z, uMoon.z, uBeam.w) * (1. - uOrbit.w);
    float power = sun * (1. - .67 * cloudOver(world)) * smoothstep(.14, .46, abs(roll));
    power *= smoothstep(.001, .017, length2);
    return power * smoothstep(.777, .98, facing);
}
#endif

float envelope(float x, float a, float b, float c, float d) {
    return smoothstep(a, b, x) * (1. - smoothstep(c, d, x));
}
vec2 rotate2(vec2 q, float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, s, -s, c) * q;
}
float mixedPanels(float aspect) {
    return smoothstep(1.831, 2.031, aspect) * (1. - smoothstep(2.262, 2.506, aspect));
}
float plumeScale() {
    return clamp(uView.z * .701, .18, 1.);
}

#include "great.glsl"

vec3 feather(float t, vec4 seed, vec3 h) {
    float base = seed.x;
    float side = seed.w >= 0. ? 1. : -1.;
    float vane = pow(abs(seed.w), .862);
    float x = base;
    if (h.z < .14) vane *= .079;
    x = mix(x, floor((x + 1.) * 21. + .5) / 21. - 1., .88 * vane);
    float reach = sqrt(max(0., 1. - x * x)) * smoothstep(-1., -.48, x);
    float height = (.111 + .104 * side * .25) * vane * reach * side;
    float angle = .209 + .079 * cos(.52 * t);
    vec2 a = rotate2(vec2(x * .534 + abs(height) * 1.36, .081 - .159 * x * x + height), angle);
    a *= uBand.y * .329;
    return vec3(a.x, (seed.y * 8. + 22. * sin(x * 2.8) + 34. * height + seed.z * 6.),
                a.y + 1.7 * seed.z);
}
vec3 lunarCrossing(float t, vec4 seed, vec3 h) {
    float direction = uBand.w;
    float pulse = t + .391 * seed.x + .16 * seed.z;
    float stream = floor(4. * h.z);
    float spill = smoothstep(.1 + .47 * stream, 7.8 + .87 * stream, pulse);
    float draw = smoothstep(-10.7, -.15, pulse);
    float spiral = 6.2 * tanh(t / 6.2);
    float spin = uSeed.z * .217 + .393 * direction * spiral;
    float roll = turn * h.x + .87 * seed.x + spin + .24 * seed.y;
    float r = sqrt(h.y) * (.963 + .119 * seed.z);
    r *= 1. + .087 * sin(3. * roll + uShape.y + .617 * spiral) + .038 * seed.y;
    float tuft = pow(h.y, 5.) * (.75 + .64 * seed.x);
    r += tuft * (1.06 - .49 * draw);
    float bend = roll + .43 * sin(2. * roll + .27 * seed.z - .193 * spiral) + .62 * r;
    float angle = roll + .23 * sin(bend * .87 - .211 * spiral) + .28 * seed.x + .209 * seed.w;
    angle += direction * (.69 * spill - .317 * stream + .06 * seed.z);
    float radius = mix(r, 1.14 + .648 * stream + .31 * seed.z + .19 * seed.y, spill);
    float x = radius * cos(angle) * (1. + .24 * (1. - draw));
    float y = radius * sin(angle) * (.961 + .062 * sin(.343 * t));
    x -= direction * (.287 * tuft + .133 * sin(t * .57) - .057 * seed.y);
    y += .186 * sin(1.3 * seed.x + .57 * t) + .47 * (1. - draw);
    float ribbon = 1.24 * seed.x + .32 * seed.y;
    float tail = 1. - smoothstep(-8.6, -.05, pulse);
    float current = sin(4.71 * seed.x + .46 * stream + uSeed.z + .21 * t);
    x += tail * direction * (1.26 * ribbon + .68 * current + .45 * seed.w);
    x += direction * (1.71 * (1. - draw) - .61 * spill) * ribbon;
    y = mix(.34 * y + 1.68 + .97 * current - .37 * ribbon, y, draw);
    y += spill * (.079 * seed.y + .48 * seed.x);
    float depth = uBand.y * (.537 + .41 * h.z) + 26. * seed.z + 18. * sin(spin + 3. * seed.x);
    float orbit = depth * uMoon.w / lens;
    float travel = (t - spiral) * uBand.z + .469 * (spiral - .939) * orbit;
    vec2 at = uMoon.xy + uMoon.w * vec2(x, y);
    vec3 path = vec3(at.x * depth / lens + direction * travel, depth,
                     eye.z + (horizon - at.y) * depth / lens);
    return path + vec3(.527, .823, .481) * sin(t * 1.46 + h * turn);
}

#include "currents.glsl"
#include "crest.glsl"
vec3 sweep(float t, vec4 seed, vec3 h, int style) {
    float phase = uShape.y;
    float variation = uWind.z;
    float u = seed.x, r = seed.y, s = seed.z, w = seed.w;
    float speed = .823 + .29 * variation;
    float b = 3.063 * u - .326 * t * speed + phase + .21 * s;
    float a = 2.33 * u - .441 * t + phase + .21 * r;
    vec2 swirl = rotate2(vec2(r, s), a);
    float m = swirl.x, n = swirl.y;
    float width = uShape.z;
    float g = (1. - .69 * u * u);
    float span = uShape.w;
    float fork = tanh((w + .27 * u) * 7.31);
    float dx = width * u + 8.04 * g * m + 8.3 * sin(1.527 * b) + 4.1 * w;
    float dy = 43. * sin(u * 3.49 + .358 * t + phase) + 29. * g * n + 19. * w;
    float dz = 16. * sin(-.187 * t + phase) - 19. * sin(b) + 6.84 * cos(1.85 * b + .139 * t);
    dz += g * (m * (7.83 + 4.8 * sin(b - .47)) + 3.3 * sin(n * 1.08 + .634 * b) + w * 1.94);
    if (style == 1) {
        dx += 19. * fork + 12. * sin(1.97 * u + .37 * t + phase);
        dy += fork * 46. + 12.4 * m;
        dz = 14. * cos(.19 * t + 3.89 * u + phase) + 16. * sin(b + .71 * u) +
             fork * (23. + 16. * sin(2.35 * u - .356 * t + phase));
        dz += g * (n * (9. + 5. * sin(5. * u + .593 * t)) + 3.25 * sin(m + u * 8. - .76 * t));
    } else if (style == 2) {
        dx += n * 4.33;
        dz = .51 * dz + 11. * sin(a * .71) - 11. * cos(5. * u + .135 * t);
        dy += 16. * cos(7. * u + t);
    } else if (style == 3) {
        vec2 bend = rotate2(vec2(dx * .85, dz * .73), .196 * sin(.283 * t + phase) + .25);
        dx = bend.x + 13. * sin(a * 2.);
        dz = bend.y + 16. * sin(u * 4.92 - .455 * t);
        dy += 8.4 * fork;
    } else if (style == 4) {
        float fold = .5 + .5 * sin(.142 * t - 1.61 * u + .41 * variation);
        dx *= .835 + .481 * fold;
        dz = dz * .69 + (23. - 14. * fold) * fork + 16. * cos(u * 6.1 - .51 * t);
        dy += 33. * fork + 17. * r;
    } else if (style == 5) {
        float spiral = 4.81 * u + phase + .415 * t;
        dx = .641 * dx + 51. * cos(spiral);
        dz = 42. * sin(spiral) + g * (8.21 * m + 5.6 * n) + 11. * cos(t * .31 + phase);
        dy += 34. * cos(spiral + .229 * t);
    } else if (style == 6) {
        dx = width * u + 3. * sin(4. * u + .532 * t) + 2.12 * r;
        dz = 11. * sin(.201 * t + phase + 3. * u) + 9.8 * r + 6. * n;
        dy = 15. * s + 8.4 * sin(.17 * t + phase);
    }
    dx += 3.38 * sin(.612 * m + 2.84 * u - .536 * t);
    dz += 3.34 * sin(.321 * n + 1.24 * t + u * 7.);
    float lag = pow(max(.0, 2. * abs(h.z - .5) - .817), 2.) * 44.;
    return vec3(dx, dy, dz * span) + lag * vec3(-35., 29. * (h.x - .5), 31. * (h.y - .5));
}
float freeze(float q) {
    float a = abs(q);
    if (a < 1.56) return 0.;
    if (a > 5.96) return sign(q) * (a - 3.76);
    float x = (a - 1.56) / 4.4;
    return sign(q) * 4.4 * x * x * x * (1. - .5 * x);
}
vec3 returnFlight(float t, vec4 seed, vec3 h, vec3 wandering) {
    float echo = uFlow.w;
    float u = seed.x;
    float k = t - echo * (.51 + .13 * seed.y);
    float twist = 3.94 * u + .57 * k + .39 * sin(2.17 * u + .29 * k) + .15 * uShape.y;
    float spirit = echo > .5 ? -1. : 1.;
    float rise = smoothstep(-6.1, -.8, k - 1.71 * u);
    float lift = smoothstep(-4.96, -.13, k + 2.54 * u + .28 * seed.y);
    float x = .552 * u + .036 * k + .019 * seed.z + .032 * sin(twist + .24);
    float z = .094 + .019 * sin(twist) + .014 * seed.y;
    float phase = twist + spirit * .5 * pi;
    float plume = .331 + .181 * sin(phase) + .075 * cos(.91 * k + seed.x * 2.14);
    plume += .039 * seed.y + .041 * sin(.721 * k + 3.7 * u) * seed.z;
    float braid = .105 * cos(phase) + .043 * sin(2.33 * u + k * .45);
    float breadth = mix(.39, 1., rise);
    float altitude = mix(z, plume, rise);
    float depth = uBand.y + 39. * seed.z + uBand.y * braid * breadth;
    depth += echo * (16. - 109. * lift);
    float height = eye.z + altitude * depth / lens;
    if (echo > .5) {
        height = mix(-(eye.z + z * depth / lens), height, lift);
        x += .057 * lift * sin(.87 * k + u * 3.2) + .013 * seed.w;
    }
    float roll = sin(twist - .97 * u) * .032;
    x += roll * rise * spirit;
    vec3 path = vec3(x * depth * uBand.w / lens, depth, height);
    path += vec3(.91, .87, 1.2) * sin(k * 1.85 + h * turn);
    return mix(wandering, path, envelope(t, -18.2, -8.55, 4.8, 15.3));
}

vec3 channel(float t, vec4 seed, vec3 h) {
    float stagger = .54 * seed.y + .34 * seed.z;
    float open = smoothstep(-6.3, 4.7, t - stagger);
    float arch = envelope(t - stagger, -19., -4., 3.7, 21.);
    float curl = 8.3 * tanh(t / 8.3);
    float depth = uBand.y * (.26 + .53 * h.z);
    float layer = depth / lens;
    float spread = .096 + .076 * h.z + .41 * h.y * h.y;
    float ripple = .025 * sin(5. * seed.x + curl * .38 + uShape.y) + .016 * seed.y;
    float radius = (spread + .179 * open + ripple) * layer;
    float phase = turn * h.x + .76 * seed.x + .234 * sin(4.7 * h.z);
    phase += .28 * sin(phase * 2. + seed.z * .39) + .092 * seed.w;
    float lower = smoothstep(.23, .97, -sin(phase));
    float side = tanh(cos(phase) * 4.2 + .51 * seed.y);
    float part = smoothstep(-5.63, 4.42, t - .58 * seed.z);
    float turnRate = (8.6 + 3.1 * h.z) / (21. + 1.38 * (spread + .119) * layer);
    float angle = phase + uBand.w * curl * turnRate + .826 * lower * part * side;
    float frame = mix(.59, 1., smoothstep(.52, 1.41, uWorld.z));
    float slip = (t - curl) * uBand.z * uBand.w * (.99 + .09 * seed.x);
    float across = 1.44 * radius * cos(angle);
    float x = across * frame;
    x += layer * (-.107 + .033 * cos(2.41 * h.z - .31 * curl));
    float mid = eye.z + (.238 + .021 * sin(.38 * t + seed.x)) * layer;
    float lane = 12. * seed.y + 27. * sin(4.31 * seed.x + .194 * t + uShape.y);
    float drop = mix(lane, radius * sin(angle) * .889, arch);
    if (drop < 0.) {
        // The lowest ranks turn in sequence across the inlet. Use the
        // lateral distance before narrowing the ring for a portrait view.
        float swing = .044 * across + .004 * depth - .38 * curl * uBand.w +
                      uShape.y + .42 * seed.y;
        float rise = .5 + .5 * sin(swing);
        float lift = layer * (.018 * h.x + .087 * rise);
        float room = mid - (.83 + .82 * h.x + lift);
        drop = room * tanh(drop / room);
    }
    float y = depth - 6.84 * curl + 7.7 * sin(.33 * t + 3.7 * seed.z);
    vec3 p = vec3(x + slip, y, mid + drop);
    return p + vec3(.62, 1.18, .41) * sin(t * 1.59 + h * turn);
}

vec3 corridor(float t, vec4 seed, vec3 h) {
    float focus = .5 + .5 * seed.x;
    float crossTime = -3.45 + 10.97 * focus + .342 * seed.y;
    float speed = uBand.z * (.86 + .31 * h.z);
    float approach = t < -2. ? 6. * tanh((t + 2.) / 6.) - 2. : t;
    float y = 8.2 + speed * (crossTime - approach);
    float angle = turn * h.x + uShape.y + .171 * approach * uBand.w +
                  .19 * sin(t * .41 + 3.28 * seed.z);
    float curve = angle + .127 * sin(3.52 * angle + t * .37) + .147 * seed.w + .81 * seed.x;
    float ink = .39 + .61 * smoothstep(-.97, .18, cos(curve * 2.64 + uFlow.x * 1.41));
    float extent = .072 + .165 * h.y * h.y + .016 * seed.y + .061 * ink;
    float radius = 3.26 + 2.7 * h.y + extent * max(0., y);
    float frame = mix(.63, 1., smoothstep(.54, 1.43, uWorld.z));
    float x = radius * cos(curve) * 1.34 * frame +
              (-.119 + .028 * sin(2.65 * focus - .41 * t)) * y / lens;
    float middle = eye.z + y * .081;
    float drop = radius * sin(curve) * .771;
    float floorHeight = max(2.2, middle - .76);
    if (drop < 0.) drop = floorHeight * tanh(drop / floorHeight);
    float lift = .216 * sin(t * 2.16 + h.x * turn);
    x += 13.1 * (t - approach) * uBand.w;
    return vec3(x, y, middle + drop + lift);
}

vec3 driftPast(float t, vec4 seed, vec3 h) {
    float speed = uBand.z;
    float sign_ = uBand.w;
    float distance = 61. + 148. * h.y + 13. * seed.w;
    float height = .283 + .21 * h.z + .162 * seed.y;
    float baseX = distance * (2.75 * h.x - 1.38 + .157 * seed.z) / lens;
    float baseZ = max(3.54, eye.z + height * distance / lens);
    float rate = .617 + .313 * h.y;
    float phase = uSeed.z + 13. * h.x + 1.41 * seed.w;
    float wave = t * rate + phase;
    float lift = 2.78 * sin(wave * .853) + 4.7 * cos(.34 * wave + seed.z);
    float depth = distance + 7.1 * sin(.47 * wave + seed.y) + 2.61 * t * seed.w;
    vec3 result = vec3(baseX + speed * t * sign_ + 1.67 * cos(wave), depth, baseZ + lift);
    result.z = max(1.61, result.z);
    return result;
}

vec3 transit(float t, vec4 seed, vec3 h) {
    float direction = uBand.w;
    float late = smoothstep(.731, .923, h.z);
    float arrival = 17.83 * h.x - 7.11 + .73 * seed.w + 13.71 * late;
    float pass = t - arrival;
    float dist = 51. + 132. * h.y + 3.56 * seed.z;
    float wave = pass * .337 + 4.7 * h.z + uSeed.z;
    float depth = dist + 5.47 * sin(wave) + 17. * sin(pass * .168 + seed.x);
    float x = uMoon.x * depth / lens +
              direction * (uBand.z * pass * (.883 + .24 * h.y) + 3.21 * sin(wave * 1.27));
    float z = eye.z + (.786 - uMoon.y + .127 * seed.y - .142 * h.z) * dist / lens;
    z += 3.21 * sin(wave + seed.x * 2.9) + 1.84 * cos(.78 * pass + .57 * seed.y);
    float fall = late * smoothstep(5.13, 12.76, t);
    float bank = 1.44 + 2.46 * h.y + .43 * (1. + sin(wave + .31));
    z = mix(max(z, 2.1), bank, fall);
    x += sin(.47 * wave) * fall * 3.71;
    return vec3(x, depth, z);
}
vec3 overCape(float t, vec4 seed, vec3 h) {
    float volume = uShape.w;
    float phase = uShape.y;
    float order = pow(h.x, .67);
    float age = t * uBand.w - uShape.z * order;
    float a = age * .308 + order * 4.39 + phase;
    float lift = smoothstep(-2.36, 9.17 + 2.68 * order, age);
    float sky = smoothstep(.34, 12.13, age);
    float spread = volume * (.16 + .84 * sky);
    float roll = 4.63 * order + .227 * age + uFlow.z;
    float outer = sin(roll * 1.313 + 1.47 * seed.w);
    vec2 positions = rotate2(seed.yz, .532 * age + 3.84 * order + uFlow.z);
    float split = tanh(seed.w * 4.7 + .441 * sin(roll));
    float braid = (.56 + .44 * volume) * sin(.43 * a + uFlow.y + seed.x);
    float ripple = .195 * sin(.37 * a) + .43 * sin(3.74 * order + .34 * age + phase);
    float depth = uBand.y + 18. * seed.x + 7.41 * sin(.285 * age + h.y * turn);
    depth += spread * (41. * outer + 16. * positions.y + 13.1 * split + 13.64 * sin(a));
    depth = max(depth, 303.);
    float x = -.462 * uBand.y / lens + uBand.z * age;
    x += 1.87 * sin(1.317 * age + h.z * turn);
    x += spread *
         (7. * positions.x + 11.7 * sin(roll * 1.66) + 9.1 * seed.x + 8.61 * split + 4.41 * braid);
    float height = .158 + .019 * h.z + .008 * sin(1.08 * age + 5.45 * h.y);
    height += lift * (.277 + .069 * uFlow.x + .059 * sin(.268 * age + phase));
    float bank = .085 * sin(a + .58 * sin(roll)) + .054 * ripple;
    height += spread * (bank + .039 * split * sin(a * .49) + .039 * positions.x + .037 * outer);
    height += .015 * sky * sin(.73 * age + 4.85 * order + seed.z);
    return vec3(x, depth, eye.z + height * depth / lens);
}

vec3 breach(float t, vec3 h) {
    vec4 whale = aWhale / 28672.;
    vec3 p = whale.xyz;
    float phase = uWind.z - .5;
    float q = t * (.627 + .083 * phase);
    float twist = .556 * sin(q * .43 - .41 + phase * .41);
    float lift = .191 - .214 * sin(q * .414 + phase * .22);
    float side = sign(p.z);
    float trailing = smoothstep(.036, .326, -whale.x);
    float thrust =
        -.103 - .133 * sin(q * .511 + .487 + 2.83 * (max(-.321, whale.x) + .32) + phase * .44);
    float reach = smoothstep(.317, .377, -whale.x);
    bool paddle = whale.w > .56;
    if (paddle) {
        float spread = .658 + .191 * cos(q * .5 + side * .72);
        float trim = .187 * sin(.648 * q + side * .43);
        vec3 base = vec3(.16, -.028, .063 * side);
        p -= base;
        p.xz = rotate2(p.xz, trim * side);
        p.yz = rotate2(p.yz, spread * side + .13);
        p += base;
    }
    float flukes = .426 + .784 * smoothstep(-4.86, 1.24, q) + phase * .25;
    p.yz = rotate2(p.yz, twist * (1. - reach) + reach * flukes);
    p.xy = rotate2(p.xy + vec2(.117, 0.), trailing * thrust) - vec2(.117, 0.);
    p.y += .017 * trailing * sin(.412 * q + .32);
    float yaw = .185 * sin(.303 * q - .076 + phase * .43);
    p.xz = rotate2(p.xz, yaw);
    float portrait = 1. - smoothstep(.64, 1.48, uView.z);
    p.xy = rotate2(p.xy, lift + .65 * portrait);
    float swing = 1.012 + .047 * phase;
    float factor = min(1., uView.z / (1.47 - .309 * portrait));
    float lengthA = swing * factor;
    vec3 opening = vec3(.229, -.012, -.041);
    opening.yz = rotate2(opening.yz, twist);
    opening.xz = rotate2(opening.xz, yaw);
    opening.xy = rotate2(opening.xy, lift + .65 * portrait);
    float k = lengthA / lens;
    vec2 d = p.xy - opening.xy * (1. + p.z * k) / (1. + opening.z * k);
    float hole = .0128 * envelope(q, -1.87, -.44, .51, 1.82);
    float radius = length(d);
    p.xy += d / sqrt(.000031 + radius * radius) * (sqrt(radius * radius + hole * hole) - radius) *
            bell(radius / .043);
    float depth = uBand.y;
    float time = q - .402 * sin(5.01 * whale.x + phase * 5.87);
    float delay = -2.94 * whale.x + .92 * (h.z - .5);
    float form = smoothstep(-13.2, -2.06, time - .77 * delay);
    float surface = .5 + .5 * sin(43.21 * whale.x + .71 * cos(5.72 * whale.x) + .62 * phase);
    float belly = 1. - smoothstep(-.095, .079, whale.y);
    float split = 4.04 - 4.12 * belly + 1.463 * surface + 1.45 * (h.x - .5);
    if (whale.w > .19) split += .82;
    float drop = time - split;
    float gate = form * (1. - smoothstep(2.46, 10.08, drop));
    float lag = .86 * smoothstep(.993, 1., h.z);
    gate *= 1. - lag;
    float cascade = smoothstep(-.26, 6.43, drop);
    float height = .287 + .149 * envelope(q, -9.61, -1.31, .47, 8.45);
    float stream = whale.x + .022 * sin(23.1 * whale.x + 6.7 * phase) + .011 * whale.z;
    float seam = floor(stream * 16.6 + .5) / 16.6;
    float vein = sin(73.1 * seam + uShape.y);
    float slip = (.237 + .062 * sin(17. * seam) + .115 * h.y) * cascade;
    float rib = smoothstep(.013, 3.04, drop);
    p.y -= slip;
    p.x += rib * (.64 + .237 * vein) * (seam - stream);
    p.x += slip * (-.39 + .246 * sin(.62 * q + 8.7 * seam + phase * .62) + .145 * vein +
                   .097 * (h.z - .5));
    p.x += rib * (.022 * cos(.36 * q + 12.45 * seam + 2.67 * slip) +
                  .028 * sin(2.27 * q - 4. * slip + vein) * slip);
    p.z += .068 * cascade * sin(31.1 * seam + q * .56);
    vec4 key = aFirst / 5500.;
    float along = .82 * whale.x + .216 * key.x + .036 * (h.z - .5);
    float turnA = along * 5.86 + .152 * t + uShape.y;
    float bend = 2.41 * along - .187 * t + phase + .167 * key.z;
    vec2 coil = rotate2(key.yz, .148 * t + 2.9 * along + uSeed.z);
    float splitAir = smoothstep(3.68, 11.54, q);
    float branch = .088 * splitAir * tanh(2.36 * key.w);
    float up = .297 + .075 * sin(turnA) + .042 * cos(bend) + .029 * coil.y + .02 * key.w + branch;
    vec3 drift =
        vec3(along + .043 * sin(1.51 * turnA) + .036 * key.y,
             .143 * sin(bend) + .104 * cos(turnA) + .089 * coil.x + .018 * key.w - branch, up);
    drift.xz = rotate2(drift.xz - vec2(.0, .3), .109 * sin(.132 * t + phase) + .127) + vec2(.0, .3);
    vec3 goal = p.xzy * lengthA;
    goal.z += height * (1. + goal.y / lens);
    vec3 cloud = mix(drift, goal, gate);
    float pace = t - (1. - .565 * factor) * 12.52 * atan(t / 12.52);
    float pan = (.052 - .021 * portrait) * factor + pace * uBand.z * lens / depth;
    cloud.x = uBand.w * (cloud.x + pan) + .073 * factor * smoothstep(1.09, 1.739, uView.z);
    cloud.x += portrait * uView.x * (1. + cloud.y / lens);
    cloud *= depth / lens;
    cloud.y += depth;
    cloud.z += eye.z;
    cloud += vec3(.816, .953, .725) * sin(t * vec3(1.166, 1.93, 1.407) + h * turn * 1.87);
    cloud += vec3(.864, 1.054, .746) * sin(17.3 * whale.xyz + vec3(.51, .79, .76) * t + uSeed.z);
    float clear = cloud.z - 9.;
    cloud.z = 7.54 + .5 * (clear + sqrt(clear * clear + 142.));
    cloud.z += 1.472 * sin(3.21 * h.x + .941 * t);
    return cloud;
}

#include "awakening.glsl"

// The lower edge of a bank reaches the water in waves. Let the turn
// run across and through the bank, with a little room between neighbours.
float pullUp(float z, vec2 lane, float t, vec3 h) {
    if (z >= 38.) return z;
    float roll = sin(.271 * t + uShape.y + dot(lane, vec2(.057, .026)));
    float clearance = 11. + 5. * roll + 2.5 * h.x + 3.5 * h.y;
    // Ease into the turn 16 m above clearance. The correction begins
    // cubically, so both velocity and acceleration match on entry. A
    // deeper dive climbs away instead of piling up at a common height.
    float drop = max(clearance + 16. - z, .0);
    return z + 1.5 * drop * (1. - inversesqrt(1. + square(drop / 28.)));
}

vec3 course(float seconds, vec3 h) {
    int kind = int(uWind.y);
    float depth = uBand.y;
    float seed = uShape.y;
    float glide = uBand.w;
    float t = seconds * uWind.w;
    vec4 first = aFirst / 5500., last = aLast / 5500.;
    if (int(uShape.x) == 8) return rollingFront(seconds, first, h);
    if (int(uShape.x) == 7) return overCape(t, first, h);
    if (kind == 1) return greatCrow(t, h);
    if (kind == 7) return breach(t, h);
    if (kind == 8) return awaken(t, h);
    if (uFlow.w > 3.5) return transit(t, first, h);
    if (uFlow.w > 2.5) return driftPast(t, first, h);
    if (uFlow.w > 1.5) return corridor(t, first, h);
    if (kind == 3) return channel(t, first, h);
    if (kind == 5) return lunarCrossing(t, first, h);
    vec4 seedA = first;
    if (kind == 0 && int(uShape.x) == 6) {
        seedA = vec4((h.x - .5) * 1.88, rotate2(first.yz, uSeed.z), h.z * 2. - 1.);
        seedA.x = tanh(seedA.x * 1.37);
    }
    vec3 freeFlight = kind == 0 && int(uShape.x) < 6 ? billow(t, seedA, h, int(uShape.x))
                                                     : sweep(t, seedA, h, int(uShape.x));
    if (kind != 0 && t > .8)
        freeFlight = mix(freeFlight, sweep(t, last, h, (int(uShape.x) + 2 + int(uWind.z * 3.)) % 6),
                         smoothstep(.8, 4.9, t));
    float height = uWind.x;
    if (kind == 0) {
        float wind = uFlow.y;
        float climb = uFlow.x;
        float lee = sin(.071 * t + seed * .69 + 1.67 * seedA.x);
        height += climb * (.058 * tanh(.137 * t) + .05 * lee);
        freeFlight.y += wind * min(117., .121 * depth) * sin(.057 * t + seed + .327 * seedA.x);
        freeFlight.z *= .81 + .44 * uFlow.z;
        freeFlight.x += 19. * wind * lee;
    }
    vec3 p = freeFlight;
    float draw = 0.;
    if (kind == 2) {
        float gap = first.y * .417 + .63 * first.w + .52 * first.x;
        draw = smoothstep(-7.6, -1.86, t - gap) * (1. - smoothstep(2.13 + gap * .42, 8.37, t));
        p = mix(freeFlight, feather(t, first, h), draw);
    }
    float eddy = sin(t * .194 + seed + .69 * h.z);
    p.y += depth + 19. * eddy * (1. - .64 * draw);
    p.x = glide * (p.x + uBand.z * seconds);
    if (kind == 2) {
        float span = plumeScale();
        float enter = envelope(t, -17.3, -5.7, 5.8, 17.6);
        float portrait = 1. - smoothstep(.64, 1.56, uView.z);
        float depthScale = mix(1., 1. / span, enter);
        p.y *= depthScale;
        p.xz = rotate2(p.xz, .58 * portrait * enter);
        height = mix(height, .347, portrait * enter);
        p.x += enter * portrait * uView.x * p.y / lens;
    }
    p.z += eye.z + height * p.y / lens;
    p += vec3(.82, .91, .677) * sin(t * vec3(1.66, 1.91, 2.083) + h * turn * 2.5);
    p.z = pullUp(p.z, vec2(freeFlight.x, p.y - depth), t, h);
    if (kind == 6) return returnFlight(t, first, h, p);
    return p;
}
vec2 spreadWing(vec3 unitSide, vec3 up, vec3 fore, float sign_, float angle, float wrist,
                float flex, float size, bool hand) {
    vec3 elbow = (unitSide * (sign_ * cos(angle)) + up * sin(angle)) * .49;
    if (!hand) return elbow.xz * size;
    vec3 tip = unitSide * (sign_ * cos(wrist)) + up * sin(wrist) - fore * flex;
    return (elbow + .515 * tip).xz * size;
}
#ifdef STEERING_BANK
// Rotate the arm towards the bill, and the hand towards the tail.
// Each segment retains its length as it folds on the recovery stroke.
vec4 steeringWing(vec3 side, vec3 up, vec3 fore, float stroke, float wrist,
                  float reach, float sweep, float size) {
    vec3 arm = side * cos(stroke) + up * sin(stroke);
    vec3 hand = side * cos(wrist) + up * sin(wrist);
    vec3 knuckle = .49 * (arm * cos(reach) + fore * sin(reach));
    vec3 tip = knuckle + .515 * (hand * cos(sweep) - fore * sin(sweep));
    return vec4(knuckle.xz, tip.xz) * size;
}
#endif
void wingBeat(float beat, float driving, out float stroke, out float wrist, out float fold) {
    stroke = .113 + driving * sin(beat);
    wrist = stroke - .425 * driving * cos(beat + .21) - .147;
    fold = .072 + driving * .379 * smoothstep(-.51, 1., cos(beat + .13));
}
#ifdef SMALL_GROUP
vec3 scoutPose(vec3 rest, float region, vec3 h, float phaseTime, float beat, float driving,
               float bank, float stroke, float wrist, float fold) {
    float span = abs(rest.z);
    float shoulder = min(.405, max(0., span - .063));
    float hand = max(0., span - .468);
    float sideSign = sign(rest.z);
    float amplitude = .935 + .13 * h.y;
    float balance = .051 * sin(phaseTime * 2.18 + turn * h.z) + .073 * bank;
    float elbow = amplitude * stroke + sideSign * balance;
    float outer = amplitude * wrist + sideSign * balance;
    float sweep = fold * (.89 + .56 * h.z);
    float recovery = driving * cos(beat - .36);
    float curl = recovery * .54 * hand;
    float pitch = .099 - recovery * (.16 + .675 * span) + .038 * sin(beat);
    vec3 point = rest.xzy;
    if (region > .5) {
        float root = min(.063, span);
        vec2 section = rotate2(vec2(point.x - .087, point.z - .041), pitch * smoothstep(.04, .32, span));
        vec2 reach = vec2(shoulder * cos(elbow), shoulder * sin(elbow));
        reach += hand * vec2(cos(outer - curl) * cos(sweep), sin(outer - curl));
        vec2 thickness = rotate2(vec2(0., section.y), mix(elbow, outer, smoothstep(.354, .562, span)));
        point.x = .087 + section.x + .048 * span * cos(beat - .85) - sin(sweep) * cos(outer - curl) * hand;
        point.y = sideSign * (root + reach.x + thickness.x);
        point.z = .041 + reach.y + thickness.y;
        point = mix(rest.xzy, point, smoothstep(.04, .138, span));
    } else if (region < -.5) {
        float trim = smoothstep(.19, .57, -point.x);
        point.z += trim * (.038 * (driving * sin(beat + 1.23) - .71) + .26 * bank * point.y);
        point.y *= 1. + trim * (.64 * abs(bank) - .31 * driving);
    } else {
        float gaze = smoothstep(.121, .26, point.x);
        float yaw = .17 * sin(phaseTime * 1.46 + h.x * turn) + .14 * bank;
        float nod = -.031 - .062 * sin(phaseTime * 1.87 + h.z * turn);
        point.xy = vec2(.142, 0.) + rotate2(point.xy - vec2(.142, 0.), yaw * gaze);
        point.xz = vec2(.142, .044) + rotate2(point.xz - vec2(.142, .044), nod * gaze);
    }
    point.z -= .034 * driving * sin(beat - .2);
    return point;
}
#endif
vec2 flightExtent(vec2 corner, float size, float ventral, vec4 axis,
                  vec4 beak, vec4 left, vec4 right) {
    vec2 lead = abs(axis.zw);
    vec2 rise = abs(beak.zw);
    vec2 head = 1.15 * max(vec2(0.), corner * axis.zw) + .57 * rise;
    vec2 tail = 1.05 * max(vec2(0.), corner * axis.xy) + 1.12 * abs(beak.xy) + .12 * rise;
    vec2 body = max(head, tail) + .124 * size;
    vec4 joints = max(corner.xyxy * left, corner.xyxy * right);
    vec2 span = max(vec2(.0), max(joints.xy, joints.zw));
    float width = max(.185, .054 + .169 * ventral);
    vec2 wing = span + .15 * lead + .285 * rise + width * size;
    if (size > 8.) wing = max(wing, span + .46 * lead + .08 * rise + .077 * size);
    return min(vec2(size * 1.47 + 1.23), max(body, wing) + .625);
}
void main() {
    float id = float(gl_InstanceID);
#ifdef FLIGHT_KEYS
    vec3 h = aVariation;
#else
    vec3 h = vec3(rand(vec2(id * .53, uSeed.y)), rand(vec2(uSeed.x, id * .77)),
                  rand(vec2(.731 * id, uSeed.z)));
#endif
#ifdef STEERING_BANK
    bool live = int(uWind.y) == 9;
    if (live) h = aSculpture.xyz / 32767.;
#endif
    float t = uBand.x;
    if (int(uWind.y) == 4) {
        float wave = .517 * aFirst.x / 5500. + .128 * h.x - .491;
        if (uFlow.w > 2.5) wave = .94 * (h.x - .5) * uBand.w + .24 * (1. - h.y);
        t = freeze(t - wave);
    }
    float phaseTime = t - .5 * uFlow.w;
#ifdef STEERING_BANK
    vec3 absolutePosition = live ? aKey : course(t, h);
#else
    vec3 absolutePosition = course(t, h);
#endif
    vec3 p = absolutePosition - parallax(absolutePosition.y);
    float strength = 1. - uSilence;
#ifdef STEERING_BANK
    if (live) strength *= aLast.y / 32767.;
#endif
#ifdef PENUMBRA
    vec2 point = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.;
    sampleOffset = point * 1.93;
    if (int(uShape.x) == 7) strength = smoothstep(.89, 4.3, t * uBand.w - uShape.z * pow(h.x, .67));
    float area = (.842 + .31 * h.x) * square(uSeed.w);
    tint = smoothstep(screens - 26., screens + 81., vec4(p.y)) * (strength * .046 * area);
    gl_Position = vec4((beamAt(p) + sampleOffset / penumbraSize) * 2. - 1., .0, 1.);
#else
#ifndef SMALL_GROUP
    if (int(uWind.y) == 8 && id < uFlockView.x) {
        gl_Position = vec4(2., 2., 0., 1.);
        return;
    }
#endif
    vec2 at = cameraAt(project(p));
    vec2 allowance = max(vec2(.051), vec2(2.38 / max(.17, p.y)) / uView.zw);
    if (p.y < .3 || any(greaterThan(abs(at - .5), .5 + allowance))) {
        gl_Position = vec4(2., 2., 0., 1.);
        return;
    }
    vec3 speed, fwd, side;
    float bank;
#ifdef STEERING_BANK
    if (live) {
        speed = aFirst.xyz / 1024.;
        fwd = normalize(speed);
        side = normalize(vec3(-fwd.y, fwd.x, 0.));
        bank = aLast.x / 32767.;
    } else
#endif
    {
        vec3 behind = course(t - .086, h);
        vec3 ahead = course(t + .086, h);
        speed = (ahead - behind) / .172;
        vec3 acceleration = (ahead + behind - 2. * absolutePosition) / .007396;
        fwd = normalize(speed + vec3(1.5 * uBand.w, .26, 0.));
        side = normalize(vec3(-fwd.y, fwd.x, .00001));
        bank = clamp(atan(-dot(acceleration, side), max(5., 9.81 + acceleration.z)), -.97, .97);
    }
    vec3 vertical = cross(fwd, side);
    vec3 lateral = side * cos(bank) + vertical * sin(bank);
    vec3 axis = vertical * cos(bank) - side * sin(bank);
#if defined(STEERING_BANK) && !defined(SMALL_GROUP)
    wingLight = live ? catchLight(absolutePosition, p, axis, lateral, bank, h.z) : vec2(0.);
#endif
#ifdef SMALL_GROUP
    mat3 body = mat3(fwd, lateral, axis);
#endif
    vec2 viewDirection = (p - eye).xz / p.y;
    lateral.xz -= lateral.y * viewDirection;
    axis.xz -= axis.y * viewDirection;
    fwd.xz -= fwd.y * viewDirection;
    float frameSize = .554 * (.89 + .242 * h.x) * uSeed.w;
    if (int(uWind.y) == 1) frameSize = greatWingspan(h.x);
#ifdef STEERING_BANK
    // Allow for the shorter span of a folded wing.
    if (live) frameSize *= 1.065;
#endif
    float size = frameSize * lens * uPixels.y / (uView.w * p.y);
    float beat =
        turn * (phaseTime * (2.73 + 1.21 * h.y) + h.x) + .58 * sin(2.71 * phaseTime + turn * h.z);
#ifdef STEERING_BANK
    if (live) beat = aFirst.w / 4096.;
#endif
    float slow =
        .61 * sin(1.73 * phaseTime + turn * h.x) + .41 * cos(2.86 * phaseTime + h.y * turn);
    float driving = .816 - .704 * smoothstep(.19, .68, slow);
    float lift = 0.;
#ifdef STEERING_BANK
    float glide = 0.;
    if (live) {
        // Even in the same downdraft a few crows take a short stroke
        // to adjust their course while their neighbours ride the air.
        float descent = smoothstep(.5, 5., -speed.z + 1.45 * slow - 1.75 * h.z);
        float climb = smoothstep(.5, 4., speed.z);
        float correction = smoothstep(.1, .71, -slow + .38 * (h.z - .5));
        driving = mix(mix(driving, .84, .8 * climb), .07 + .12 * h.y + .57 * correction, descent);
        glide = 1. - smoothstep(.23, .78, driving);
        lift = mix(.16 * smoothstep(.18, .88, abs(bank)), .55, descent * glide);

        // Raise the breast on a strong stroke or in a descent so
        // the tips, bill and tail agree on the bird's angle to the air.
        float pitchUp = descent * (.11 + .11 * h.z) + .08 * driving;
        vec3 ahead = fwd * cos(pitchUp) + axis * sin(pitchUp);
        axis = axis * cos(pitchUp) - fwd * sin(pitchUp);
        fwd = ahead;
    }
#endif
    if (int(uWind.y) == 0 && int(uShape.x) != 7) {
        float rank = int(uShape.x) == 8 ? h.x : aFirst.x / 5500.;
        float wave = phaseTime * uWind.w - 8.46 * rank + .47 * aFirst.y / 5500.;
        lift = bell((wave + 1.83 * cos(uShape.y)) * .427) + .68 * bell((wave - 8.629) / 1.773);
        driving *= 1. - .767 * lift;
        beat += 2.76 * aFirst.w / 5500.;
    }
    float stroke, wrist, fold;
    wingBeat(beat, driving, stroke, wrist, fold);
#ifdef STEERING_BANK
    if (live) {
        // Each gliding bird holds its wrists at a different height.
        float angle = .54 * (h.y - .5) + .19 * slow;
        float camber = .14 + .22 * h.z;
        stroke += glide * (angle + camber);
        wrist += glide * (angle - camber);

        // Pass the wrists forward as the outer primaries lag.
        float recovery = driving * cos(beat - .36);
        float reach = .27 + .14 * h.y + .26 * recovery;
        float sweep = fold + .32 + .21 * h.z + .12 * sin(beat) * driving;
        float balance = .12 * bank + .11 * (h.y - h.z) + .08 * driving * sin(beat + h.z);
        wrist -= (.27 + .21 * h.x) * max(0., recovery);
        wingA = steeringWing(-lateral, axis, fwd, stroke - balance, wrist - balance,
                             reach, sweep, size);
        wingB = steeringWing(lateral, axis, fwd, stroke + balance, wrist + balance,
                             reach, sweep, size);
    } else
#endif
    {
        wingA = vec4(spreadWing(lateral, axis, fwd, -1., stroke, wrist, fold, size, false),
                     spreadWing(lateral, axis, fwd, -1., stroke, wrist, fold, size, true));
        wingB = vec4(spreadWing(lateral, axis, fwd, 1., stroke, wrist, fold, size, false),
                     spreadWing(lateral, axis, fwd, 1., stroke, wrist, fold, size, true));
    }
    spine = vec4(-.472 * fwd.xz, .426 * fwd.xz) * size;
#ifndef SMALL_GROUP
    bill = vec4(.094 * lateral.xz, .095 * axis.xz) * size;
    wingA.xy += spine.zw * .048;
    wingB.xy += spine.zw * .048;
    wingA.zw -= spine.zw * .113;
    wingB.zw -= spine.zw * .113;
#ifdef STEERING_BANK
    if (live) {
        // Fan the tail and trim it into the turn.
        float drop = .083 - .067 * driving * sin(beat + .7);
        spine.xy += size * (glide * (.056 * fwd.xz + .074 * bank * lateral.xz) - drop * axis.xz);
        bill.xy *= 1. + (.26 + .34 * h.y) * glide;
    }
#endif
#endif
    float ventral = abs(dot(axis, vec3(0., 1., .159)));
#ifdef STEERING_BANK
    if (live) {
        // A side-on crow still shows a broad wing on a strong stroke.
        // Use the projected area of the two arms to find their mean width.
        vec2 normal = vec2(-fwd.z, fwd.x);
        float face = abs(dot(normal, wingA.xy)) + abs(dot(normal, wingB.xy));
        ventral = mix(ventral, max(ventral, min(1., face / (.98 * size))), .67);
    }
#endif
    float sheen = .5 + .5 * sin(.54 * p.x + .061 * p.z + .71 * p.y + phaseTime * .54);
    float scaleDepth = 1.;
    if (int(uWind.y) == 1) scaleDepth = greatScale();
    if (int(uWind.y) == 2)
        scaleDepth = mix(1., plumeScale(), envelope(t, -17.3, -5.7, 5.8, 17.6));
    float fog = smoothstep(182., 1780., p.y * scaleDepth) * (.4 + uLight.w * .47);
    vec3 colour = mix(vec3(.022, .032, .054) + vec3(.013, .019, .022) * (sheen + ventral),
                      vec3(.181, .237, .312), fog);
    if (int(uWind.y) == 2) {
        float spark = bell((phaseTime - .68 - 1.81 * aFirst.x / 5500.) / .289);
        colour += vec3(.024, .261, .367) * spark * (.11 + .89 * h.y);
    }
    float dorsal = .21 + .79 * smoothstep(.087, .746, ventral);
    vec3 skyLight = mix(vec3(.171, .227, .337), vec3(.563, .35, .171), uLight.x);
    colour += skyLight * lift * dorsal * (.153 + .527 * sheen * sheen) * (.513 + .487 * uBeam.z);
    colour *= 1. - .65 * uLight.y;
    if (int(uWind.y) == 1) colour = greatPlumage(colour, p, t, ventral, sheen);
    if (int(uWind.y) == 8) colour = dawnPlumage(colour, t, h, ventral, sheen);
    if (int(uWind.y) == 7) {
        vec4 whale = aWhale / 28672.;
        float show = envelope(t, -8.97, -2.43, 2.73, 8.7);
        float farSide = smoothstep(-.06, .14, whale.z);
        float below = 1. - smoothstep(-.106, .04, whale.y);
        float pleat =
            sin(270. * whale.y + 31. * whale.x + 1.96 * cos(whale.x * 11.) + .18 * whale.z);
        float silver = .37 * farSide + .12 * below;
        if (whale.w > .5) silver += .18 + .12 * farSide;
        if (whale.w > .087 && whale.w < .19) silver += .139 + .104 * pleat;
        float gleam = bell((t - .23 + 5.73 * whale.x - .7 * whale.z) / 1.77);
        vec3 hue = mix(vec3(.367, .446, .556), vec3(.51, .361, .212), uLight.x * .87);
        colour += hue * silver * show * (.641 + .377 * gleam) * (.54 + .71 * sheen) *
                  (1. - .64 * uLight.y);
    }
    if (int(uShape.x) == 7) {
        float age = t * uBand.w - uShape.z * pow(h.x, .67);
        strength = smoothstep(-3.86, -1.13, age);
    }
    if (int(uWind.y) == 3) {
        float shore = smoothstep(4., 71., 14. - p.z + .103 * p.y);
        colour += vec3(.038, .049, .066) * shore * (.48 + .52 * sheen);
        float rim =
            bell((length((project(p) - vec2(-.084, .542)) / vec2(1.28, .85)) - .298) / .103);
        colour += vec3(.21, .138, .079) * rim * (.024 + .263 * sheen) * uShaft.y;
        if (uFlow.w > 1.5) {
            strength = envelope(t, -9.56, -4.24, 7.07, 12.2);
            strength *= smoothstep(8.92, 14.7, p.y);
            float light = sat(.37 + .58 * axis.z + .072 * sheen);
            colour = mix(vec3(.046, .061, .082), vec3(.194, .244, .316), light * .59);
            colour *= .597 + .347 * abs(lateral.z) + .151 * sheen;
            colour += vec3(.341, .18, .071) * rim * uShaft.y * (.17 + .49 * sheen);
            colour += vec3(.081, .109, .143) * smoothstep(29., 149., p.y);
            colour *= 1. - .633 * uLight.y;
        }
    }
    if (int(uWind.y) == 4 && uFlow.w > 2.5) {
        strength = envelope(uBand.x, -16.7, -8.3, 9.1, 16.87);
        float mist = smoothstep(41., 236., p.y);
        vec3 foglight = vec3(.493, .573, .689) * (1. - .677 * uLight.y);
        colour = mix(colour, foglight, .17 * mist + uStill * (.406 + .311 * mist));
    }
    if (int(uWind.y) == 5) {
        float corona = length((project(p) - uMoon.xy) / uMoon.w);
        float rim = bell((corona - .945) / .128) * envelope(t, -2.93, .57, 1.32, 3.71);
        colour += vec3(.351, .439, .57) * rim * (.027 + .91 * pow(sheen, 5.));
        colour += vec3(.051, .081, .127) * bell(corona / 1.51) * (.34 + .657 * ventral);
        if (uFlow.w > 3.5) {
            strength = envelope(t, -18.69, -9.47, 21.9, 29.48);
            float fill = .43 + .57 * sheen;
            colour = vec3(.019, .03, .061) * fill * (.81 + .62 * abs(lateral.z));
            colour += vec3(.22, .314, .412) * bell((corona - 1.) / .266) * .47 * fill;
            colour += vec3(.113, .148, .211) * smoothstep(45., 410., p.y);
            colour += vec3(.117, .157, .214) * (1. - smoothstep(1.4, 21., p.z)) * fill;
        }
    }
    if (int(uWind.y) == 6) {
        float waterline = 1. - smoothstep(0., 31., abs(p.z));
        float reflected = 1. - smoothstep(-9., 4., p.z);
        float wake = envelope(t, -12.53, -8.3, 5.3, 11.8);
        vec3 light = vec3(.54, .681, .763) * (.51 + .49 * sheen);
        light *= 1. - .61 * uLight.y;
        if (uFlow.w > .5) {
            colour = mix(colour, light, .27 * reflected + .65 * waterline);
            strength = wake * mix(1., .51, reflected);
        }
        colour += light * bell((t + 1.24 + 2.16 * aFirst.x / 5500.) / .317) * (.11 + .63 * h.y);
    }
#ifdef SMALL_GROUP
    vec3 point = scoutPose(aVertex, aFeather.x, h, phaseTime, beat, driving, bank, stroke, wrist,
                           fold);
    vec3 world = p + body * point * frameSize;
    vec2 xy = raster(project(world)) * 2. - 1.;
    float vane = aFeather.y;
    float edge = smoothstep(.34, .76, vane) * (.58 + .42 * sheen);
    edge *= .77 + .23 * cos(phaseTime + h.x * turn);
    vec3 rim = mix(vec3(.049, .064, .097), vec3(.081, .062, .044), uLight.x);
    vec3 velvet = colour * (.56 + .98 * vane);
    natural = vec4(velvet + rim * edge * (1. - .45 * uLight.y), world.y);
    translucence = strength;
    gl_Position = vec4(xy * world.y, world.y * .997 - 4., world.y);
#else
    tint = vec4(colour, (.97 - .179 * fog - .068 * h.y) * strength);
    joint = vec4(size, ventral, p.y, driving);
    vec2 vertex = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.;
    sampleOffset = vertex * flightExtent(vertex, size, ventral, spine, bill, wingA, wingB);
    gl_Position = vec4((at + sampleOffset / uPixels) * 2. - 1., 0., 1.);
#endif
#endif
}
