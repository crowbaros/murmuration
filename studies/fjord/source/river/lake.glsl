// The reflection plate ends at the upper ledge. Intersect each wave's
// reflected ray with the lower drop behind the mouth of the ravine.
float lowerReflection(vec2 p, vec2 q, float range) {
    const float depth = 1760.;
    if (uFalls.w >= 1. || range >= depth || abs(p.x - .526) > .108) return .0;
    float height = (horizon - q.y) * (depth - range) / lens;
    float drop = max(.0, 34. - height);
    float fall = min(lowerDropTime, (sqrt(2.64 * 2.64 + 19.62 * drop) - 2.64) / 9.81);
    float spread = square(fall / lowerDropTime);
    float east = mix(q.x, p.x, range / depth) * (depth / lens);
    vec2 pulse = runoffAt(upperDropTime + rapidsTime + fall);
    float axis = 326.86 - 2.24 * fall + spread * (2.64 * uCoast.z + 1.79 * pulse.y);
    float width = 3.42 + 2.34 * spread + 2.18 * pulse.x;
    float water = bell((east - axis) / width);
    float edge = smoothstep(.0, 5., height) * (1. - smoothstep(32., 53., height));
    float flux = (.17 + .47 * uCoast.x) * (1. + 1.13 * pulse.x);
    return water * edge * flux * (1. - uFalls.w);
}
vec4 glint(vec2 p, vec2 slope, float rough, float range) {
    float h = p.y - horizon;
    vec3 n = normalize(vec3(slope, 1.));
    vec3 incident = normalize(vec3(p.x, lens, -h));
    vec3 beam = reflect(incident, n);
    vec2 q = vec2(0., horizon) + lens * vec2(beam.x, -max(.0001, beam.z)) / beam.y;
    // The shared silhouette has no depth channel. Take the low
    // reflections at the inlet bank and the high ones at the far bank.
    // The eye, wave and reflected ray then give the bird's screen position.
    float depth = mix(545., 695., smoothstep(.074, .22, horizon - q.y));
    float crossing = sat(range / max(1., depth - parallax(depth).y));
    vec2 projected = riverAt(mix(q, p, crossing));
    float lit = smoothstep(.012, .069, horizon - q.y);
    float lower = lowerReflection(p, q, range);
    q.y = min(q.y, .724);
    vec2 ref = .5 + (q - vec2(0., horizon - 252. / 1350.)) * 1350. / vec2(7680., 792.);
    vec3 reflection = textureLod(uWater, ref, rough).rgb;
#ifdef SEASONAL
    reflection = seasonalReflection(reflection, q, rough + .58);
#endif
    reflection += vec3(.633, .732, .846) * lower;
    vec4 rocks = headland(q, 1., rough + .58);
    vec4 west = lowerRidges(q, 1., rough + .58);
#ifdef SEASONAL
    vec2 cape = plane(q, capeDepth, 1.);
    cape.x -= leaderBend(cape);
    rocks = seasonalPlane(rocks, cape, capeDepth, rough + .58);
    west = seasonalPlane(west, plane(q, spurDepth(q), 1.), spurDepth(q), rough + .58);
#endif
    reflection = mix(reflection, vec3(.0), west.a) + west.rgb;
    reflection = mix(reflection, vec3(.0), rocks.a) + rocks.rgb;
    if (uFalls.w > .0) {
        vec2 axis = riverPlate(q);
        axis.y += 2. * (uFalls.z - eye.z) * lens * uFalls.w / 2101.;
        vec2 sky = .5 + (axis - vec2(0., horizon - 252. / 1350.)) * 1350. / vec2(7680., 792.);
        vec3 valley = textureLod(uWater, sky, rough).rgb;
#ifdef SEASONAL
        valley = seasonalReflection(valley, axis, rough + .58);
#endif
        vec2 above = q + vec2(0., 2. * uFalls.z * lens / max(15., -42. - uFalls.y));
        vec2 at = peaksAt(above);
        float margin = max(abs(at.x - .5), abs(at.y - .5));
        vec4 rock = textureLod(uPeaks, at, 0.);
        float depth = cliffDepth(rock.a);
        vec3 hit = uFalls.xyz + vec3(above.x / lens, 1., (horizon - above.y) / lens) * depth;
        float height = (horizon - q.y) * (-44. - uFalls.y) / lens - uFalls.z;
        float centre = uFalls.x + q.x * (-44. - uFalls.y) / lens + 23.14;
        float white = bell((centre - .127 * (height - 34.)) / (3.74 + 11. * h));
        float spray = white * bell((height - 22.) / 24.);
        vec3 pool = 1.47 * rock.rgb + vec3(.34, .394, .45) * spray * (1. - .73 * uLight.y);
        float shore = (1. - smoothstep(.416, .499, margin)) * ridgeCover(hit) * step(.001, rock.a);
        vec3 reflected = mix(valley, pool, shore);
        reflection = mix(reflection, reflected, behindRiver(759.));
    }
    float edge = 1. - sat(dot(-incident, n));
    float fresnel = .019 + .981 * pow(edge, 5.);
    float valley = ellipse((q - vec2(-.126, .655)) / vec2(.27, .154));
    vec3 c = reflection * (.313 + .473 * fresnel) * vec3(.949, .978, 1.);
    c += valley * reflection * vec3(.177, .112, .076) * (.69 + uLight.x);
    c = mix(c * .421, c, lit);
    c += vec3(.015, .037, .063) * .126;
    float shade = 0.;
    if (all(greaterThan(projected, vec2(.0))) && all(lessThan(projected, vec2(1.)))) {
        shade = textureLod(uFlock, projected, 1.27 + pitch() * .57).a;
        shade *= smoothstep(.0, .016, beam.z) * (1. - smoothstep(.77, 1., crossing));
    }
    return vec4(c, shade);
}
float rings(vec2 p, vec2 slope) {
    if (uInversion.y < .001 || p.y < .775 || p.y > .959 || abs(p.x) > .91) return 0.;
    vec2 air = weather(vec3(p * vec2(3.97, 19.), uVeil.z)) - .5;
    vec2 loc = p + vec2(.009, .0047) * air + vec2(.072, .051) * slope;
    float wake = 0.;
    for (int i = 0; i < 21; i++) {
        float j = float(i);
        vec2 seed = vec2(j, uInversion.w);
        float u = 2. * rand(seed + .71) - 1.;
        float variation = rand(seed + 43.17);
        float birth = -2.79 - 2.54 * u + .87 * sin(j * 4.33 + uInversion.w);
        float age = uInversion.x - birth;
        if (age <= .0 || age > 5.7) continue;
        float side = uInversion.z;
        float x = (.552 * u + .036 * (birth - .51) + .038 * sin(j * 2.52)) * side;
        vec2 centre = vec2(x, .806 + .015 * variation + .002 * age);
        vec2 q = (loc - centre) * vec2(1., 5.81 + variation * 5.4);
        float radial = length(q);
        float band = .0028 + max(.001, 2. * uView.w / uPixels.y);
        float radius = age * (.008 + .015 * variation);
        float crest = bell((radial - radius) / band) + .57 * bell((radial - .59 * radius) / band);
        float glow = ellipse(q / vec2(.025, .043)) * bell((age - .21) / .482);
        float fragments = sat(.43 + .952 * air.x + .217 * air.y);
        float strength = smoothstep(.0, .67, age) * (1. - smoothstep(1.19, 5.6, age));
        wake += fragments * (.194 * strength * crest + .434 * glow);
    }
    return min(.52, wake) * uInversion.y;
}

