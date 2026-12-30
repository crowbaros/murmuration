float mistBand(vec2 p, vec2 centre, vec2 radii, float tilt, float seed, vec3 drift) {
    vec2 d = p - centre;
    d.y += d.x * tilt;
    d /= radii;
    float a = dot(d, d);
    if (a > 6.) return 0.;
    vec2 warp = weather(vec3(d * vec2(.12, .062), seed + .2) + drift.yzx) - .5;
    vec3 q = vec3(d * vec2(.239, .083), seed) + drift;
    float liquid = cloud(q + vec3(warp * vec2(.037, .062), .011));
    float fade = (1. - smoothstep(3.5, 6., a)) * exp(-.522 * a);
    return smoothstep(.366, .714, liquid - .039 * a) * fade * 1.12;
}

// Travel times in seconds along the same channel used in the close view.
const float upperDropTime = 4.02;
const float rapidsTime = 2.4;
const float lowerDropTime = 2.24;
const float poolArrival = upperDropTime + rapidsTime + lowerDropTime;

// Sample the water at its time of release, including at both impacts.
vec2 runoffAt(float age) {
    return weather(vec3(age / 31.381 - uTorrent.w, age / 19.497 - uTorrent.y, .246)) - .5;
}

float streamers(vec2 p, vec2 wall, float dist) {
    if (p.y < .095 || p.y > .835 || dist < 108.) return 0.;
    vec3 wind = vec3(uVeil.x, uAir.z, uVeil.w);
    float first = .173 * mistBand(p, vec2(-.927, .389), vec2(.218, .07), .368, .67, wind);
    first += .091 * mistBand(p, vec2(-1.583, .281), vec2(.323, .08), -.04, .82, wind);
    float a = first * smoothstep(108., 253., dist);
    if (dist > 335.) {
        // The inversion rises over several minutes. Different sections
        // of the valley open out of phase, stirred by faster local curls.
        vec2 flow = weather(vec3(p * vec2(.174, .131), .72) + uFront.xzy) - .5;
        float phase = turn * uFront.w - 1.89 * p.x + 2.1 * uBank.y + 1.18 * flow.x;
        float pool = .5 + .5 * sin(phase);
        float lift = pool * (.41 + .39 * uBank.w + .24 * uLight.w);
        vec2 low = p + vec2(.029 * flow.y, -.026 + .103 * lift + .091 * flow.x);
        float middle = .492 * mistBand(low, vec2(-.13, .62), vec2(.28, .054), -.227, .42, wind.yzx);
        middle += .331 * mistBand(low, vec2(.246, .673), vec2(.265, .044), .17, .6, wind);
        middle += .352 * mistBand(low, vec2(.618, .73), vec2(.56, .055), -.063, .278, wind.yzx);
        middle += .21 * mistBand(low, vec2(1.247, .593), vec2(.468, .064), -.28, .393, wind);
        middle += .34 * mistBand(low, vec2(-1.91, .672), vec2(.49, .069), -.113, .77, wind.yzx);
        middle += .137 * mistBand(low, vec2(1.893, .592), vec2(.42, .033), .03, .16, wind);
        a += middle * smoothstep(335., 610., dist) * (.63 + 1.05 * lift);
        if (dist > 1050.) {
            vec2 high = p + vec2(.038 * flow.x, .046 * flow.y + .078 * (pool - .5));
            float far = .391 * mistBand(high, vec2(.556, .546), vec2(.316, .031), .123, .23, wind.zxy);
            far += .28 * mistBand(high, vec2(.99, .48), vec2(.199, .037), -.16, .44, wind.zxy);
            far += .51 * mistBand(high, vec2(-.172, .726), vec2(.319, .049), .021, .18, wind);
            far += .176 * mistBand(high, vec2(1.87, .464), vec2(.461, .037), -.233, .417, wind.yxz);
            far += .253 * mistBand(high, vec2(-2.51, .577), vec2(.371, .06), .21, .77, wind);
            a += far * smoothstep(1050., 1610., dist) * (1.17 - .48 * lift);
        }
    }
    float drift = min(.76, a * uLight.w);
    if (dist > 970. && abs(wall.x - .538) < .22 && abs(wall.y - .706) < .16) {
        // At the ledge spray follows the rapids down the rock. Only
        // the last drop throws a broad fan out over the water.
        vec2 d = wall - vec2(.538, .706);
        float height = max(.0, -d.y);
        vec2 pulse = runoffAt(upperDropTime);
        float wind = uCoast.z + .48 * pulse.y;
        d.x -= wind * (.005 + 1.34 * height);
        vec3 sprayAt = vec3(d * vec2(1.47, 2.41), .173) + vec3(uVeil.x, uTorrent.w, uAir.z);
        vec2 eddy = weather(sprayAt) - .5;
        float width = 1. + .34 * pulse.x + .45 * eddy.y;
        float column = ellipse((d + vec2(.004, -.019) + .012 * eddy) / (vec2(.011, .023) * width));
        vec2 curl = d + vec2(-.017 * wind, -.009) + .031 * eddy;
        float soft = ellipse(curl / (vec2(.047, .026) * width));
        float spray = sat(.35 + .51 * eddy.x + .21 * pulse.x);
        drift += (.43 * column + .11 * soft) * spray * (.13 + .63 * uCoast.x) *
                 smoothstep(970., 1470., dist);

        vec2 foot = wall - vec2(.523, .789);
        vec2 surge = runoffAt(poolArrival);
        float breeze = uCoast.z + .46 * surge.y;
        foot.x -= .006 * breeze + .93 * breeze * max(.0, -foot.y);
        vec2 swirl = weather(vec3(foot * vec2(1.76, 2.95), .517) + uVeil.xzw) - .5;
        vec2 fans = foot + vec2(.0, .004) + vec2(.021, .015) * swirl;
        float plume = ellipse(fans / vec2(.039, .014));
        plume += .49 * ellipse((fans + vec2(.014 * breeze, .009)) / vec2(.017, .021));
        float sprayFoot = sat(.36 + .54 * swirl.y + .47 * surge.x);
        drift += plume * sprayFoot * (.29 + .89 * uCoast.x) * smoothstep(970., 1470., dist) *
                 (1. - uFalls.w);
    }
    return min(.81, drift) * smoothstep(.095, .17, p.y) * (1. - smoothstep(.775, .835, p.y));
}
float seaMist(vec2 p, float depth) {
    float strength = uBank.x;
    if (strength < .003 || p.y < .129 || depth < 287.) return 0.;
    vec2 loc = plane(p, 910., .0);
    vec2 dir = vec2(loc.x + .413 * loc.y, loc.y - .089 * sin(loc.x * 2.13 + uBank.z * 2.49));
    vec2 course = vec2(.13, .296) * dir;
    vec3 q = vec3(course, .194) + uFront.xzy;
    vec2 whorl = weather(q);
    vec2 roll = weather(q * 2. + vec3(.057 * (whorl - .5), .783));
    vec2 crest = weather(vec3(dir * vec2(.59, 1.284) + .021 * roll, .133) + uVeil.xzw);
    float foam = cloud(vec3(dir * vec2(1.36, 2.767) + .073 * crest, .391) + uAir.zxy);
    float lee = dir.x * .31 - .934 * uBank.y;
    float bank = .45 * whorl.x + .271 * roll.x + .173 * crest.y + .106 * foam;
    float plume = .027 * uLight.w + .115 * strength + .132 * bank + .042 * sin(lee * 4.31);
    float limit = .774 - plume - .197 * (bank - .5);
    float start = smoothstep(limit - .109, limit + .141, dir.y);
    float open = smoothstep(291., 1171., depth);
    float retreat = bell((p.y - .748) / .223);
    float dense = smoothstep(.246, .69, bank);
    return min(.89, open * start * (.356 + .857 * dense) * strength * (.41 + .59 * retreat));
}
vec3 shower(vec2 p, vec3 colour, float altitude, float distance, float opacity) {
    float rain = uLight.z * smoothstep(223., 447., distance);
    if (rain <= .0) return colour;
    vec2 q = vec2((p.x + .275 * p.y) * .083, p.y * .012);
    float cloudBank = cloud(vec3(q + vec2(uVeil.x, uAir.z), uAir.y));
    float water = smoothstep(.307, .668, cloudBank);
    float drops = weather(vec3(31. * q + vec2(-uAir.z, -uDrift.w), uAir.y)).x;
    vec3 c = vec3(.484, .561, .639) * (.8 + .28 * cloudBank);
    c = screenLight(c, p, .156);
    float amount = clamp(opacity * .86 + .28, 0., 1.) * (.43 + .68 * smoothstep(.1, .68, altitude));
    return mix(colour, c, sat(amount * water * (.64 + .151 * drops) * rain));
}
vec2 afternoon(vec2 p) {
    float clear = uCoast.y;
    float x = p.x + .146 + .188 * (.5 - uCoast.w);
    float y = p.y - .406;
    float aperture = .067 + max(.0, y) * .821;
    float rays = (x + .215 * y) / aperture;
    float cloudGap = weather(vec3(.182 * rays, .039 * y + uAir.x, uVeil.z)).x;
    float wash = cloudGap * cloudGap;
    float light = bell(rays * .881) * (.52 + .98 * wash);
    float lamp = ellipse(vec2(x / .47, (y - .233) / .262));
    float shaft = (.186 + .753 * wash) * light * smoothstep(.006, .265, y);
    return vec2(lamp, shaft) * clear;
}

