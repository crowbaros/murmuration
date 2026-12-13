uniform vec2 uGrain;
uniform vec4 uBreach;
uniform sampler2D uTerrain;
uniform sampler2D uVault;
uniform sampler2D uWater;
uniform sampler2D uMoonMap;
uniform sampler3D uWeather;
uniform sampler2D uFlock;
uniform sampler2D uMirrors;
uniform vec4 uSkim;
out vec4 result;

vec2 riverAt(vec2 p) {
    return .5 + (p - uWorld.xy) / uWorld.zw * vec2(1., -1.);
}
vec2 weather(vec3 p) {
    return textureLod(uWeather, p, 0.).rg;
}
float cloud(vec3 p) {
    vec2 c = weather(p);
    vec2 f = weather(2. * p + vec3(c * .037, 0.));
    return dot(vec4(c, f), vec4(.57, .164, .171, .095));
}
vec3 screenLight(vec3 c, vec2 p, float mountain) {
    float night = uLight.y;
    float squall = uLight.z;
    float cold = dot(c, vec3(.31, .52, .17));
    float winter = 1. - .24 * squall;
    vec3 evening = mix(c * vec3(.939, .975, 1.), c * vec3(1.068, 1.01, .966), uLight.x);
    evening = mix(evening, cold * vec3(.927, 1., 1.087), squall * .57);
    float low = bell((p.x + .13) / .53) * bell((p.y - .594) / .245);
    float starboard = bell((p.x - uMoon.x) / .79);
    vec3 midnight =
        (.095 * vec3(.49, .729, 1.) + c * vec3(.084, .16, .282)) * (.65 + .35 * starboard);
    midnight *= mix(1., .21 + .61 * smoothstep(.01, .55, cold), mountain);
    midnight += .11 * low * cold * vec3(.47, .402, .455);
    float fog = bell((p.y - .601) / .139);
    float mist = bell((p.x + .064) / .53);
    float shine = (.54 + .46 * starboard) * (.61 + .39 * mist);
    float daylight = shine * (.42 + .58 * uMoon.z) * (1. - .42 * uOrbit.w);
    midnight += vec3(.478, .616, .841) * daylight * (.22 * cold + .042 * fog) * mountain;
    return mix(evening * winter, midnight, night);
}
float starlight(vec2 p) {
    vec2 u = p * vec2(83., 89.);
    vec2 v = floor(u);
    float r = rand(v);
    vec2 centre = .17 + .66 * vec2(rand(v + 17.), rand(v + 91.7));
    vec2 d = fract(u) - centre;
    float width = max(.025, 35. * uView.w / uPixels.y);
    float value = exp(-dot(d, d) / (width * width));
    return smoothstep(.938, 1., r) * value * min(1., .034 / width);
}
vec3 moonlight(vec3 sky, vec2 p, float cover) {
    vec2 screen = (p - uMoon.xy) / uMoon.w;
    float r2 = dot(screen, screen);
    float event = uOrbit.z;
    float shade = uOrbit.w;
    float opening = 1. - cover * (.69 - .56 * event);
    float haze = (.44 + .56 * opening) * uMoon.z;
    vec3 light = vec3(.807, .905, 1.);
    float radius = sqrt(r2);
    float beam = bell((radius - 1.) / .247);
    float aura = .211 * exp(-.163 * r2) + .094 * exp(-.026 * r2) + .088 * beam;
    sky += light * haze * aura * (1. - .236 * shade);
    if (r2 > 1.18) return sky;
    float angle = uOrbit.y;
    vec2 d = mat2(cos(angle), sin(angle), -sin(angle), cos(angle)) * screen;
    float z = sqrt(max(0., 1. - r2));
    vec3 n = vec3(d, z);
    vec3 east = normalize(vec3(z + .0001, .0, -d.x));
    vec3 south = cross(n, east);
    float density = max(0., log2(448. * uView.w / (uMoon.w * uPixels.y)));
    vec3 soil = textureLod(uMoonMap, .5 + .5 * d, density).rgb;
    vec2 relief = (soil.gb - .5) * 1.22;
    vec3 reliefN = normalize(n - east * relief.x - south * relief.y);
    float phase = uOrbit.x;
    vec3 sun = normalize(vec3(phase, -.142, sqrt(max(.0, 1. - phase * phase))));
    float incidence = dot(n, sun);
    float diffuse = sat(dot(reliefN, sun));
    float glow = pow(max(.0001, diffuse), .278);
    float mare = clamp(.66 + 1.61 * (soil.x - .61), .219, .946);
    float earthshine = .076 + .089 * mare;
    float illuminated = smoothstep(-.021, .071, incidence);
    vec3 surface = vec3(.328, .474, .721) * earthshine;
    surface += vec3(1., .978, .921) * mare * glow * illuminated;
    float lightThrough = uMoon.z * (.46 + .54 * opening);
    vec3 disc = surface + sky * (.047 + .16 * cover);
    disc = mix(sky, disc, .584 + .416 * illuminated);
    float delta = clamp(uView.w / (uMoon.w * uPixels.y), .001, .104);
    float disk = 1. - smoothstep(1. - delta, 1. + delta, radius);
    return mix(sky, disc, disk * lightThrough);
}
vec3 moonVeil(vec3 c, vec2 p, float base) {
    vec2 d = p - uMoon.xy;
    float gap = ellipse(d / vec2(.189, .128));
    float halo = ellipse(d / vec2(.641, .41));
    vec2 q = vec2(p.x - .17 * p.y, p.y + .131 * p.x) * vec2(.364, .72);
    vec3 trail = vec3(uVeil.x, uAir.x, uAir.z);
    vec3 a = vec3(q, .139) + trail;
    vec2 curl = weather(vec3(q * .57, .14) + trail.zxy);
    a.xy += .028 * (curl - .5);
    vec2 low = weather(a);
    vec2 mid = weather(a * 2. + vec3(.017 * (low - .5), .0));
    vec2 top = weather(4. * a + vec3(.024 * (mid - .5), .073));
    vec2 thread = weather(9. * a + vec3(.031 * (top - .5), .5));
    vec2 lace = weather(19. * a + vec3(.038 * (thread - .5), .5));
    float layers = dot(low, vec2(.36, .10)) + dot(mid, vec2(.188, .076));
    layers +=
        dot(top, vec2(.117, .046)) + dot(thread, vec2(.067, .018)) + dot(lace, vec2(.019, .009));
    float broken = .097 * abs(top.y - .5) + .183 * abs(mid.y - .5) + .092 * abs(low.y - .5);
    float lift = layers + .066 * (base - .5) - .147 * gap + .022 * sin(13. * q.y + 3.21 * low.x) +
                 broken - .052;
    float veil = smoothstep(.361, .684, lift);
    float wisps = smoothstep(.399, .574, lift);
    float edge = bell((lift - .471) / .043);
    float silver = (.148 + .84 * halo + .081 * gap) * (1. - .62 * uOrbit.w);
    float cloudGlow = silver * (.027 + .307 * edge + .074 * wisps);
    vec3 light = vec3(.69, .841, 1.) * cloudGlow;
    vec3 occluded = c * (1. - .834 * veil) + vec3(.053, .082, .129) * veil;
    vec3 result = occluded + light * (.18 + .82 * wisps);
    float folds = .461 + .539 * uSun.w;
    return mix(c, result, uMoon.z * max(folds, uOrbit.z) * (.711 + .289 * uLight.y));
}
vec3 dusk(vec3 c, vec2 p, float shade) {
    float light = uSun.z;
    float overcast = uSun.w;
    float altitude = max(.025, horizon - p.y);
    float canopy = .317 + .78 * altitude;
    vec2 direction = vec2(p.x - .18 * (p.y - .39), p.y + .043 * p.x);
    vec2 q = direction * vec2(.178, .317) / canopy;
    vec3 a = vec3(q, .459) + uFront.xyz;
    vec2 billow = weather(vec3(.517 * q, .286) + uAir.xyz);
    a.xy += .063 * (billow - .5);
    vec2 lower = weather(a);
    vec2 broad = weather(a * 2. + vec3(.023 * (lower - .5), .38));
    vec2 curl = weather(a * 4. + vec3(.047 * (broad - .5), .76));
    vec2 fine = weather(a * 9. + vec3(.046 * (curl - .5), .19));
    vec2 lace = weather(a * 19. + vec3(.057 * (fine - .5), .171));
    float roll = dot(lower, vec2(.318, .104)) + dot(broad, vec2(.198, .09));
    roll += dot(curl, vec2(.126, .047)) + dot(fine, vec2(.06, .023)) + dot(lace, vec2(.024, .01));
    float height = roll + .211 * (overcast - .593) + .053 * (shade - .43);
    float vapour = smoothstep(.372, .646, height);
    vec2 sunward = uSun.xy - p;
    float opening = ellipse(sunward / vec2(.423, .216));
    float halo = ellipse(sunward / vec2(.158, .11));
    float crown = ellipse(sunward / vec2(.039, .032));
    vec2 toward = sunward * inversesqrt(.131 + dot(sunward, sunward));
    float penumbra = cloud(a + vec3(.061 * toward, .023));
    float gradient = clamp(roll - penumbra, -.27, .37);
    float trim = bell((height - .454) / .051);
    float clarity = .52 + .42 * billow.x + .27 * gradient;
    vec3 ice = vec3(.499, .596, .712) * (.89 + .23 * clarity - .419 * vapour + .61 * gradient);
    vec3 warm = vec3(1., .634, .347);
    vec3 lit = (.41 + .59 * opening) * mix(vec3(.752, .838, .935), warm, .72 * light);
    vec3 cloudColour = ice + lit * (trim * .183 + .11 * clarity + .232 * light);
    float weight = sat((.13 + 1.01 * overcast) * vapour + .098 * trim);
    weight *= 1. - .487 * opening * (1. - uLight.z);
    vec3 sky = mix(c, cloudColour, weight);
    sky *= vec3(.922, .953, 1.027) - vec3(.021, .049, .158) * light +
           vec3(.176, .111, .046) * light * altitude;
    sky += vec3(.088, .026, -.056) * light * (1. - vapour * .72);
    sky += warm * (.242 * opening + .237 * halo + .397 * crown) * light * (1. - .681 * vapour);
    sky += vec3(.908, .861, .732) * .266 * trim * opening * light;
    return shoulder(sky);
}
vec3 skyAt(vec2 p) {
    vec2 travel = vec2(.001, .013) + uDrift.xy;
    vec2 stream = vec2(p.x * .091, p.y * .13) + vec2(-uAir.x, uAir.y);
    vec2 cirrus = weather(vec3(stream, uAir.z));
    vec2 q = p + travel * vec2(.5 + .61 * max(.0, .69 - p.y), .59) + .021 * (cirrus - .5);
    vec2 samplePoint = (q - vec2(0., .384)) * 1200. / vec2(8192., 1792.) + .5;
    vec3 c = textureLod(uVault, samplePoint, max(0., pitch() - .83)).rgb;
    float veil = cloud(vec3(stream * 2. + vec2(.036), uAir.y));
    float shadow = smoothstep(.227, .676, veil + cirrus.x * .19 - .091);
    float glow = ellipse((p - vec2(-.14, .591)) / vec2(.463, .21));
    float endDay = mix(.52, 1., uLight.x);
    c *= 1. + (.12 - .26 * shadow) * (.28 + .64 * uAir.w);
    c += glow * endDay * vec3(.065, .017, -.02) * (1. - shadow);
    c = mix(c, vec3(.53, .622, .728) * (.924 - .231 * shadow), uLight.z * (.47 + .44 * shadow));
    if (uLight.y < .998) c = mix(dusk(c, p, shadow), c, smoothstep(.68, .998, uLight.y));
    float gleam = glow * (1. - .73 * uSun.z) * (1. - uLight.z) * (1. - uLight.y);
    c += vec3(.112, .038, -.042) * gleam;
    c = screenLight(c, p, 0.);
    if (uLight.y > .52) {
        float dark = smoothstep(.52, .964, uLight.y);
        float stars = starlight(p) * dark * (1. - uLight.z) * (1. - .81 * shadow);
        c += vec3(.59, .674, .73) * stars * (1. - smoothstep(.28, .574, p.y));
    }
    if (uMoon.z > .001) {
        float gap = ellipse((p - uMoon.xy) / vec2(.52, .339));
        float corona = (.05 + .11 * uOrbit.z) * (.41 + .59 * shadow) * gap;
        c += vec3(.59, .783, .96) * corona * uMoon.z;
        c = moonlight(c, p, shadow);
        c = moonVeil(c, p, shadow);
    }
    return c;
}