vec3 reflection(vec2 p, vec3 c, vec2 slope, float h, float coastShadow) {
    float reach = smoothstep(.015, .119, h);
    float night = uLight.y;
    vec2 light = afternoon(p);
    float axis = p.x + .146 + .188 * (.5 - uCoast.w);
    float flicker = smoothstep(-.015, .039, slope.y + .007 * slope.x);
    float wake = bell((axis + 2.7 * slope.x) / (.081 + .417 * h));
    c += vec3(.29, .155, .068) * (.53 + .47 * reach) * uCoast.y * wake * (.18 + flicker);
    c += vec3(.097, .048, .024) * light.y * (.24 + .76 * flicker);
    if (uSun.z > .001) {
        float path = p.x - uSun.x;
        float bloom = bell(path / (.137 + .367 * h));
        float splinters = bell((path + 2.85 * slope.x) / (.023 + .209 * h));
        float fleck = smoothstep(-.009, .043, slope.y - .042 * h);
        vec3 day = eveningLight();
        c += day * (bloom * .102 + splinters * (.136 + .486 * fleck * fleck)) * uSun.z *
             (.37 + .63 * reach);
        c *= mix(vec3(1.), vec3(1.151, 1.023, .947), uSun.z);
        c = shoulder(c);
    }
    float offset = p.x - uMoon.x;
    float road = bell((offset + 3.91 * slope.x) / (.027 + .361 * h));
    float mist = bell(offset / (.043 + .74 * h));
    float shine = smoothstep(-.009, .033, slope.y + .173 * slope.x);
    float opening = (1. + .813 * uOrbit.z) * (1. - .689 * uOrbit.w);
    float pathLight = (.51 + .49 * reach) * smoothstep(.007, .071, h);
    float facets = (.088 * road + .14 * mist) * shine + (.33 * mist + .611 * road) * shine * shine;
    vec3 blue = vec3(.499, .651, .887);
    c += blue * (.063 * mist + facets) * uMoon.z * night * pathLight * opening;
    float pearl = blueHour() * (.42 + .58 * uLight.x);
    float spray = .057 + .716 * h;
    float gap = bell((p.x + .132 + 4.89 * slope.x) / (spray + .011));
    float nearGlow = bell((p.x + .115 + 2.57 * slope.x) / (.318 + .922 * h));
    float arc = smoothstep(-.016, .045, slope.y - h * .061);
    float rill = smoothstep(-.009, .019, slope.y + .201 * slope.x);
    float path = (.008 + .657 * arc * arc + .102 * rill) * nearGlow;
    float gloss = (.013 + .39 * arc + .219 * rill) * gap;
    vec3 coast = vec3(.536, .688, .849);
    vec3 sky = mix(coast, vec3(.977, .793, .551), nearGlow);
    float sheen = (.159 + .171 * uLight.x) * smoothstep(.019, .043, slope.y);
    float broken = bell((p.x - .22 + .044 * uCoast.z) / .83);
    float far = .093 * smoothstep(-.013, .021, slope.y);
    float inside = 1. - .81 * coastShadow;
    c += coast * inside * broken * (sheen + .036 + far) * (.14 + .91 * pearl) *
         (.22 + .78 * reach) * (1. - uLight.y);
    c += vec3(.267, .347, .556) * uMoon.z * night * inside * reach * (.048 * rill + .034 * arc);
    c += sky * pearl * (path + gloss) * (.619 + .381 * reach);
    c += coast * pearl * (.061 + .167 * arc + .051 * rill) * (.351 + .649 * reach) * nearGlow;
    if (uShaft.y > .0001) {
        float x = p.x + .145 - .038 * (uShaft.w - .5);
        float z = bell(x / (.064 + .479 * h));
        float rim = bell((x + 2.68 * slope.x) / (.011 + .192 * h));
        float sparks = smoothstep(-.002, .032, slope.y + .002 - .067 * h);
        float cool = smoothstep(.32, .89, night);
        float path = .182 * z + rim * (.134 + .728 * sparks * sparks) * passageSun(cool);
        vec3 tint = mix(vec3(.989, .641, .38), vec3(.579, .733, .928), cool);
        c += tint * uShaft.y * path * (.718 + .396 * reach);
    }
    float trace = rings(p, slope);
    return c + vec3(.714, .87, .94) * trace * (1. - .626 * night);
}