// Only the imagined daylight can put a low sun in the opening. Both the
// Moon and the calendar Sun already cast their own glints across the water.
float passageSun(float cool) {
    return uSolarDisc.x > 0. ? 0. : 1. - cool;
}
vec3 passageLight(vec3 c, vec2 p, float depth, float land) {
    if (uShaft.x + uShaft.y < .0001) return c;
    float after = uShaft.y;
    float near = land * (1. - smoothstep(115., 1140., depth));
    float cool = smoothstep(.32, .89, uLight.y);
    vec3 flame = mix(vec3(1., .568, .262), vec3(.579, .733, .928), cool);
    vec2 d = p - vec2(-.142 + .038 * (uShaft.w - .5), .617);
    float haze = ellipse(d / vec2(.462, .224));
    float cloud = ellipse((d + vec2(.08, -.064)) / vec2(.323, .066));
    float reach = ellipse((d - vec2(.011, .049)) / vec2(.113, .126));
    float slope = (d.x + .011) / max(.079, .189 + d.y);
    float shaft = weather(vec3(slope * .26 + .0093 * uShaft.z, .193 * d.y + .304, uShaft.w)).x;
    float higher = smoothstep(-.141, .063, d.y) * (1. - smoothstep(.093, .24, d.y));
    float pillar = higher * bell(slope * 1.28) * (.41 + .79 * shaft);
    float sun = ellipse((d - vec2(-.003, .008)) / vec2(.036, .027));
    float light = after * (1. - .23 * uLight.z) * (1. - .91 * near);
    c *= 1. - (.109 - .072 * haze) * uShaft.x;
    c += flame * light * (.145 * haze + .112 * cloud + .142 * reach + .298 * pillar);
    c += mix(vec3(1., .901, .756), flame, cool) * light * .392 * sun * passageSun(cool);
    vec3 shoulder = max(vec3(0.), c - .865);
    return c - shoulder + vec3(.133) * (1. - exp(-shoulder / .133));
}
vec3 rainyLight(vec3 colour, vec2 p, float depth, float land) {
    vec2 sun = afternoon(p);
    float mist = smoothstep(81., 1560., depth);
    float gold = dot(colour, vec3(.33, .55, .12));
    float shine = sun.x * (1. - land * .76) + sun.y * mist * (.491 + .51 * land);
    vec3 light = vec3(.354, .171, .061);
    colour += light * shine * (.322 + .832 * gold);
    colour *= 1. + sun.y * .18 * land;
    float residual = uCoast.x * (1. - uLight.y) * land;
    float streak = weather(vec3(.138 * p.x, .031 * p.y, uVeil.z)).x;
    float shadow = 1. - smoothstep(.037, .43, gold);
    colour *= 1. - .174 * residual * shadow;
    colour += vec3(.031, .042, .049) * residual * streak * shadow;
    if (uSun.z > .001) {
        float above = bell((p.y - .475) / .206);
        float ridge = smoothstep(.222, .747, gold) * land;
        float higher = smoothstep(330., 2600., depth);
        float edge = bell((p.x - uSun.x) / .893);
        vec3 sunset = vec3(.938, .504, .271);
        colour *= 1. - uSun.z * land * (.19 - .17 * gold);
        colour += sunset * uSun.z *
                  (.242 * ridge * above + .123 * edge * land * higher * (.71 + .29 * above));
        colour += vec3(.092, .031, .015) * land * uSun.z * (.84 * above + .182 * edge);
        colour = shoulder(colour);
    }
    return passageLight(colour, p, depth, land);
}
vec3 hazeAt(vec3 c, vec2 p, float distance, float water, float shade) {
    float depth = smoothstep(294., 1290., distance);
    float local = bell((p.x - .053) / .934) * bell((p.y - .519) / .298);
    float strength = depth * local * uBreach.y * (1. - .741 * water);
    if (strength < .001) return c;
    vec3 at =
        vec3(p * vec2(.361, .732), 1.) + vec3(-.0047 * uBreach.x * uBreach.z, .189, uBreach.w);
    float sheet = .271 + .613 * cloud(at);
    float line = .477 + .21 * (sheet - .517) + .116 * (p.x - uBreach.w * .273);
    float cloudline = bell((p.y - line) / .187);
    float angle = (p.x + .073) / (.624 + p.y);
    float split = weather(vec3(angle * .361, .021 * p.y + uVeil.x, uBreach.w)).y;
    float glow = .581 * bell((p.x + .091) / .674) + .391 * cloudline;
    float veil = strength * sheet * (.344 + .69 * cloudline + .226 * split);
    vec3 light =
        mix(vec3(.682, .75, .849), vec3(1.076, .856, .631), (.193 + .71 * uLight.x) * glow);
    light *= (1. - .598 * uLight.y) * (.851 + .239 * split) * (1. - .41 * shade);
    return mix(c, light, veil * .773 * (1. - .646 * smoothstep(.34, .942, c.r)));
}

