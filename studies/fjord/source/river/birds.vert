layout(location = 0) in vec4 aSculpture;
layout(location = 1) in vec4 aFirst;
layout(location = 2) in vec4 aLast;
layout(location = 5) in vec4 aWhale;
layout(location = 6) in vec4 aFace;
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
float figureScale(int kind) {
    return clamp(uView.z * (kind == 1 ? .628 : .701), .18, 1.);
}
vec2 socket(vec2 point) {
    return (point - vec2(.274, .0689)) / vec2(.0217, .0158);
}
vec3 unison(float t, vec4 shape) {
    vec3 p = shape.xyz;
    float depth = uBand.y;
    float scale = .251 + .008 * uWind.z;
    float sweep = .278 + .066 * sin(.56 * t + uWind.z);
    float attitude = .093 + .02 * cos(.637 * t);
    float offset = .009 * sin(.84 * t + .91);
    float side = sign(p.z);
    float span = abs(p.z);
    if (shape.w > .5) {
        float wave = t * .695 + .307 + uWind.z * .17;
        float bend = .119 * side;
        float shoulder = .355 * cos(wave) + bend + .117;
        float elbow = .356 * cos(wave - .327) + bend + .136;
        float tip = .385 * cos(wave - .744) + bend - .053;
        float lengthA = min(.348, span);
        float lengthB = clamp(span - .348, 0., .319);
        float lengthC = max(0., span - .667);
        float reach = lengthA * cos(shoulder) + lengthB * cos(elbow) + lengthC * cos(tip);
        float lift = lengthA * sin(shoulder) + lengthB * sin(elbow) + lengthC * sin(tip);
        float drive = sin(wave - .113);
        float feather = (shape.w - .791) / .027;
        if (shape.w > .74) {
            float flex = smoothstep(.487, 1.04, span);
            float split = (feather - 4.8) * .008 * flex;
            p.x *= 1. - .075 * flex;
            p.x -= .035 * flex * span;
            p.x += split;
            p.y += .047 * drive * flex + .016 * flex * sin(.427 * feather + t * .79);
        }
        p.x += (-.062 + .059 * drive - .061 * side) * span - .038 * span * span;
        p.z = side * reach;
        p.y += lift + (.267 - .093 * drive) * span * (p.x + .173 * span);
    } else if (shape.w > .19) {
        float spread = .607 + .113 * cos(.79 * t + .6);
        p.y += p.z * spread;
        p.z *= 1.071;
        p.x *= 1.097;
    }
    float head = .021 * smoothstep(.102, .265, p.x);
    float bill = smoothstep(.334, .497, p.x);
    float intent = envelope(t, -4.61, -1.68, 1.84, 4.52);
    float nod = .129 * intent * smoothstep(.12, .291, p.x);
    p.y += head - (.019 + .012 * intent) * bill * bill;
    p.y -= nod * (p.x - .274);
    p.y += .013 * intent * bell((p.x - .311) / .053) * smoothstep(.053, .126, p.y);
    p.x *= 1.069;
    p.x += .013 * bill;
    p.xy = rotate2(p.xy, attitude);
    p.xz = rotate2(p.xz, -sweep);
    p.y += offset;
    vec3 mark = vec3(.274 * 1.069, .0689 + .021, 0.);
    mark.xy = rotate2(mark.xy, attitude);
    mark.xz = rotate2(mark.xz, -sweep);
    mark.y += offset;
    vec2 d = p.xy - mark.xy * (1. + p.z * scale) / (1. + mark.z * scale);
    float focus = envelope(t, -3.46, -1.56, 1.26, 3.08);
    float brow = .43 * focus;
    vec2 opening = vec2(d.x, d.y + brow * d.x);
    vec2 axis = mix(vec2(1.), vec2(1.397, .475), focus);
    vec2 relative = opening / axis;
    float radius = sqrt(.000004 + dot(relative, relative));
    float gap = .0261 * focus;
    float clear = (sqrt(radius * radius + gap * gap) / radius - 1.) * bell(radius / .053);
    vec2 delta = clear * opening;
    delta.y -= brow * delta.x;
    p.xy += delta;
    vec2 orbit = socket(shape.xy);
    if (dot(orbit, orbit) < 1. && shape.w < .17) {
        vec2 pupil = vec2(.0081 + .0157 * orbit.x, .0037 + .0091 * orbit.y);
        pupil.y -= .343 * pupil.x;
        p.xy += (pupil - d - delta) * focus;
    }
    p = depth * scale * vec3(p.x, p.z, p.y);
    p += vec3(1.071 * sin(p.x * .071 + p.y * .09 + .895 * t),
              2.38 * sin(.07 * p.x + .11 * p.y - 1.34 * t),
              1.003 * cos(.086 * p.z + .062 * p.y + 1.23 * t));
    return p;
}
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
vec3 lunarCrossing(float t, vec4 seed, vec3 h, vec3 flight) {
    float direction = uBand.w;
    float u = seed.x;
    float pulse = t + .391 * u + .16 * seed.z;
    float enter = envelope(pulse, -16.2, -7.6, 6.74, 17.3);
    float spin = uSeed.z * .217 + .44 * direction * t;
    float stream = floor(4. * h.z);
    float spill = smoothstep(-.09 + .414 * stream, 4.92 + .836 * stream, pulse);
    float draw = smoothstep(-9.2, -.04, pulse);
    float roll = turn * h.x + .87 * u + spin + .24 * seed.y;
    float r = sqrt(h.y) * (.959 + .147 * seed.z);
    r *= 1. + .092 * sin(3. * roll + uShape.y + .74 * t) + .038 * seed.y;
    float tuft = pow(h.y, 5.) * (.75 + .64 * seed.x);
    r += tuft * (1.22 - .64 * draw);
    float bend = roll + .47 * sin(2. * roll + .27 * seed.z - .193 * t) + .62 * r;
    float angle = roll + .25 * sin(bend * .87 - .234 * t) + .28 * u + .209 * seed.w;
    angle += direction * (1.84 * spill - .317 * stream + .06 * seed.z);
    float trailing = 1. - draw;
    float radius =
        mix(r * (1. + trailing), .93 + .874 * stream + .31 * seed.z + .19 * seed.y, spill);
    float spread = 1. + .42 * trailing + .063 * sin(.71 * t + .67 * stream);
    float x = radius * cos(angle) * spread;
    float y = radius * sin(angle) * (.961 + .062 * sin(.343 * t));
    float b = .469 * (t - .939);
    x += direction * (b - .287 * tuft - .133 * sin(t * .57) + .057 * seed.y);
    y += .186 * sin(1.3 * u + .57 * t) + .47 * trailing;
    x += .32 * trailing * sin(roll + 2.87 * u + .17 * t);
    y += spill * (.079 * seed.y + .48 * u);
    float incoming = 1. - smoothstep(-8., -.83, t);
    float outgoing = smoothstep(3.1, 9.4, t);
    float ribbon = 1.37 * u + .42 * seed.y;
    x += direction * (1.73 * incoming * ribbon - .61 * outgoing * ribbon);
    y = mix(y, .39 * y + .56 + sin(2.47 * u + spin) * 1.12, incoming);
    y = mix(y, y * .73 + .76 * sin(spin + 3.6 * u), outgoing);
    float depth = uBand.y * (.531 + .52 * h.z) + 31. * seed.z + 22. * sin(spin + 3. * u);
    vec2 at = uMoon.xy + uMoon.w * vec2(x, y);
    vec3 path = vec3(at.x * depth / lens, depth, eye.z + (horizon - at.y) * depth / lens);
    path += vec3(.527, .823, .481) * sin(t * 1.46 + h * turn);
    return mix(flight, path, enter);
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

vec3 channel(float t, vec4 seed, vec3 h, vec3 background) {
    float wave = t + .38 * seed.y + .174 * seed.z;
    float weight = envelope(wave, -9.35, -2.15, 3.38, 12.41);
    float radial = h.y * h.y;
    float angle = turn * h.x + .197 * t * uBand.w + .76 * seed.x + .234 * sin(4.7 * h.z + .43 * t);
    angle += .34 * sin(angle * 2. + seed.z * .39 + t * .279) + .092 * seed.w;
    float layer = .201 + .846 * h.z;
    float y = uBand.y * layer;
    float progress = smoothstep(-4.63, 3.72, t);
    float bottom = smoothstep(.28, .966, -sin(angle));
    float part = smoothstep(-3.57, 2.76, t - .58 * seed.z);
    angle += bottom * part * .775 * tanh(cos(angle) * 5.46 + .67 * seed.y);
    float variation = .037 * sin(5. * seed.x + t * .38 + uShape.y) + .019 * seed.y;
    float r = (.084 + .09 * layer + .177 * progress + .467 * radial + variation) * y / lens;
    float swing = .877 + .094 * cos(t * .571 + 3. * angle);
    float frame = mix(.59, 1., smoothstep(.52, 1.41, uWorld.z));
    float x =
        1.49 * r * cos(angle) * frame + y * (-.107 + .035 * cos(2.41 * layer - .44 * t)) / lens;
    float middle = eye.z + (.228 + .019 * sin(.6 * t + seed.x)) * y / lens;
    float drop = r * sin(angle) * swing;
    float low = middle - (.51 + .82 * h.x);
    if (drop < 0.) drop = low * tanh(drop / low);
    vec3 goal = vec3(x, y, middle + drop);
    goal += vec3(.72, 1.18, .83) * sin(t * 1.59 + h * turn);
    goal.x += .064 * y * sin(cos(angle) * 2.38 + .31 * seed.x) * part * bottom;
    goal.y -= (.049 + .072 * h.y) * y * part * bottom;
    return mix(background, goal, weight);
}

vec3 corridor(float t, vec4 seed, vec3 h) {
    float focus = .5 + .5 * seed.x;
    float crossTime = -3.45 + 10.97 * focus + .342 * seed.y;
    float speed = uBand.z * (.86 + .31 * h.z);
    float y = 8.2 + speed * (crossTime - t);
    float angle = turn * h.x + uShape.y + .298 * t * uBand.w + .353 * sin(t * .49 + 3.28 * seed.z);
    float drift = .206 * sin(3.52 * angle + t * .57) + .147 * seed.w;
    float curve = angle + drift + .81 * seed.x;
    float ink = .39 + .61 * smoothstep(-.97, .18, cos(curve * 2.64 + t * .382 + uFlow.x * 1.41));
    float extent = .072 + .165 * h.y * h.y + .016 * seed.y + .061 * ink;
    float radius = 3.26 + 2.7 * h.y + extent * max(0., y);
    float frame = mix(.63, 1., smoothstep(.54, 1.43, uWorld.z));
    float x = radius * cos(curve) * 1.34 * frame +
              (-.119 + .028 * sin(2.65 * focus - .57 * t)) * y / lens;
    float middle = eye.z + y * .081;
    float drop = radius * sin(curve) * .771;
    float floorHeight = max(2.2, middle - .76);
    if (drop < 0.) drop = floorHeight * tanh(drop / floorHeight);
    float lift = .216 * sin(t * 2.16 + h.x * turn);
    float toward = smoothstep(-9.66, -2.24, t - .38 * seed.z);
    vec3 start =
        vec3(y * (-.271 + .059 * t + .147 * seed.x) * uBand.w, y, 5.3 + y * (.169 + .04 * seed.y));
    return mix(start, vec3(x, y, middle + drop + lift), toward);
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

vec3 course(float seconds, vec3 h) {
    int kind = int(uWind.y);
    float depth = uBand.y;
    float seed = uShape.y;
    float glide = uBand.w;
    float q = seconds;
    float t = q * uWind.w;
    vec4 first = aFirst / 5500., last = aLast / 5500.;
    if (int(uShape.x) == 8) return rollingFront(q, first, h);
    if (int(uShape.x) == 7) return overCape(t, first, h);
    if (kind == 7) return breach(t, h);
    if (kind == 8) return awaken(t, h);
    if (uFlow.w > 3.5) return transit(t, first, h);
    if (uFlow.w > 2.5) return driftPast(t, first, h);
    if (uFlow.w > 1.5) return corridor(t, first, h);
    float gap = first.y * .417 + .63 * first.w + .52 * first.x;
    float f = kind == 0
                  ? 0.
                  : smoothstep(-7.6, -1.86, t - gap) * (1. - smoothstep(2.13 + gap * .42, 8.37, t));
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
    float pan = 0.;
    vec3 goal = vec3(0.);
    if (kind == 1) {
        goal = unison(t, aSculpture / 28000.);
        height = mix(height, .336, smoothstep(-14., -3., t) * (1. - smoothstep(3., 14., t)));
        pan = depth * .021;
    } else if (kind == 2) {
        goal = feather(t, first, h);
    } else if (kind >= 3)
        f = 0.;
    float lateral = uBand.z * q;
    if (kind == 1) lateral += 122. * smoothstep(3.2, 16.4, q);
    vec3 p = mix(freeFlight, goal, f);
    float eddy = sin(t * .194 + seed + .69 * h.z);
    p.y += depth + 19. * eddy * (1. - .64 * f);
    p.x = glide * (pan + p.x + lateral);
    if (kind == 1 || kind == 2) {
        float span = figureScale(kind);
        float enter = envelope(t, -17.3, -5.7, 5.8, 17.6);
        float portrait = 1. - smoothstep(.64, 1.56, uView.z);
        float depthScale = mix(1., 1. / span, enter);
        p.y *= depthScale;
        if (kind == 2) {
            p.xz = rotate2(p.xz, .58 * portrait * enter);
            height = mix(height, .347, portrait * enter);
        } else {
            p.x -= .121 * glide * mixedPanels(uView.z / uView.w) * enter * p.y / lens;
        }
        p.x += enter * portrait * uView.x * p.y / lens;
    }
    p.z += eye.z + height * p.y / lens;
    p += vec3(.82, .91, .677) * sin(t * vec3(1.66, 1.91, 2.083) + h * turn * 2.5);
    p.z = 5.98 + log(1. + exp(min((p.z - 5.98) / 3.4, 18.))) * 3.4 + max(p.z - 5.98 - 61.2, 0.);
    if (kind == 3) return channel(t, first, h, p);
    if (kind == 5) return lunarCrossing(t, first, h, p);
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
void main() {
    float id = float(gl_InstanceID);
    vec3 h = vec3(rand(vec2(id * .53, uSeed.y)), rand(vec2(uSeed.x, id * .77)),
                  rand(vec2(.731 * id, uSeed.z)));
    float t = uBand.x;
    if (int(uWind.y) == 4) {
        float wave = .517 * aFirst.x / 5500. + .128 * h.x - .491;
        if (uFlow.w > 2.5) wave = .94 * (h.x - .5) * uBand.w + .24 * (1. - h.y);
        t = freeze(t - wave);
    }
    float phaseTime = t - .5 * uFlow.w;
    vec3 absolutePosition = course(t, h);
    vec3 p = absolutePosition - parallax(absolutePosition.y);
#ifdef PENUMBRA
    vec2 point = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.;
    sampleOffset = point * 1.93;
    float clear = 1. - uSilence;
    if (int(uShape.x) == 7) clear = smoothstep(.89, 4.3, t * uBand.w - uShape.z * pow(h.x, .67));
    float area = (.842 + .31 * h.x) * square(uSeed.w);
    tint = smoothstep(screens - 26., screens + 81., vec4(p.y)) * (clear * .046 * area);
    gl_Position = vec4((beamAt(p) + sampleOffset / penumbraSize) * 2. - 1., .0, 1.);
#else
    vec2 at = cameraAt(project(p));
    vec2 allowance = max(vec2(.051), vec2(2.38 / max(.17, p.y)) / uView.zw);
    if (p.y < .3 || any(greaterThan(abs(at - .5), .5 + allowance))) {
        gl_Position = vec4(2., 2., 0., 1.);
        return;
    }
    vec3 behind = course(t - .086, h);
    vec3 ahead = course(t + .086, h);
    vec3 speed = (ahead - behind) / .172;
    vec3 acceleration = (ahead + behind - 2. * absolutePosition) / .007396;
    vec3 fwd = normalize(speed + vec3(1.5 * uBand.w, .26, 0.));
    vec3 side = normalize(vec3(-fwd.y, fwd.x, .00001));
    float bank = clamp(atan(-dot(acceleration, side), max(5., 9.81 + acceleration.z)), -.97, .97);
    vec3 vertical = cross(fwd, side);
    vec3 lateral = side * cos(bank) + vertical * sin(bank);
    vec3 axis = vertical * cos(bank) - side * sin(bank);
#ifdef SMALL_GROUP
    mat3 body = mat3(fwd, lateral, axis);
#endif
    vec2 viewDirection = (p - eye).xz / p.y;
    lateral.xz -= lateral.y * viewDirection;
    axis.xz -= axis.y * viewDirection;
    fwd.xz -= fwd.y * viewDirection;
    float frameSize = .554 * (.89 + .242 * h.x) * uSeed.w;
    if (int(uWind.y) == 1) frameSize = .621 * (.881 + .242 * h.x) * (.937 + .067 * uSeed.w);
    float size = frameSize * lens * uPixels.y / (uView.w * p.y);
    float beat =
        turn * (phaseTime * (2.73 + 1.21 * h.y) + h.x) + .58 * sin(2.71 * phaseTime + turn * h.z);
    float slow =
        .61 * sin(1.73 * phaseTime + turn * h.x) + .41 * cos(2.86 * phaseTime + h.y * turn);
    float driving = .816 - .704 * smoothstep(.19, .68, slow);
    float lift = 0.;
    if (int(uWind.y) == 0 && int(uShape.x) != 7) {
        float rank = int(uShape.x) == 8 ? h.x : aFirst.x / 5500.;
        float wave = phaseTime * uWind.w - 8.46 * rank + .47 * aFirst.y / 5500.;
        lift = bell((wave + 1.83 * cos(uShape.y)) * .427) + .68 * bell((wave - 8.629) / 1.773);
        driving *= 1. - .767 * lift;
        beat += 2.76 * aFirst.w / 5500.;
    }
    float stroke = .113 + driving * sin(beat);
    float wrist = stroke - .425 * driving * cos(beat + .21) - .147;
    float fold = .072 + driving * .379 * smoothstep(-.51, 1., cos(beat + .13));
    wingA = vec4(spreadWing(lateral, axis, fwd, -1., stroke, wrist, fold, size, false),
                 spreadWing(lateral, axis, fwd, -1., stroke, wrist, fold, size, true));
    wingB = vec4(spreadWing(lateral, axis, fwd, 1., stroke, wrist, fold, size, false),
                 spreadWing(lateral, axis, fwd, 1., stroke, wrist, fold, size, true));
    spine = vec4(-.472 * fwd.xz, .426 * fwd.xz) * size;
#ifndef SMALL_GROUP
    bill = vec4(.094 * lateral.xz, .095 * axis.xz) * size;
    wingA.xy += spine.zw * .048;
    wingB.xy += spine.zw * .048;
    wingA.zw -= spine.zw * .113;
    wingB.zw -= spine.zw * .113;
#endif
    float ventral = abs(dot(axis, vec3(0., 1., .159)));
    float sheen = .5 + .5 * sin(.54 * p.x + .061 * p.z + .71 * p.y + phaseTime * .54);
    float scaleDepth = (int(uWind.y) == 1 || int(uWind.y) == 2)
                           ? mix(1., figureScale(int(uWind.y)), envelope(t, -17.3, -5.7, 5.8, 17.6))
                           : 1.;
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
    if (int(uWind.y) == 1) {
        vec2 iris = socket(aSculpture.xy / 28000.);
        float focus = envelope(t, -1.73, -.74, .64, 1.47);
        vec2 glint = iris - vec2(-.34 * uBand.w + .313 * t, .29);
        float flash = 1.571 * ellipse(glint / vec2(.395, .426)) * (ventral + .34 * sheen);
        colour = mix(colour, .224 * colour + vec3(.798, .898, 1.) * flash,
                     focus * (1. - smoothstep(.57, 1.21, length(iris))));
    }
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
    float strength = 1. - uSilence;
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
    float span = abs(aVertex.z);
    float shoulder = min(span, .465);
    float hand = max(0., span - shoulder);
    float tip = hand * hand * driving * .435 * cos(beat - .35);
    vec3 point = aVertex.xzy;
    if (aFeather.x > .5) {
        point.y = sign(aVertex.z) * (cos(stroke) * shoulder + cos(wrist) * hand * cos(fold));
        point.z += sin(stroke) * shoulder + sin(wrist) * hand - tip;
        point.x += .043 * span * cos(beat - .85) - fold * hand;
    } else if (aFeather.y > .86)
        point.z -= .054 * driving * sin(beat);
    point.z -= .037 * driving * sin(beat - .2);
    vec3 world = p + body * point * frameSize;
    vec2 xy = raster(project(world)) * 2. - 1.;
    natural = vec4(colour * (.864 + .493 * aFeather.y), world.y);
    translucence = strength;
    gl_Position = vec4(xy * world.y, world.y * .997 - 4., world.y);
#else
    tint = vec4(colour, (.97 - .179 * fog - .068 * h.y) * strength);
    joint = vec4(size, ventral, p.y, driving);
    vec2 vertex = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.;
    sampleOffset = vertex * (size * 1.47 + 1.23);
    gl_Position = vec4((at + sampleOffset / uPixels) * 2. - 1., 0., 1.);
#endif
#endif
}