float rocksFromHere(vec2 p, float near) {
    vec2 above = vec2(p.x, 2. * horizon - p.y);
    float a = headland(above, 1., 3.9 + near * 1.94).a;
    float b = lowerRidges(above, 1., 3.9 + near * 1.94).a;
    return max(.856 * a, .217 * b);
}
uniform vec4 uDrizzle;
float rippleWidth(vec3 span, vec2 radial) {
    return length(vec2(dot(radial, span.xy), radial.x * span.z));
}

vec3 raindrops(vec2 xy, vec3 span, vec2 time, float scale) {
    float rain = uLight.z;
    vec2 gridPoint = xy * scale;
    vec2 key = floor(gridPoint - .5);
    vec3 result = vec3(0.);
    for (int i = 0; i < 4; i++) {
        vec2 tile = key + vec2(i & 1, i >> 1);
        float tick = 3. * time.x + rand(tile + 71.2);
        float event = mod(3. * time.y + floor(tick), 12288.);
        vec2 id = mod(tile + vec2(event, mod(event, 31.) * 17.), 241.);
        float chance = rand(id + 41.);
        float weight = smoothstep(chance - .18, chance + .18, 1.23 * rain);
        if (weight < .002) continue;
        vec2 site = tile + .013 + .974 * vec2(rand(id + .27), rand(id + 13.));
        vec2 d = gridPoint - site;
        float age = fract(tick);
        float radius = age * (.45 - .097 * chance);
        float r = length(d);
        if (abs(r - radius) > .185) continue;
        float width = .012 + .017 * age;
        float band = max(width, rippleWidth(span, d) / (.073 + r) * scale * .71);
        float loss = width / band;
        float arc = (r - radius) / band;
        float crest = bell(arc);
        float hollow = bell(arc + 1.97);
        float wave = crest - .8 * hollow + .554 * bell(arc + 3.84);
        float pulse = smoothstep(.0, .074, age) * (1. - smoothstep(.193, .995, age));
        float flicker = ellipse(d / .037) * bell((age - .058) / .037);
        vec2 normal = d / max(.003, r);
        float amount = weight * pulse * loss;
        result.xy += normal * wave * amount;
        result.z += amount * (.56 * crest + .182 * hollow + .72 * flicker);
    }
    return result;
}
vec2 flicks(vec2 xy, float footprint) {
    float lod = log2(max(1., footprint * 215.));
    vec2 a = textureLod(uGust, xy * vec2(.533, .274) + uShortSwell.yx, lod).gb - .5;
    vec2 b = textureLod(uGust, xy * vec2(1.473, .892) + uShortSwell.zw, lod + 1.12).rg - .5;
    return vec2(a.x - .81 * b.y, a.y + .68 * b.x) * vec2(.024, .048);
}