vec3 daylight() {
    vec3 sun = eveningLight();
    return mix(sun, vec3(.436, .69, 1.), uBeam.w);
}

vec3 openingAt(vec2 p, float distance) {
    vec2 ray = vec2(p.x, horizon - p.y) / lens;
    vec2 slope = uBeam.xy;
    float s = ray.y / slope.y;
    vec2 sheet = vec2(ray.x - s * slope.x, 1. - s);
    vec2 shift = vec2(uTravel.x, uTravel.y) - vec2(slope.x, 1.) * (uTravel.z / slope.y);
    vec3 cloudbank = vec3(shift * vec2(.000416, .000193), .737) + uFront.xzy;
    vec2 field = sheet * vec2(.000416, .000193);
    vec2 low = weather(cloudbank + vec3(field * min(distance, 645.), 0.));
    vec2 layer = weather(uAir.xyz + vec3(field * min(2144., distance) * .311, .379));
    vec2 a = field * min(distance, 2561.);
    float coverage = .112 * (uSun.w - .518);
    float cut = smoothstep(
        .387, .618,
        .271 * low.x + .291 * layer.x + .438 * weather(vec3(a, 0.) + cloudbank).r - coverage);
    vec2 d = vec2(p.x, horizon - p.y) - lens * slope;
    float angle = d.x * inversesqrt(.008 + dot(d, d));
    float spread = sqrt(dot(d, d));
    vec3 ribbon = vec3(.227 * angle, .63 * d.y, .854) + vec3(uAir.x, .0, uVeil.w);
    vec2 slit = weather(ribbon);
    vec2 cracks = weather(ribbon * vec3(3., .0, 1.) + vec3(.0, .12, .31));
    float narrow = .727 * slit.x + .273 * cracks.y;
    float fan = .0;
    vec2 warp = (low - .5) * .035;
    for (int j = 0; j < 7; j++) {
        float x = 137. + float(j) * 151.;
        vec3 coord = vec3(field * x + warp, .0) + cloudbank;
        vec2 top = weather(coord);
        float gap = .561 * top.x + .144 * top.y + .295 * layer.y;
        fan += smoothstep(.428, .661, gap - coverage) * smoothstep(x - 84., x + 106., distance);
    }
    float collimation = .61 + .982 * smoothstep(.213, .836, narrow);
    float softness = smoothstep(.021, .217, spread);
    float rays = fan / 7. * mix(1., collimation, softness);
    float through = bell(spread / .981) * (.681 + .569 * layer.x);
    return vec3(cut, rays * through, through);
}

