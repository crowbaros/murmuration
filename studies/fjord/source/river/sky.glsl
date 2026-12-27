vec4 billows() {
    vec2 at = (gl_FragCoord.xy - uBankView.xy) / uBankView.z;
    return textureLod(uDeck, at / vec2(textureSize(uDeck, 0)), .0);
}
// Follow the incoming ray back to the same cloud that lies between
// the observer and the sun or Moon. Pass the water's true range here.
float lightThroughCloud(vec2 p, float distance) {
    vec3 ray = vec3(p.x / lens, 1., (horizon - p.y) / lens);
    vec3 hit = eye + uTravel.xyz + ray * min(distance, 4100.);
    float cover = cloudOver(hit);
    float light = .48 + .52 * mix(uSun.z, uMoon.z, uBeam.w);
    return (.53 - cover) * light * (1. - .73 * uLight.z) * (1. - .85 * uOrbit.w);
}
float blueHour() {
    return (1. - uLight.y) * (1. - .92 * uLight.z) * (1. - .86 * uSun.z);
}
vec3 eveningLight() {
    float after = 1. - smoothstep(.18, .39, uScatter.y);
    float cold = smoothstep(.53, .839, uScatter.y);
    vec3 ochre = mix(vec3(1., .631, .329), vec3(1., .359, .174), after);
    return mix(ochre, vec3(1., .604, .574), cold);
}
float crack(vec2 p) {
    vec2 delta = p - vec2(-.132, .627);
    delta.y -= .021 * sin(5.1 * p.x + .8);
    float fire = ellipse(delta / vec2(.31, .083));
    return fire * (.789 + .211 * uCoast.w);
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
    float cool = blueHour();
    vec3 exposed = evening * winter;
    exposed = mix(exposed, exposed * vec3(.923, .961, 1.021), cool * mountain);
    return mix(exposed, midnight, night);
}
float starsAt(vec2 q, float pixel, float seed) {
    vec2 cell = floor(q);
    float light = rand(cell + seed);
    if (light < .947) return .0;
    vec2 centre = .164 + .672 * vec2(rand(cell + 17.), rand(cell + 91.7));
    vec2 d = fract(q) - centre;
    float power = smoothstep(.947, 1.002, light);
    float size = .012 + .029 * power * power;
    float radius2 = size * size + .428 * pixel * pixel;
    float falloff = dot(d, d) / radius2;
    float beam = exp(-falloff) + .079 * exp(-.193 * falloff);
    float flux = size * inversesqrt(radius2);
    return beam * (.19 + .78 * power) * flux;
}
vec3 starlight(vec2 p, float cover) {
    vec3 ray = normalize(vec3(p.x, lens, horizon - p.y));
    vec3 pole = uSolarDisc.x > .0 ? uPole.xyz : normalize(vec3(-.136, .447, .872));
    // At either geographic pole the horizontal projection vanishes.
    // Keep the same local east axis as the 245 degree inlet bearing.
    vec3 east = abs(pole.z) > .99999 ? vec3(-.42261826, -.90630779, 0.)
                                     : normalize(vec3(pole.y, -pole.x, 0.));
    vec3 north = cross(pole, east);
    float angle = turn * fract(uAnvil.w);
    float projected = lens * 1.521 / (1. + dot(ray, pole));
    vec2 axis = vec2(dot(ray, east), dot(ray, north)) * projected;
    vec2 q = mat2(cos(angle), sin(angle), -sin(angle), cos(angle)) * axis;
    float pixel = projected * uView.w / (lens * uPixels.y);
    vec2 w = vec2(q.x * .452 + .892 * q.y, q.x * .892 - .452 * q.y);
    vec2 glimmer = weather(vec3(w * vec2(.129, .378), .417));
    vec2 dark = weather(vec3(w * .718, .486));
    float dust = bell((w.y + .794 - .137 * (glimmer.y - .5)) / .147);
    float field = bell((w.y + .817 + .116 * (dark.x - .5)) / .373) * (.392 + .964 * glimmer.y);
    float haze = field * (.012 + .037 * dark.y) + dust * (.009 + .047 * glimmer.x);
    float stars = starsAt(q * 56., pixel * 56., 71.31);
    float dustStars = starsAt(q * 128., pixel * 128., .27) * (.193 + .54 * dust);
    float bright = starsAt(q * 22., pixel * 22., .792);
    float power = .784 * stars + 1.13 * bright + dustStars;
    float visible = (1. - .914 * uLight.z) * (1. - .517 * cover);
    float glare = ellipse((p - uMoon.xy) / vec2(.546, .494));
    float moon = 1. - glare * uMoon.z;
    float strength = visible * moon * (1. - smoothstep(.23, .561, p.y));
    vec3 colour = mix(vec3(.682, .788, 1.), vec3(1., .878, .693), dark.x);
    return strength * (haze * vec3(.694, .796, .95) + power * colour);
}
vec3 moonlight(vec3 sky, vec2 p, float cover) {
    vec2 screen = (p - uMoon.xy) / uMoon.w;
    float r2 = dot(screen, screen);
    float event = uOrbit.z;
    float shade = uOrbit.w;
    float opening = 1. - cover * (.69 - .56 * event);
    float haze = (.44 + .56 * opening) * uMoon.z;
    if (uSolarDisc.x > .0) haze *= .5 + .5 * uLunarLight.z;
    vec3 light = vec3(.841, .905, 1.);
    float radius = sqrt(r2);
    float beam = bell((radius - 1.) / .247);
    float aura = .256 * exp(-.173 * r2) + .117 * exp(-.023 * r2) + .048 * beam;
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
    if (uSolarDisc.x > .0) sun = uLunarLight.xyz;
    float incidence = dot(n, sun);
    float diffuse = sat(dot(reliefN, sun));
    float glow = pow(max(.0001, diffuse), .278);
    float mare = clamp(.66 + 1.61 * (soil.x - .61), .219, .946);
    float earthshine = .067 + .083 * mare;
    float illuminated = smoothstep(-.021, .071, incidence);
    vec3 surface = vec3(.328, .474, .721) * earthshine;
    surface += vec3(1.121, 1.115, 1.093) * mare * glow * illuminated;
    float lightThrough = uMoon.z * (.46 + .54 * opening);
    if (uSolarDisc.x > .0) lightThrough = sqrt(lightThrough) * smoothstep(.28, .86, uLight.y);
    vec3 disc = surface + sky * (.047 + .16 * cover);
    disc = mix(sky, disc, .436 + .564 * illuminated);
    float delta = clamp(uView.w / (uMoon.w * uPixels.y), .001, .104);
    float disk = 1. - smoothstep(1. - delta, 1. + delta, radius);
    vec3 moon = mix(sky, disc + (1. - illuminated) * sky * .327, disk * lightThrough);
    // The unlit side disappears into a bright sky. Only the sunlit ground
    // adds contrast through the haze, without throwing light onto the lake.
    float pale = disk * uLunarLight.w * (.18 + .31 * opening) * mare * glow * illuminated;
    return mix(moon, vec3(1.), pale);
}
vec3 moonVeil(vec3 c, vec2 p, float base) {
    vec2 d = p - uMoon.xy;
    float gap = ellipse(d / vec2(.189, .128));
    float halo = ellipse(d / vec2(.641, .41));
    vec2 q = vec2(p.x - .17 * p.y, p.y + .131 * p.x) * vec2(.364, .72);
    vec3 trail = vec3(uVeil.x, uAir.x, uAir.z);
    vec3 a = vec3(q, .139) + trail;
    vec2 curl = weather(vec3(q * .57, .14) + trail.zxy);
    a.xy += .076 * (curl - .5);
    a.z += .076 * (curl.x - .5);
    vec2 low = weather(a);
    vec2 mid = weather(a * 2. + vec3(.017 * (low - .5), .0));
    vec2 top = weather(4. * a + vec3(.058 * (mid - .5), .073 + uAir.y));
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
    float cloudGlow = silver * (.027 + .182 * edge + .085 * wisps);
    vec3 light = vec3(.69, .841, 1.) * cloudGlow;
    vec3 occluded = c * (1. - .834 * veil) + vec3(.053, .082, .129) * veil;
    vec3 result = occluded + light * (.18 + .82 * wisps);
    float folds = .233 + .371 * uSun.w;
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
    a.xy += .103 * (billow - .5);
    a.z += .079 * (billow.x - .5);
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
    vec3 warm = eveningLight();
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
vec3 underCloud(vec3 c, vec2 p) {
    vec4 bank = billows();
    float veil = bank.a;
    if (veil < .002) return c;
    vec3 shape = bank.rgb / max(veil, .003);
    float altitude = horizon - p.y;
    float warmth = uSun.z;
    float night = uLight.y;
    float haze = smoothstep(.119, .479, altitude);
    vec2 sun = mix(uSun.xy, uMoon.xy, uBeam.w);
    float nearSun = ellipse((p - sun) / vec2(.513, .329));
    float narrow = ellipse((p - sun) / vec2(.183, .147));
    float close = ellipse((p - sun) / vec2(.073, .079));
    float shine = shape.x;
    float shadow = shape.z;
    vec2 skyRay = vec2(p.x, lens) / max(.127, altitude);
    vec3 base = vec3(skyRay * vec2(.117, .091), .486) + uAnvil.xyz;
    vec2 eddies = weather(base * 2.);
    vec2 fringe = weather(base * 5. + vec3(.064 * (eddies - .5), .397));
    vec2 folds = weather(base * 11. + vec3(.077 * (fringe - .5), .41));
    float wear = dot(fringe - .5, vec2(.27, .227)) + dot(folds - .5, vec2(.19, .09));
    float fleece = dot(eddies - .5, vec2(.493, .207)) + wear;
    float exposure = .428 + .238 * shine - .174 * shadow + .229 * fleece + .152 * shape.y;
    vec3 ice = vec3(.771, .893, 1.081);
    vec3 overcast = ice * (exposure * (.957 + .038 * nearSun) + .052 * uScatter.w);
    vec3 warm = mix(vec3(.974, .732, .574), eveningLight(), .46 * warmth);
    vec3 fire = mix(vec3(.983, .968, .921), warm, .19 + .73 * warmth);
    float scattering = (.096 + .161 * (1. - haze) + .311 * nearSun) * (.412 + .601 * shine);
    float edge = (4. * veil * (1. - veil)) * (.64 + .47 * shine + .813 * wear);
    overcast += fire * (.211 + .789 * warmth) * scattering;
    overcast += fire * edge * (.041 + .186 * warmth * nearSun);
    overcast *= 1. - .156 * uLight.z;
    overcast *= 1. - vec3(.042, .119, .226) * warmth;
    vec3 midnight = vec3(.472, .647, .971) * (.032 + .183 * exposure + .061 * shine);
    float glow = (1. - .63 * uOrbit.w) * uMoon.z;
    float nearby = (.213 * nearSun + .369 * narrow + .169 * close) * glow;
    midnight +=
        vec3(.659, .773, 1.) * ((.067 + .581 * shine) * nearby + edge * (.039 + .593 * nearby));
    float limit = (.57 + .28 * haze) * smoothstep(.112, .204, altitude);
    float clearing = sat(veil + .964 * wear * veil * (1. - veil));
    float strength = limit * (1. - .36 * (1. - haze) * nearSun);
    float eclipse = 1. - .634 * uOrbit.z * narrow;
    float gold = crack(p) * (.23 + .77 * uLight.x);
    overcast += gold * vec3(.311, .116, .027) * (.639 + .281 * shine);
    vec3 clouds = mix(shoulder(overcast), midnight, night);
    return mix(c, clouds, strength * clearing * eclipse);
}
// Draw the far limb through high haze, behind the moving cloud bank.
// Measure the lunar silhouette in angular radii, even at a screen edge.
vec3 sunlight(vec3 c, vec2 p, float shadow) {
    vec2 d = (p - uSun.xy) / uSolarDisc.x;
    float pixel = uView.w / (uPixels.y * uSolarDisc.x);
    float radius = length(d);
    float limb = 1. - smoothstep(1. - pixel, 1. + pixel, radius);
    float moon = uMoon.w / uSolarDisc.x;
    float clear = smoothstep(moon - pixel, moon + pixel, length(d - uSolarDisc.yz));
    float beam = uSolarDisc.w * (1. - .72 * shadow);
    vec3 amber = mix(vec3(1.05, 1.03, .954), vec3(1.085, .982, .789), uLight.x);
    return mix(c, max(c, amber), beam * clear * limb);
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
    float low = smoothstep(.061, .564, p.y);
    float centre = bell((p.x + .113) / .68);
    float milk = sat(.473 + .381 * uLight.x + .289 * uCoast.y);
    float height = 1. - smoothstep(.24, .61, p.y);
    float sunset = uSun.z * (.56 + .44 * centre);
    float clarity = (1. - uLight.y) * (1. - .56 * uLight.z);
    float amber = 1. - smoothstep(.16, .447, uScatter.y);
    float violet = smoothstep(.549, .786, uScatter.y);
    vec3 twilight = c;
    float shadeAbove = smoothstep(.45, .93, shadow);
    vec3 deep = vec3(.133, .198, .251) + vec3(.083, .134, .211) * shadeAbove;
    float value = dot(c, vec3(.286, .54, .174));
    vec3 silver = mix(deep, c, sat(.112 + 1.03 * value));
    twilight = mix(twilight, silver, (1. - .51 * low) * (.291 + .57 * clarity));
    vec3 copper = mix(vec3(.133, .061, .048), vec3(.047, .118, .249), amber);
    twilight *= 1. - (.11 + height * (.138 + .131 * shadeAbove)) * sunset;
    twilight *= 1. - copper * sunset * low;
    twilight += vec3(.142, .009, .059) * violet * sunset * low;
    vec3 high = vec3(.716, .814, 1.) * (.42 + .61 * value);
    twilight = mix(twilight, high, (.054 + .26 * violet) * height);
    float shaft = crack(p);
    twilight += shaft * vec3(.16, .078, .016) * (.736 + .571 * uScatter.w);
    vec3 gap = vec3(1., .882, .719) * (.92 + .16 * value);
    vec3 sunrise = mix(gap, vec3(1., .687, .514), smoothstep(.34, .94, shadeAbove));
    float nearLight = (.27 + .73 * centre) * low;
    float warmLight = .11 * (1. - uSun.z) * nearLight * milk * (1. - .67 * shadeAbove);
    twilight += warmLight * vec3(1., .823, .646);
    float embers = smoothstep(.511, .661, p.y) * sunset;
    twilight += eveningLight() * sunset * (.152 * nearLight + .277 * shaft);
    twilight = mix(twilight, sunrise, sat(1.08 * shaft * milk + .146 * embers));
    c = mix(c, shoulder(twilight), clarity);
    if (uPole.w > .0) {
        // Let high sunlight cool the evening plate without bleaching out
        // the striations in the cloud. Keep the low amber light at dusk.
        vec3 daylight = mix(vec3(.364, .537, .737), vec3(.861, .911, .964), low);
        daylight = mix(daylight, vec3(.568, .637, .715), uSun.w * (.26 + .59 * shadow));
        c = mix(c, daylight * (.584 + .719 * value), uPole.w * .79 * clarity);
    }
    if (uLight.y > .52) {
        float dark = smoothstep(.52, .964, uLight.y);
        c += starlight(p, shadow) * dark;
    }
    if (uSolarDisc.w > .0) c = sunlight(c, p, shadow);
    if (uMoon.z > .001 || uLunarLight.w > .001) {
        float gap = ellipse((p - uMoon.xy) / vec2(.52, .339));
        float corona = (.05 + .11 * uOrbit.z) * (.41 + .59 * shadow) * gap;
        c += vec3(.59, .783, .96) * corona * uMoon.z;
        c = moonlight(c, p, shadow);
        if (uMoon.z > .001) c = moonVeil(c, p, shadow);
    }
    return underCloud(c, p);
}