// Cat's paws. The wind reaches some stretches of water before others.
// Break up the advancing edge with finer, longer streaks down the inlet.
vec2 windOnWater(vec2 xy, float footprint) {
    // Crossfade two fields when the wind turns. Reversing a texture
    // clock would make every patch jump to a different place.
    vec3 field = vec3(xy * vec2(.0012, .0027), .521) + vec3(.0, uAir.z, uVeil.w);
    vec2 east = weather(field + vec3(uVeil.x, .0, .0));
    vec2 west = weather(field + vec3(uVeil.y, .0, .4));
    vec2 broad = mix(west, east, smoothstep(-.16, .16, uCoast.z)) - .5;
    vec2 line = xy + vec2(7.2 * broad.y, 3.9 * broad.x);
    vec3 at = vec3(line * vec2(.0032, .013), .782) + vec3(uAir.y, uVeil.z, uFront.x);
    vec2 streak = (weather(at) - .5) * (1. - smoothstep(.43, 2.86, footprint));
    float d = dot(xy, uGustFront.xy) + uGustFront.z + 1.24 * broad.x + .59 * streak.y;
    float front = uGustFront.w * bell(d);
    float ridge = .86 * broad.x + .36 * broad.y + .38 * streak.x;
    float ripples = smoothstep(-.16, .18, ridge + .131 * front);
    return vec2(ripples - .5, front * (.39 + .61 * ripples));
}

vec4 furrow(vec2 xy, vec3 span) {
    if (uBrush.y == 0. || any(greaterThan(abs(xy - uBrush.zw), vec2(3.1, 2.7)))) return vec4(.0);
    vec4 relief = vec4(.0);
    for (int i = 0; i < 13; i++) {
        float f = (float(i) + .5) / 13.;
        float t = strokeAt(f);
        float age = uBrush.x - t;
        if (age <= .0 || age > 2.67) continue;
        vec2 diff = xy - pointOfContact(t);
        float r = length(diff);
        float radius = .019 + .621 * age;
        if (r > radius + .12 + length(span)) continue;
        float press = sin(f * pi);
        vec2 normal = diff / max(.002, r);
        float band = .018 + .012 * age;
        float width = sqrt(band * band + square(.511 * rippleWidth(span, normal)));
        float k = (r - radius) / width;
        float crest = bell(k);
        float trough = bell(k + 1.96);
        float ripple = crest - .73 * trough + .41 * bell(k + 3.88);
        float wake =
            smoothstep(.0, .025, age) * exp(-1.32 * age) * (.2 + .8 * press) * (band / width);
        wake *= 1. - smoothstep(1.55, 2.65, age);
        relief.xy += normal * ripple * wake;
        relief.z += wake * (crest + .26 * trough);
        relief.w += ellipse(diff / vec2(.082, .101)) * press * bell((age - .061) / .145) *
                    smoothstep(.0, .016, age);
    }
    return relief;
}