vec3 sunbreak(vec3 c, vec2 p, float distance, float rock, float water, float mist, float occluded) {
    float power = uBeam.z * uScatter.x;
    if (power < .002 || distance < 110.) return c;
    vec3 open = openingAt(p, distance);
    vec3 tint = daylight();
    float back = smoothstep(118., 1937., distance);
    float peak = bell((p.y - .473) / .328);
    float reflected = (1. - .77 * water);
    float land = rock * peak * smoothstep(.02, .51, back) * (1. - water);
    float cut = (open.x - .587) * land;
    float slip = open.z * (1. - water) * (.51 + .49 * peak);
    vec3 light = c * (1. + cut * vec3(.397, .357, .294));
    float side = .117 * slip + .183 * land + .233 * mist + .069 * back;
    float fog = .42 + .58 * uScatter.z;
    float rays = side * fog * open.y * (1. - .976 * occluded);
    float limit = smoothstep(.0, .198, p.y);
    light += tint * (1.76 * rays * reflected * limit + .083 * cut);
    light *= 1. - .101 * rock * (1. - open.x) * back;
    return mix(c, shoulder(light), power);
}

float shadowAt(vec2 p, float distance) {
    if (distance < 124. || uBeam.z < .001) return .0;
    vec2 sight = vec2(p.x, horizon - p.y) / lens;
    vec2 along = sight - uBeam.xy;
    float diffuse = log2(1. + 17. * length(along));
    float first = 2.26 + diffuse * .481;
    float last = 1.26 + diffuse * .671;
    vec4 sheets = smoothstep(screens - 34., screens + 76., vec4(distance));
    vec4 fog;
    vec3 ray = vec3(sight.x, 1., sight.y);
    fog.x = textureLod(uPenumbra, beamAt(eye + screens.x * ray), first).r;
    fog.y = textureLod(uPenumbra, beamAt(eye + screens.y * ray), first - .29).g;
    fog.z = textureLod(uPenumbra, beamAt(eye + screens.z * ray), last + .23).b;
    fog.w = textureLod(uPenumbra, beamAt(eye + screens.w * ray), last).a;
    float shade = dot(sheets * fog, vec4(.137, .237, .336, .29));
    return (1. - exp(-3.43 * shade)) * uBeam.z;
}