float mistBand(vec2 p, vec2 centre, vec2 radii, float tilt, float seed, vec3 drift) {
    vec2 d = p - centre;
    d.y += d.x * tilt;
    d /= radii;
    float a = dot(d, d);
    if (a > 5.) return 0.;
    vec3 q = vec3(d * vec2(.239, .089), seed) + drift;
    vec2 warp = weather(vec3(d * .093, seed + .2) + drift.yzx);
    float liquid = cloud(q + vec3((warp - .5) * .043, .011));
    return smoothstep(.374, .714, liquid - .039 * a) * exp(-.522 * a) * 1.12;
}
float streamers(vec2 p, vec2 wall, float dist) {
    if (p.y < .095 || p.y > .835) return 0.;
    vec3 wind = vec3(uVeil.x, uAir.z, uVeil.w);
    float a = 0.;
    if (dist > 108.) {
        a += .173 * mistBand(p, vec2(-.927, .389), vec2(.218, .07), .368, .67, wind);
        a += .091 * mistBand(p, vec2(-1.583, .281), vec2(.323, .08), -.04, .82, wind);
    }
    if (dist > 385.) {
        a += .492 * mistBand(p, vec2(-.13, .62), vec2(.28, .054), -.227, .42, wind.yzx);
        a += .331 * mistBand(p, vec2(.246, .673), vec2(.265, .044), .17, .6, wind);
        a += .28 * mistBand(p, vec2(.618, .73), vec2(.56, .029), -.044, .278, wind.yzx);
        a += .21 * mistBand(p, vec2(1.247, .593), vec2(.468, .064), -.28, .393, wind);
        a += .34 * mistBand(p, vec2(-1.91, .672), vec2(.49, .069), -.113, .77, wind.yzx);
        a += .137 * mistBand(p, vec2(1.893, .592), vec2(.42, .033), .03, .16, wind);
    }
    if (dist > 1300.) {
        a += .391 * mistBand(p, vec2(.556, .546), vec2(.316, .026), .123, .23, wind.zxy);
        a += .28 * mistBand(p, vec2(.99, .48), vec2(.199, .037), -.16, .44, wind.zxy);
        a += .51 * mistBand(p, vec2(-.172, .726), vec2(.319, .049), .021, .18, wind);
        a += .176 * mistBand(p, vec2(1.87, .464), vec2(.461, .037), -.233, .417, wind.yxz);
        a += .253 * mistBand(p, vec2(-2.51, .577), vec2(.371, .06), .21, .77, wind);
    }
    float drift = min(.76, a * uLight.w);
    if (dist > 1100.) {
        vec2 d = wall - vec2(.538, .706);
        d.x += d.y * .304 * uCoast.z;
        float column = ellipse(d / vec2(.021, .018));
        vec3 sprayAt = vec3(d * vec2(3.33, 2.14), .173) + uVeil.zwx;
        float spray = .058 + .597 * weather(sprayAt).y;
        float soft = ellipse((d + vec2(.016 * uCoast.z, .002)) / vec2(.056, .023));
        drift += (column + .416 * soft) * spray * (.59 + .72 * uCoast.x);
    }
    return min(.81, drift) * (1. - smoothstep(.775, .835, p.y));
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
    float rain = uLight.z;
    if (rain < .02 || distance < 303.) return colour;
    vec2 q = vec2((p.x + .275 * p.y) * .083, p.y * .012);
    float cloudBank = cloud(vec3(q + vec2(uVeil.x, uAir.z), uAir.y));
    float water = smoothstep(.307, .668, cloudBank);
    float drops = weather(vec3(31. * q + vec2(-uAir.z, -uDrift.w), uAir.y)).x;
    vec3 c = vec3(.484, .561, .639) * (.8 + .28 * cloudBank);
    c = screenLight(c, p, .156);
    float amount = clamp(opacity * .86 + .28, 0., 1.) * (.43 + .68 * smoothstep(.1, .68, altitude));
    return mix(colour, c, sat(amount * water * (.64 + .151 * drops) * rain));
}
vec3 glint(vec2 p, vec2 slope, float rough) {
    float h = p.y - horizon;
    vec3 n = normalize(vec3(slope, 1.));
    vec3 incident = normalize(vec3(p.x, lens, -h));
    vec3 beam = reflect(incident, n);
    vec2 q = vec2(0., horizon) + lens * vec2(beam.x, -max(.0001, beam.z)) / beam.y;
    float lit = smoothstep(.012, .069, horizon - q.y);
    q.y = min(q.y, .724);
    vec2 ref = .5 + (q - vec2(0., horizon - 252. / 1350.)) * 1350. / vec2(7680., 792.);
    vec3 reflection = textureLod(uWater, ref, rough).rgb;
    vec4 rocks = headland(q, 1., rough + .58);
    vec4 west = lowerRidges(q, 1., rough + .58);
    reflection = mix(reflection, vec3(.0), west.a) + west.rgb;
    reflection = mix(reflection, vec3(.0), rocks.a) + rocks.rgb;
    float edge = 1. - sat(dot(-incident, n));
    float fresnel = .019 + .981 * pow(edge, 5.);
    float valley = ellipse((q - vec2(-.126, .655)) / vec2(.27, .154));
    vec3 c = reflection * (.313 + .473 * fresnel) * vec3(.949, .978, 1.);
    c += valley * reflection * vec3(.177, .112, .076) * (.69 + uLight.x);
    c = mix(c * .421, c, lit);
    c += vec3(.015, .037, .063) * .126;
    vec2 projected = riverAt(q + vec2(0., 2. * eye.z * lens / 695.));
    if (all(greaterThan(projected, vec2(.0))) && all(lessThan(projected, vec2(1.)))) {
        float shade = textureLod(uFlock, projected, 1.73 + pitch() * .56).a;
        c *= 1. - .66 * shade * (1. - uInversion.y);
    }
    return c;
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

vec3 passageLight(vec3 c, vec2 p, float depth, float land) {
    if (uShaft.x + uShaft.y < .0001) return c;
    float after = uShaft.y;
    float near = land * (1. - smoothstep(115., 1140., depth));
    float cool = smoothstep(.32, .89, uLight.y);
    vec3 flame = mix(vec3(1., .568, .262), vec3(.387, .618, 1.), cool);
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
    c += mix(vec3(1., .901, .756), flame, cool) * light * .392 * sun;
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

vec3 reflection(vec2 p, vec3 c, vec2 slope, float h) {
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
        vec3 day = vec3(1., .63, .294);
        c += day * (bloom * .102 + splinters * (.136 + .486 * fleck * fleck)) * uSun.z *
             (.37 + .63 * reach);
        c *= mix(vec3(1.), vec3(1.151, 1.023, .947), uSun.z);
        c = shoulder(c);
    }
    float offset = p.x - uMoon.x;
    float road = bell((offset + 3.3 * slope.x) / (.016 + .231 * h));
    float mist = bell(offset / (.043 + .74 * h));
    float shine = smoothstep(.004, .051, slope.y);
    float opening = (1. + .813 * uOrbit.z) * (1. - .689 * uOrbit.w);
    c += vec3(.406, .537, .711) * (road * (.056 + .672 * shine * shine) + mist * .057) * uMoon.z *
         night * reach * opening;
    if (uShaft.y > .0001) {
        float x = p.x + .145 - .038 * (uShaft.w - .5);
        float z = bell(x / (.064 + .479 * h));
        float rim = bell((x + 2.68 * slope.x) / (.011 + .192 * h));
        float sparks = smoothstep(-.002, .032, slope.y + .002 - .067 * h);
        float path = .182 * z + rim * (.134 + .728 * sparks * sparks);
        vec3 tint = mix(vec3(.989, .641, .38), vec3(.418, .632, .958), smoothstep(.32, .89, night));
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
vec3 raindrops(vec2 xy, float footprint, vec2 time, float scale) {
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
        float band = max(width, footprint * abs(d.y) / (.073 + r) * scale * .71);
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
    float lod = log2(max(1., footprint * 76.));
    vec2 a = textureLod(uGust, xy * vec2(.533, .274) + uShortSwell.yx, lod).gb - .5;
    vec2 b = textureLod(uGust, xy * vec2(1.473, .892) + uShortSwell.zw, lod + 1.12).rg - .5;
    return vec2(a.x - .81 * b.y, a.y + .68 * b.x) * vec2(.024, .048);
}

vec3 lake(vec2 p, vec3 base) {
    float h = max(.003, p.y - horizon);
    float near = smoothstep(.013, .137, h);
    float influence = smoothstep(.009, .09, h);
    vec2 normal = vec2(0.);
    vec3 c = base;
    float dark = 0.;
    vec3 stone = vec3(.0);
    float shelter = 0.;
    float shoal = uShallows.x;
    vec3 drops = vec3(.0);
    vec2 capillary = vec2(.0);
    float waterEdge = 0.;
    if (h > .008) {
        float seaLevel = max(.31, eye.z + uTravel.z);
        vec2 rayXY = vec2(p.x, lens) / h;
        vec2 xy = rayXY * (seaLevel - uShallows.w * shoal);
        float footprint = xy.y * (uView.w / uPixels.y) / h;
        xy += uTravel.xy * mix(vec2(.243, .196), vec2(1.), shoal);
        float reach = shoal * smoothstep(.035, .168, h);
        if (shoal > .0) {
            vec2 start = xy;
            for (int k = 0; k < 3; k++) {
                float rise = tideAt(xy).z;
                xy = mix(xy, start - rayXY * rise * reach, .66);
            }
            capillary = tideAt(xy).xy * .376 * reach;
            if (uLight.z > .013 && footprint < .32) {
                vec3 coarse = raindrops(xy, footprint, uDrizzle.xy, 1.49);
                vec3 fine = raindrops(xy + vec2(3.788, 8.14), footprint, uDrizzle.zw, 2.71);
                float intensity = smoothstep(.013, .146, uLight.z);
                drops = (coarse + .727 * fine) * shoal * intensity *
                        (1. - smoothstep(.051, .309, footprint));
            }
            vec2 site = reefAt(xy);
            if (all(lessThan(abs(site - .5), vec2(.5)))) {
                vec3 reef = textureLod(uSkerries, site, 2.8).rgb;
                vec3 broad = textureLod(uSkerries, site, 4.9).rgb;
                shelter = sat(1. - .41 * reef.b - .59 * broad.b + 1.85 * broad.r);
                vec3 edge = textureLod(uSkerries, site, 1.6).rgb;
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
        vec2 bow =
            cos(vec2(dot(xy, vec2(.16, .62)), dot(xy, vec2(-.217, .957))) + turn * uShortSwell.zw);
        vec2 roll = mat2(.00057, .0027, -.000481, .00281) * bow * influence;
        float rough = 2.37 + pitch() * .46 + 1.91 * (1. - near);
        vec3 total = vec3(0.);
        float offset = .046 * (wind - .5);
        for (int j = 0; j < 7; j++) {
            float s = offset + (float(j) + .5) / 7. - .5;
            vec2 d = vec2(p.x / lens, 1.) * s * min(3.25, footprint) * 1.18;
            vec2 slope = surface(xy + d, footprint) * lift + roll;
            if (shoal > .0) {
                slope += capillary + .049 * drops.xy + reach * flicks(xy + d, footprint);
            }
            normal += slope / 7.;
            if (uSkim.w > .0) {
                vec2 delta = slope * vec2(.147, .429) * (.81 + .26 * uAir.w);
                vec2 at = .5 + (p + delta - uSkim.xy) / uSkim.zw * vec2(1., -1.);
                vec4 image = textureLod(uMirrors, at, .58 + pitch() * .21);
                dark += image.r;
                if (shoal > .0) {
                    vec2 ripple = slope * vec2(.434, 1.42);
                    vec2 ref = .5 + (p + ripple - uSkim.xy) / uSkim.zw * vec2(1., -1.);
                    stone += textureLod(uMirrors, ref, 1.92 + pitch() * .6).gba / 7.;
                }
            }
            vec3 ray = glint(p, slope, rough);
            total += ray * ray;
        }
        vec3 radiance = sqrt(total / 7.);
        float coastShadow = rocksFromHere(p, near);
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
        float outcrop = rocksFromHere(p, near);
        scatter = .577 * seaMist(sampleAt, 1542.) * (1. - .824 * outcrop);
        scatter *= bell(h / .15) * (.73 + .273 * near);
    }
    float blur = .071 * wetting + scatter;
    vec3 fog = mix(vec3(.165, .215, .294), vec3(.533, .616, .7), dawn);
    c = mix(c, fog, blur);
    c += vec3(.164, .093, .053) * wetting * bell((p.x - uSun.x) / .397) * uSun.z;
    vec3 lakeLight = reflection(p, c, normal, h);
    if (shoal > .0) {
        vec3 reflected = vec3(stone.y, stone.x, stone.x * 1.24);
        reflected += vec3(.016, .031, .047) * stone.z * (1. - .51 * uLight.y);
        lakeLight = lakeLight * (1. - .884 * stone.z * shoal) + reflected * shoal * .746;
        lakeLight *= 1. - .394 * shelter * shoal;
        vec3 glimmer = mix(vec3(.372, .459, .532), vec3(.731, .552, .343), uSun.z);
        lakeLight += glimmer * (waterEdge * .17 + .273 * drops.z) * (1. - .64 * uLight.y) * shoal;
    }
    return mix(lakeLight, vec3(.009, .019, .027), dark * (.092 - .027 * uLight.z));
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

vec3 aerial(vec3 c, vec2 p, float distance, float alpha, float water) {
    float range = (eye.z + uTravel.z) * lens / max(.004, p.y - horizon);
    if (water > .999 && range < 275.) return c;
    distance = mix(distance, range, water);
    vec2 valley = plane(p, 1450., .0);
    float mist = streamers(valley, p, distance);
    float level = smoothstep(.372, .811, p.y);
    float softness = bell((p.y - .746) / .141);
    float shore = smoothstep(188., 1440., distance);
    vec3 vapour = mix(vec3(.284, .383, .485), vec3(.662, .721, .788), shore);
    vapour += vec3(.17, .083, .012) * bell((p.x + .154) / .32) * level * (.32 + uLight.x);
    vapour = screenLight(vapour, p, .426);
    vec2 shadeAt = riverAt(p - vec2(.02 + .02 * p.x, .123 + .062 * p.y));
    float shadow = textureLod(uFlock, shadeAt, 5.37).a;
    vapour *= 1. - sat(shadow * .681) * shore;
    float lower = mix(1., smoothstep(339., 1584., distance), water);
    c = mix(c, vapour, sat(mist + softness * (.114 + .092 * uLight.w) * shore) * lower);
    float inlet = seaMist(p, distance);
    if (inlet > .001) {
        float fire = uSun.z * bell((p.x - uSun.x) / .664);
        vec3 bank = vapour * (.847 + .111 * uBank.z) + vec3(.182, .112, .041) * fire;
        c = mix(c, bank, inlet * (1. - .089 * water));
    }
    if (uBreach.y > .0) c = hazeAt(c, p, distance, water, shadow);
    if (water > .999) return c;
    c = shower(p, c, level, distance, alpha);
    return mix(c, rainyLight(c, p, distance, alpha), 1. - water);
}

void main() {
    vec2 p = windowAt(gl_FragCoord.xy);
    vec2 st = coast(p);
    vec3 data = textureLod(uShelter, st, pitch()).rgb;
    float shadow = weather(vec3(vec2(p.x, p.y - .54) * vec2(.112, .055) + uAir.xy, uAir.z)).x;
    float diffuse = .858 + .292 * shadow;
    vec3 c = vec3(0.);
    float carry = 1.;
    float fogDepth = 0.;
    for (int i = 0; i < 2; i++) {
        vec4 rock = i == 0 ? headland(p, .0, pitch()) : lowerRidges(p, .0, pitch());
        if (rock.a > .001) {
            float depth = (i == 0 ? capeDepth : spurDepth(p)) - uTravel.y;
            vec3 wall = screenLight(rock.rgb * (diffuse / max(.01, rock.a)), p, 1.);
            c += carry * rock.a * aerial(wall, p, depth, 1., 0.);
            fogDepth += carry * rock.a * smoothstep(57., 1782., depth);
            carry *= 1. - rock.a;
        }
        if (carry < .001) break;
    }
    if (carry > .001) {
        float water = p.y > horizon ? data.g : 0.;
        float distance = depthAt(data.b);
        float alpha = data.r;
        vec3 valley = vec3(0.);
        if (alpha < .999) valley = skyAt(p) * (1. - alpha);
        if (alpha > .001) {
            vec3 land = textureLod(uTerrain, st, pitch()).rgb / max(alpha, .01);
            if (data.g > .001 && p.y < horizon) {
                float drop = sqrt(max(.005, p.y - .522));
                vec3 plume = vec3(3.23 * p.x, .62 * drop - uDrift.w, uVeil.y);
                float spray = weather(plume).y - .5;
                land += vec3(.81, .935, 1.) * (spray + .28 * uCoast.x - .082) *
                        (data.g * (.327 + .207 * uCoast.x));
            }
            land *= diffuse;
            vec3 wall = screenLight(land, p, 1.);
            if (water > .001) wall = mix(wall, lake(p, land), water);
            valley += wall * alpha;
        }
        c += aerial(valley, p, distance, alpha, water) * carry;
        fogDepth += carry * smoothstep(57., 1782., distance) * (1. - water);
    }
    vec4 birds = textureLod(uFlock, riverAt(p), 0.);
    if (uStill > .0) {
        float distanceHaze = mix(.29, .862, fogDepth);
        float field = cloud(vec3(p * vec2(.246, .32), .16) + uAir.xyz);
        vec3 light = vec3(.623, .699, .792) * (.688 + .461 * field);
        light *= 1. - .62 * uLight.y;
        float cold = dot(c, vec3(.26, .56, .18));
        vec3 silver = vec3(.738, .869, 1.043) * cold;
        c = mix(c, mix(silver, light, distanceHaze * (.47 + .52 * field)), uStill);
        birds *= 1. - .79 * uStill;
    }
    c = (1. - birds.a) * c + birds.rgb;
    c = finish(c, p);
    float grain = (rand(gl_FragCoord.xy + uGrain) - .5) * .0041;
    result = vec4(c + grain, 1.);
}