// A train is the gradient of four travelling height waves. Project each
// wave vector onto the long axis of a pixel on the water before taking
// the gradient. At grazing angles one scanline can span several crests.
vec2 train(vec2 xy, vec3 span, vec4 kx, vec4 ky, vec4 height, vec4 cycles) {
    vec4 step = kx * span.x + ky * span.y;
    vec4 side = kx * span.z;
    // The sign of k.x times the clock direction marks westbound waves.
    // Trade their energy as the wind turns without reversing the phases.
    vec4 strength = 1. - .28 * uCoast.z * sign(kx * cycles);
    vec4 weight = height * strength * exp(-.171 * (step * step + side * side));
    vec4 wave = weight * cos(kx * xy.x + ky * xy.y + turn * uShortSwell.zwzw * cycles);
    return vec2(dot(wave, kx), dot(wave, ky));
}

vec2 gravityWaves(vec2 xy, vec3 span) {
    vec2 tile = vec2(68., 323.);
    // Measure the footprint in texels on the 768-square slope map.
    float lod = log2(max(3., 768. * length(span / tile.xyx)));
    vec3 swell = textureLod(uGust, xy / tile + 4. * uLightSwell.xy, lod).rgb - .5;
    vec3 crossing = textureLod(uGust, xy / (tile * .66) + 7. * uLightSwell.zw, lod + .57).bgr - .5;
    vec2 flow = vec2(swell.y + .47 * crossing.z, crossing.y + .58 * swell.z);
    float broken = clamp(1. + 2.8 * swell.x + 1.9 * crossing.x, .37, 1.5);
    vec2 q = xy + 3.2 * flow;
    vec2 roll = train(q, span,
                      vec4(.527, -.764, .891, -1.152), vec4(.435, .694, .911, 1.117),
                      vec4(.0031, .0028, .0026, .0024), vec4(6., 9., -8., 11.));
    roll += train(xy + 2.13 * flow.yx, span,
                  vec4(-2.193, 1.613, -2.827, 3.516), vec4(1.328, 1.766, 2.281, 2.67),
                  vec4(.0019, .0018, .00136, .00119), vec4(10., 12., 13., -16.));
    roll += train(xy - 1.1 * flow, span,
                  vec4(-4.117, 5.972, 7.68, -8.36), vec4(3.012, 3.721, 4.617, 5.33),
                  vec4(.00094, .00073, .00061, .00048), vec4(15., 21., -19., 25.));
    // Short, oblique crests break up the long bands between the rocks.
    // Out on the inlet most of these are too small to resolve.
    roll += train(xy + .25 * flow, span,
                  vec4(-25.39, 34.28, 51.61, -64.91), vec4(9.4, 12.62, 13.23, 17.17),
                  vec4(.00089, .00068, .00047, .00037), vec4(-37., -51., 52., -65.)) *
            (.28 + .72 * uShallows.x);
    // Steeper facets in a short cross sea.
    vec2 chopScale = vec2(38., 158.);
    float curl = log2(max(1.8, 768. * length(span / chopScale.xyx)));
    vec3 peaks = textureLod(uGust, xy / chopScale + 4. * uShortSwell.xy, curl).rgb - .5;
    vec2 crests = vec2(peaks.y + .42 * peaks.z, peaks.x - .58 * peaks.y);
    return roll * broken + crests * vec2(.092, .139) + vec2(.087, .112) * vec2(
        swell.y + .53 * crossing.y, swell.z + .61 * crossing.x);
}

// Unresolved capillary waves scatter the reflected ray. Keep a centred,
// symmetric set of directions instead of sampling a different handful
// of tiny crests on every camera move.
const vec2 facet[7] = vec2[7](
    vec2(.0), vec2(.34, 1.62), vec2(-.34, -1.62),
    vec2(1.57, -.37), vec2(-1.57, .37), vec2(.93, .91), vec2(-.93, -.91)
);