// A shallow bank of mist hangs over the inlet. Trace its lower edge
// out across the water, stopping at the first rock or wave on the ray.
vec2 inletMist(vec2 p, float distance) {
    float visible = smoothstep(.647, .724, p.y) * (1. - smoothstep(.846, .918, p.y));
    visible *= (1. - uFalls.w) * smoothstep(286., 398., distance);
    visible *= sat(.53 + .52 * uLight.w + .34 * uBank.x);
    if (visible <= .0) return vec2(.0);
    float thickness = .0;
    float light = .0;
    for (int i = 0; i < 3; ++i) {
        float range = 357. + 232. * float(i);
        vec2 at = plane(p, range, .0);
        vec2 xz = vec2(at.x, horizon - at.y) * (range / lens) + vec2(.0, eye.z);
        vec3 sampleAt = vec3(xz.x, range, xz.y);
        vec2 a = weather(sampleAt * vec3(.00123, .00229, .0039) + uFront.xzy) - .5;
        vec3 eddy = sampleAt * vec3(.00643, .0016, .023) + .081 * a.y + uVeil.xwy;
        vec2 b = weather(eddy) - .5;
        vec2 tendril = weather(eddy * 2. + .067 * b.x + uAir.yzx) - .5;
        float plume = xz.y - 3.6 - 13.9 * a.x - 5.3 * b.y - 2.7 * tendril.y;
        float height = bell(plume / (5.7 + 2.7 * uLight.w));
        float cover = smoothstep(-.136, .232, a.y + .69 * b.x + .33 * tendril.x);
        float path = smoothstep(.54 * range, 1.45 * range, distance);
        float wet = path * height * (.135 + .865 * cover);
        light += wet * lightThroughCloud(p, range);
        thickness += wet;
    }
    return vec2(visible * (1. - exp(-1.26 * thickness)), light / max(.001, thickness));
}

vec3 aerial(vec3 c, vec2 p, float distance, float alpha, float water) {
    float waterAngle = max(.003, p.y - horizon);
    float levelShift = smoothstep(.008, .068, waterAngle);
    float height = eye.z + max(.0, uTravel.z) + min(.0, uTravel.z) * levelShift;
    float range = height * lens / waterAngle;
    distance = mix(distance, range, water);
    float light = lightThroughCloud(p, distance) * (1. - uFalls.w);
    float reach = .13 + .87 * smoothstep(285., 1720., distance);
    float surface = mix(alpha * reach, .59, water);
    c *= 1. + light * surface * vec3(.334, .302, .261);
    if (water > .0) c = mix(c, shoulder(c), water);
    if (water > .999 && range < 97.) return c;
    vec2 valley = plane(p, 1450., .0);
    vec2 layer = inletMist(p, distance);
    float pool = layer.x;
    // In thicker banks even a near wave is seen through a long column of fog.
    float fogRange = distance + pool * max(.0, 1480. - distance);
    float mist = streamers(valley, p, distance);
    float level = smoothstep(.372, .811, p.y);
    float softness = bell((p.y - .746) / .141);
    float shore = smoothstep(188., 1440., fogRange);
    vec3 vapour = mix(vec3(.284, .383, .485), vec3(.662, .721, .788), shore);
    vapour += vec3(.17, .083, .012) * bell((p.x + .154) / .32) * level * (.32 + uLight.x);
    vapour = screenLight(vapour, p, .426);
    float moon = uMoon.z * uLight.y * (1. - .78 * uOrbit.w);
    float halo = bell((p.x - uMoon.x) / .576);
    vapour += vec3(.104, .161, .239) * moon * (.23 + .77 * halo) * shore;
    // The reflected light belongs to the wave. The mist between the wave
    // and the camera sees the cloud above its own part of the inlet.
    vapour *= 1. + .32 * mix(light, layer.y, smoothstep(.0, .44, pool));
    float shadow = shadowAt(p, distance);
    vapour *= 1. - .389 * shadow;
    float lower = mix(1., smoothstep(339., 1584., fogRange), water);
    c = mix(c, vapour, sat(mist + softness * (.114 + .092 * uLight.w) * shore) * lower);
    float inlet = seaMist(p, fogRange);
    float nearFog = 1. - exp(-pool * (.135 + .22 * uLight.w + .14 * uBank.x));
    c = mix(c, vapour * .766, nearFog);
    if (inlet > .001) {
        float fire = uSun.z * bell((p.x - uSun.x) / .664);
        vec3 bank = vapour * (.847 + .111 * uBank.z) + vec3(.182, .112, .041) * fire;
        c = mix(c, bank, inlet * (1. - .089 * water));
    }
    if (uBreach.y > .0) c = hazeAt(c, p, distance, water, shadow);
    float extinction = (.056 + .177 * level + .142 * mist + .153 * inlet) * (.58 + .42 * shore);
    c *= 1. - vec3(.76, .66, .491) * shadow * extinction;
    c = sunbreak(c, p, distance, alpha, water, max(mist, inlet), shadow);
    float path = smoothstep(176., 1450., distance);
    if (water > .999 && path < .002) return c;
    vec3 wet = shower(p, c, level, distance, alpha);
    vec3 glow = rainyLight(wet, p, distance, alpha);
    return mix(c, glow, 1. - water * (1. - .887 * path));
}