// The next ray of this pixel, on the same wide film. Use world time,
// including for a seek or a single still. No history travels between views.
uniform vec4 uWaveView;
uniform vec4 uWaveTravel;
vec2 waterSweep(vec2 p, float h, vec2 xy, float shoal) {
    vec2 pan = uWaveView.xy + (p - uWorld.xy) * uWaveView.zw;
    float range = xy.y / lens;
    float depth = (uWaveTravel.z - pan.y * range) / max(.003, h + pan.y);
    vec2 move = vec2(p.x + pan.x, lens) * depth + vec2(pan.x * range, .0);
    vec2 scale = vec2(.243, .196);
    vec2 shift = uWaveTravel.xy * mix(scale, vec2(1.), mix(shoal, 1., uReachMist.y));
    shift += uWaveTravel.w * (1. - scale) * (uTravel.xy + uWaveTravel.xy);
    return move + shift;
}

// Fold the pixel's two projected sides and camera travel into two
// directions on the water. They preserve the squared width along any
// wave vector, including when the camera crosses a ripple obliquely.
vec3 waterSpan(vec2 p, float h, vec2 xy, float shoal) {
    vec2 pixel = (xy.y / lens) * uView.zw / uPixels;
    vec2 row = vec2(p.x, lens) * (pixel.y / h);
    vec2 sweep = waterSweep(p, h, xy, shoal);
    vec2 depth = vec2(row.y, sweep.y);
    vec2 side = vec2(row.x, sweep.x);
    vec2 axis = normalize(depth);
    float along = dot(side, axis);
    float across = dot(side, vec2(-axis.y, axis.x));
    return vec3(along, length(depth), length(vec2(pixel.x, across)));
}

vec3 lake(vec2 p, vec3 base) {
    float h = max(.003, p.y - horizon);
    float near = smoothstep(.013, .137, h);
    float influence = smoothstep(.009, .09, h);
    vec2 normal = vec2(0.);
    vec3 c = base;
    float dark = 0.;
    float flock = 0.;
    vec3 stone = vec3(.0);
    vec4 channel = vec4(0.);
    float shelter = 0.;
    float shoal = uShallows.x;
    vec3 drops = vec3(.0);
    vec4 trace = vec4(0.);
    vec2 capillary = vec2(.0);
    float waterEdge = 0.;
    float coastShadow = rocksFromHere(p, near);
    vec2 breeze = vec2(0.);
    if (h > .008) {
        float seaLevel = max(.31, eye.z + uTravel.z);
        vec2 rayXY = vec2(p.x, lens) / h;
        vec2 xy = rayXY * (seaLevel - uShallows.w * shoal);
        vec3 span = waterSpan(p, h, xy, shoal);
        float footprint = span.y;
        if (uBrush.y != 0.) trace = furrow(rayXY * seaLevel + uTravel.xy, span);
        xy += mix(uTravel.xy * mix(vec2(.243, .196), vec2(1.), shoal), uStrait.xy, uReachMist.y);
        float reach = shoal * smoothstep(.035, .168, h);
        if (shoal > .0) {
            vec2 start = xy;
            for (int k = 0; k < 3; k++) {
                float rise = tideAt(xy, span).z;
                xy = mix(xy, start - rayXY * rise * reach, .66);
            }
            capillary = tideAt(xy, span).xy * .31 * reach;
            if (uLight.z > .013 && footprint < .32) {
                vec3 coarse = raindrops(xy, span, uDrizzle.xy, 1.49);
                vec3 fine = raindrops(xy + vec2(3.788, 8.14), span, uDrizzle.zw, 2.71);
                float intensity = smoothstep(.013, .146, uLight.z);
                drops = (coarse + .727 * fine) * shoal * intensity *
                        (1. - smoothstep(.051, .309, footprint));
            }
            vec2 site = reefAt(xy);
            if (all(lessThan(abs(site - .5), vec2(.5)))) {
                vec3 reef = textureLod(uShelf, site, 2.8).rgb;
                vec3 broad = textureLod(uShelf, site, 4.9).rgb;
                shelter = sat(1. - .41 * reef.b - .59 * broad.b + 1.85 * broad.r);
                vec3 edge = textureLod(uShelf, site, 1.6).rgb;
                float contact = relief(edge) - waterline(xy);
                waterEdge =
                    smoothstep(-.187, -.04, contact) *
                    (.16 + .84 * smoothstep(.391, .718, weather(vec3(xy * .174, uVeil.y)).y));
                waterEdge *= 1. - smoothstep(.02, .173, contact);
            }
        }
        float wind = weather(vec3(xy * vec2(.0016, .0037) + vec2(uVeil.x, uAir.x), uVeil.w)).x;
        float lift = (.771 + (.246 + .594 * wind) * uAir.w) * (.71 + .32 * near);
        lift *= 1. - .29 * shoal * shelter - .116 * reach;
        vec2 roll = gravityWaves(xy, span) * influence * (.64 + .47 * near) * (1. - .58 * shoal);
        float exposed = 1. - shoal;
        breeze = windOnWater(xy, footprint) * exposed * influence * (.56 + .44 * near) *
                 (1. - .65 * coastShadow) * (1. - .59 * uLight.z);
        float chopScale = 1. + .91 * breeze.x + .49 * breeze.y;
        lift *= chopScale;
        roll *= (1. + .31 * breeze.x + .24 * breeze.y) * (.73 + .54 * wind);
        mat2 angled = mat2(1.21, .117, -.098, .714);
        float glitter = (.064 + .566 * near) * (.712 + .42 * wind + .42 * uAir.w) * exposed;
        glitter *= chopScale * (1. - .27 * coastShadow);
        // Average three overlapping patches along the ray. Each patch
        // covers at least the full width across it, even in a fast pan.
        float size = max(max(length(span.xy) / 1.83, span.z), .084 * shoal);
        float lod = log2(max(1., size * 19.));
        vec2 shortWave = vec2(0.);
        for (int j = -1; j <= 1; j++) {
            vec2 m = xy + span.xy * (.436 * float(j));
            vec2 slope = surface(m, size) * lift * (.514 + .094 * shoal);
            if (glitter > .0) {
                vec2 a = angled * m / 37. + 4. * uLightSwell.xy;
                vec2 b = vec2(1.711, .477) * m / 29. + 4. * uLightSwell.zw;
                vec2 c = vec2(1.341, .491) * m / 14. + uShortSwell.xy * 5.;
                vec2 first = textureLod(uGust, a, lod + .41).gb - .5;
                vec2 second = textureLod(uGust, b, lod + 1.26).rg - .5;
                vec2 last = textureLod(uGust, c, lod + 2.34).gb - .5;
                vec2 chop = first * vec2(.091, .127) + second.yx * vec2(.074, .092) +
                            last * vec2(.082, .061);
                slope += chop * glitter;
            }
            if (shoal > .0) slope += reach * flicks(m, length(span));
            shortWave += slope * (j == 0 ? .44 : .28);
        }
        normal = roll + shortWave + capillary + .037 * drops.xy + trace.xy * .073;
        float lost = smoothstep(.012, .48, footprint);
        vec2 spread = vec2(.0056, .0086) * (.61 + .39 * lost) * lift;
        float rough =
            3.19 + .61 * lost + pitch() * .21 + 1.26 * (1. - near) + .74 * (chopScale - 1.);
        vec2 mirrorScale = vec2(.147, .429) * (.81 + .26 * uAir.w);
        float mirrorLod = .58 + pitch() * .21;
        if (uSkim.w > .0 && uStrait.w == .0) {
            // The seven facets share the cone of reflected directions.
            // A sharp feather can otherwise pass between two rays in a
            // single frame. Measure their spread in mirror texels and add
            // each facet's share to the squared width of the pixel filter.
            vec2 rays = spread * mirrorScale * vec2(textureSize(uMirrors, 0)) / uSkim.zw;
            mirrorLod = .5 * log2(exp2(2. * mirrorLod) + dot(rays, rays) / 7.);
        }
        vec3 total = vec3(0.);
        for (int j = 0; j < 7; j++) {
            vec2 slope = normal + facet[j] * spread;
            if (uStrait.w != .0) {
                vec2 ripple = slope * vec2(.42, 2.43);
                vec2 uv = .5 + (p + ripple - uSkim.xy) / uSkim.zw * vec2(1., -1.);
                channel += textureLod(uMirrors, uv, 1.46 + pitch() * .61) / 7.;
            } else if (uSkim.w > .0) {
                vec2 delta = slope * mirrorScale;
                vec2 at = .5 + (p + delta - uSkim.xy) / uSkim.zw * vec2(1., -1.);
                vec4 image = textureLod(uMirrors, at, mirrorLod);
                dark += image.r;
                if (shoal > .0) {
                    vec2 ripple = slope * vec2(.434, 1.42);
                    vec2 ref = .5 + (p + ripple - uSkim.xy) / uSkim.zw * vec2(1., -1.);
                    stone += textureLod(uMirrors, ref, 1.92 + pitch() * .6).gba / 7.;
                }
            }
            vec4 ray = glint(p, slope, rough, seaLevel * lens / h);
            total += ray.rgb * ray.rgb;
            flock += ray.a / 7.;
        }
        flock *= 1. - uInversion.y;
        vec3 radiance = sqrt(total / 7.);
        float skyWeight = (.58 + .236 * near + .141 * coastShadow) * influence;
        c = mix(base * (1. - .683 * coastShadow), radiance, skyWeight);
    }
    c = screenLight(c, p, 1.);
    float air = bell(h / .022) * uLight.w;
    c += vec3(.043, .068, .095) * air * (.78 - .58 * uLight.y);
    float wetting = bell((h - .014) / .043);
    float dawn = (1. - uLight.y) * (.61 + .39 * uBank.x);
    float scatter = .0;
    if (uBank.x > .003) {
        vec2 sampleAt = vec2(p.x + 2.3 * normal.x, horizon - h + 1.7 * normal.y);
        scatter = .577 * seaMist(sampleAt, 1542.) * (1. - .824 * coastShadow);
        scatter *= bell(h / .15) * (.73 + .273 * near);
    }
    float blur = .071 * wetting + scatter;
    vec3 fog = mix(vec3(.165, .215, .294), vec3(.533, .616, .7), dawn);
    c = mix(c, fog, blur);
    c += vec3(.164, .093, .053) * wetting * bell((p.x - uSun.x) / .397) * uSun.z;
    vec3 lakeLight = reflection(p, c, normal, h, coastShadow);
    // Gather the sky in the backs of the short waves. A moving patch
    // scatters the bright vertical reflection into shorter horizontal marks.
    float facets = smoothstep(-.016, .029, normal.y + .26 * normal.x);
    float broken = .194 * breeze.x + .212 * breeze.y;
    vec3 sky = mix(vec3(.401, .517, .672), vec3(.154, .216, .332), uLight.y);
    lakeLight = mix(lakeLight, sky * (.31 + .74 * facets), max(.0, broken));
    lakeLight *= 1. + .82 * min(.0, broken);
    // Interrupt the strip of reflected light as well as the dark water.
    lakeLight *= 1. - .74 * (1. - exp(-1.91 * flock));
    if (uFalls.w > .0) {
        float passage = behindRiver(1330.);
        float gap = bell((uFalls.x + p.x * (-uFalls.y) / lens) / 229.);
        float shade = (.39 + .547 * gap) * passage;
        lakeLight = mix(lakeLight, c, shade);
    }
    if (shoal > .0) {
        vec3 reflected = vec3(stone.y, stone.x, stone.x * 1.24);
        reflected += vec3(.016, .031, .047) * stone.z * (1. - .51 * uLight.y);
        lakeLight = lakeLight * (1. - .884 * stone.z * shoal) + reflected * shoal * .746;
        lakeLight *= 1. - .394 * shelter * shoal;
        vec3 glimmer = mix(vec3(.372, .459, .532), vec3(.731, .552, .343), uSun.z);
        lakeLight += glimmer * (waterEdge * .17 + .273 * drops.z) * (1. - .64 * uLight.y) * shoal;
    }
    lakeLight = lakeLight * (1. - .92 * channel.a) + channel.rgb * .73;
    lakeLight = mix(lakeLight, vec3(.009, .019, .027), dark * (.092 - .027 * uLight.z));
    if (uBrush.y != 0.) {
        vec3 pearl = mix(vec3(.62, .769, .86), vec3(.993, .768, .549), uSun.z);
        float shine = .19 + .81 * uLight.x + .21 * uMoon.z;
        lakeLight *= 1. - .46 * sat(trace.w);
        lakeLight += pearl * shine * (.34 * sat(trace.z) + .15 * sat(trace.w));
    }
    return lakeLight;
}
