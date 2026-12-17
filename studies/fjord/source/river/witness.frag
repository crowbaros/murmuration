uniform sampler3D uWeather;
uniform vec4 uCentre;
uniform vec4 uPassing;
centroid in vec3 plumeNormal;
centroid in vec2 exposure;
centroid in vec3 toLens;
centroid in vec2 signal;
centroid in vec3 vane;
centroid in float dorsal;
centroid in vec3 localPosition;
flat in int kind;
out vec4 result;

float spec(vec3 n, vec3 v, vec3 l, float falloff) {
    vec3 h = normalize(normalize(l) + v);
    return pow(max(0., dot(n, h)), falloff);
}
#ifdef ROOST
uniform sampler2D uRock;
uniform vec3 uLookout;
uniform vec4 uVigil;
uniform vec4 uReach;
uniform vec4 uDeparture;

vec3 eyeSky(vec3 n, vec3 v) {
    float radius = length(signal);
    vec2 spoke = signal / max(.32, radius);
    float angle = atan(signal.y, radius < .12 ? .12 : signal.x);
    float spread = length(fwidth(spoke));
    vec2 fibre = textureLod(uWeather, vec3(spoke * .174, radius * .088), 0.).rg - .5;
    float ring = smoothstep(.529, .631, radius) * (1. - smoothstep(.831, .984, radius));
    float bars = .22 * sin(39. * angle + 3.1 * fibre.x) + .14 * cos(59. * angle + 2.9 * fibre.y);
    float grain = .971 + (bars + .86 * fibre.x) * (1. - smoothstep(.04, .139, spread));
    vec3 iris = vec3(.131, .098, .086) * ring * grain * (.46 - .622 * signal.y);
    vec3 pupil = vec3(.012, .016, .026) + iris;

    vec3 ray = reflect(-v, n);
    vec3 footprint = max(fwidth(ray), vec3(.019));
    float bearing = ray.x + .23 * ray.y;
    float ridge = .51 + .17 * sin(7.7 * bearing + 1.32) + .059 * sin(18.7 * bearing);
    float fringe = 1. - smoothstep(.03, .16, fwidth(bearing));
    ridge += fringe * (.037 * sin(47. * bearing) + .025 * cos(75. * bearing));
    float blur = .019 + .51 * footprint.z + .12 * footprint.x;
    float sky = smoothstep(ridge - blur, ridge + blur, ray.z);
    float inlet = bell((ray.x + .397) / .382) + .905 * bell((ray.x - .409) / .323);
    float band = ray.z + .096 * ray.x - .74;
    float cloud = 1. - smoothstep(.103, .215 + blur, abs(band));
    float light = (.078 + .499 * inlet * cloud) * sky * smoothstep(.0, .416, -ray.y);
    float glass = 1. - smoothstep(.677, .976, radius);

    vec2 lens = vec2(.148, .201);
    vec2 width = sqrt(lens * lens + .117 * footprint.xz * footprint.xz);
    vec2 opening = localPosition.y < .0 ? vec2(-.503, .47) : vec2(.624, .402);
    opening.x += .096 * (ray.z - opening.y);
    vec2 sun = (ray.xz - opening) / width;
    float sunlit = ellipse(sun) * lens.x * lens.y / (width.x * width.y);
    float lit = smoothstep(.301, .542, ray.y) * sunlit;
    vec3 gleam = mix(vec3(.731, .846, 1.), vec3(1., .891, .774), 1. - uLight.y);
    gleam *= lit * (.88 + .055 * uSun.z);
    float bough = bell((radius - .884) / .063) * smoothstep(.21, .89, -signal.y);
    float wet = spec(n, v, vec3(.739, -.683, .99), 221.);
    float ambient = 1. - .63 * uLight.y + .19 * uMoon.z;
    vec3 reflected = vec3(.767, .874, 1.) * (light * glass + .111 * bough + .117 * wet);
    return (pupil + reflected + gleam) * ambient;
}

vec3 eyeRim(vec3 color, vec3 n, vec3 v, vec3 cool, float air) {
    float moisture = spec(n, v, vec3(.313, -.83, .62), 12.);
    float ice = spec(n, v, vec3(-.477, -.75, .763), 64.);
    float inlet = spec(n, v, vec3(-.691, -.547, .915), 13.);
    float ridge = spec(n, v, vec3(.858, -.391, .731), 34.);
    float amber = spec(n, v, vec3(-.704, .73, .419), 121.);
    color *= vec3(.39, .464, .55);
    color += cool * (.024 + .196 * moisture + 1.43 * ice + .42 * inlet + .283 * ridge);
    if (kind == 10) {
        float crest = vane.z > .5 ? .09 : -.18;
        float width = sqrt(.067 + .27 * square(fwidth(signal.y)));
        float line = bell((signal.y - crest) / width) * (.291 / width);
        float corner = 1. - smoothstep(.61, .962, abs(signal.x));
        float pool = bell((signal.x + .384) / .481) + .47 * bell((signal.x - .31) / .328);
        float glimmer = .191 * sin(signal.x * 27.) + .121 * sin(signal.x * 45.);
        color += cool * line * corner * (.169 + 1.554 * pool + glimmer) * (.54 + .46 * n.z);
    }
    return color + vec3(.361, .282, .215) * amber * air;
}

vec3 billLight(vec3 color, vec3 n, vec3 v, vec3 cool, float sky) {
    vec3 grain = localPosition;
    grain.z += (.089 + .481 * grain.x) * grain.x;
    vec3 growth = grain * vec3(1.69, 9.3, 12.9);
    vec3 scuff = localPosition * vec3(13.7, 9.6, 12.1);
    vec2 bands = textureLod(uWeather, growth, 0.).rg - .5;
    vec2 pits = textureLod(uWeather, scuff, 0.).rg - .5;
    float clarity = 1. - smoothstep(.61, 2.73, 96. * length(fwidth(growth)));
    float sharp = 1. - smoothstep(.39, 1.63, 96. * length(fwidth(scuff)));
    float chip = smoothstep(.183, .331, pits.y + .214 * bands.y) * sharp;
    float marks = (.135 * bands.x + .154 * bands.y) * clarity +
                  (.274 * pits.x + .247 * pits.y) * sharp + .164 * chip;
    color *= vec3(.457, .551, .653) * (.928 + marks);
    if (kind == 12) return color * .318;
    if (kind == 15) {
        float polish = spec(n, v, vec3(.09, -.42, .73), 11.);
        return (color * .82 + cool * (.792 + .513 * polish)) * (.914 + .711 * marks);
    }
    float shadow = smoothstep(.23, .308, localPosition.x);
    float tip = smoothstep(.304, .391, localPosition.x);
    float lift = smoothstep(.163, .83, n.z);
    float shine = spec(n, v, vec3(-.341, -.552, .471), 18.);
    float light = spec(n, v, vec3(.41, -.71, .546), 23.);
    float inlet = (.24 + .451 * shine) * (.398 + .602 * shadow);
    float crest = spec(n, v, vec3(.717, .439, .81), 9.);
    float upper = .522 - .303 * lift + .146 * sky + .238 * crest;
    float lower = .128 + .41 * smoothstep(-.442, .11, n.z);
    float polish = kind == 11 ? upper : lower;
    color *= .736 + .387 * shadow - .229 * tip;
    color += cool * max(0., inlet + polish + .213 * light + marks * (.747 + .39 * shine));
    if (kind == 11 || kind == 13) {
        float side = abs(vane.y);
        float lip = smoothstep(.67, .968, side);
        float burnish = smoothstep(.63, .994, side) * (1. - smoothstep(.12, .643, vane.x));
        vec3 curve = vec3(grain.x + .036 * grain.z, grain.y, grain.z);
        vec3 cut = (curve + .002 * vec3(bands.y, .0, bands.x)) * vec3(42.2, 18.4, 12.2);
        vec2 wear = textureLod(uWeather, cut, 0.).rg - .5;
        float focus = 1. - smoothstep(.42, 1.92, 81. * length(fwidth(cut)));
        float scratch = smoothstep(.186, .347, wear.g + .22 * bands.x);
        float etched = smoothstep(.21, .321, wear.r + .17 * wear.g);
        float grainLight = (.181 * wear.r + .253 * scratch + .252 * etched) * focus;
        color += cool * (grainLight * (.12 + .19 * sky + .97 * lip) + .19 * burnish);
        color += vec3(.025, .019, .014) * uSun.z * shadow * (1. - tip) * sky;
    }
    if (kind == 13) {
        float flake = smoothstep(.129, .314, pits.g + .13 * pits.r + .309 * bands.g);
        color += cool * sharp * flake * (.151 + .179 * sky);
        color *= .564 + .583 * smoothstep(-.659, .243, n.z);
    }
    return color * (.69 + .31 * shadow) * vec3(.931, .89, .901);
}

vec3 coastalBarbs(vec3 color, vec3 n, vec3 v, float air, float highlights) {
    float direction = .724 + .641 * vane.x + .472 * vane.z;
    float line = signal.x - direction * abs(signal.y);
    line += .00054 * sin(7.54 * vane.x + .93 * vane.y + 13.4 * vane.z);
    vec2 fibres = vec2(line, signal.y) * vec2(12.72, 9.67);
    vec2 band = textureLod(uWeather, vec3(fibres, 3.77 * vane.z), .0).rg - .5;
    float clarity = 1. - smoothstep(.389, 1.28, 96. * length(fwidth(fibres)));
    float crest = bell(vane.y / .203) * (1. - smoothstep(.54, .94, vane.x));
    float fringe = smoothstep(.695, .976, abs(vane.y));
    float tips = smoothstep(.143, .86, vane.x);
    float barb = sin(line * 2771. + .82 * band.r + 4.03 * vane.z);
    float fine = 1. - smoothstep(1.24, 3.06, 2771. * fwidth(line));
    float softness = (.51 * band.r + .614 * band.g) * clarity + .081 * barb * fine;
    float glint = spec(n, v, vec3(-.619, -.734, .718), 9.);
    float cover = .907 + .074 * tips + .052 * crest - .051 * fringe;
    vec3 silk = mix(vec3(.034, .049, .066), vec3(.057, .075, .095), vane.z);
    silk *= .174 + .44 * glint;
    float shine = mix(.59, 1.31, smoothstep(-.081, .671, n.z));
    vec3 plumage = color * cover + silk * (tips + .721 * crest) * highlights * air * shine;
    return plumage * (.981 + .68 * softness);
}

vec3 coastalLight(vec3 color, vec3 n, vec3 v, float rim, float open) {
    float low = uLight.y;
    float air = 1. - .557 * low;
    float sky = sat(.48 + .55 * n.z);
    vec3 cool = vec3(.109, .162, .211) * air;
    if (kind == 5 || kind == 6) return eyeSky(n, v);
    if (kind == 7 || kind == 8 || kind == 10) return eyeRim(color, n, v, cool, air);
    if (kind >= 11 && kind <= 15) return billLight(color, n, v, cool, sky);
    if (kind == 21 || kind == 22) {
        vec3 glint = vec3(.023, .226, .291) * (.33 + .67 * sky) * (.54 + .46 * open);
        float shaft = exp(-5.1 * abs(vane.y)) * smoothstep(.6, .81, vane.x);
        float sun = sat(.48 + .71 * n.z) * open;
        vec3 blue = vec3(.17, .276, .344) * (.14 + .97 * shaft) * (.71 + .47 * sun);
        return color * vec3(.707, 1.018, 1.094) +
               (glint + blue) * air * smoothstep(.08, .41, dorsal);
    }
    if (kind < 5 || kind == 9 || kind == 16) {
        vec2 orbit = localPosition.xz * 54.5 - vec2(11.402, 32.867);
        orbit.y += .16 * orbit.x;
        float recess = ellipse((orbit - vec2(.077, .16)) / vec2(1.747, .736));
        float arch = ellipse((orbit - vec2(.07, .65)) / vec2(1.956, .236));
        float nose = smoothstep(.213, .277, localPosition.x);
        float crown = smoothstep(.331, .551, localPosition.z);
        float matte = .47 * spec(n, v, vec3(-.39, -.67, .62), 9.) + .13 * rim;
        vec3 dark = mix(vec3(.766, .847, .986), vec3(.468, .608, .794), crown);
        color *= dark * (1. - .538 * recess) * (1. - .109 * crown);
        color += vec3(.069, .046, .036) * air * (1. - sky) * rim * open * (1. - recess);
        color += cool * (.113 * arch + .158 * matte + .069 * sky);
        float edge = spec(n, v, vec3(-.838, .403, .593), 12.);
        color += vec3(.272, .191, .121) * edge * (.33 + .67 * uSun.z) * crown * open *
                 (1. - smoothstep(.115, .203, localPosition.x));
        if (kind == 16) {
            float form = sat(.39 + .457 * sky + .264 * spec(n, v, vec3(.19, -.53, .73), 12.));
            color += cool * (.189 + .485 * form) * (.45 + .93 * open);
            float shine = spec(n, v, vec3(.427, -.576, .726), 26.);
            float density = .694 + .524 * (vane.z - .45) + .317 * vane.x;
            float crest = 1. - smoothstep(.02, .95, abs(vane.y + .19));
            float grain = textureLod(uWeather, vec3(.8 * signal.x, 4.13 * signal.y, vane.z), 0.).x;
            float shaft = (.064 + .883 * crest + .186 * grain) * smoothstep(.14, .51, vane.x);
            float glint = spec(n, v, vec3(-.391, -.581, .724), 18.);
            float barb = (1671. + 1847. * vane.z) * signal.x + 2.3 * grain;
            float relief = (1. - smoothstep(1.281, 3.092, fwidth(barb))) * sin(barb);
            color *= density * (.503 + .713 * shaft) * (1. + .077 * relief);
            color += vec3(.169, .193, .233) * (shine + .814 * glint) * shaft * open * air;
        }
        float silver = rim * sat(.38 + .62 * n.x + .41 * n.z);
        color += vec3(.083, .137, .244) * silver * open * uMoon.z * (1. - recess);
        if (kind >= 1 && kind <= 4) {
            float tip = smoothstep(.233, .899, vane.x);
            float barb = .749 + .423 * vane.z - .191 * abs(vane.y);
            float glint = spec(n, v, vec3(-.481, -.762, .739), 17.);
            float overlap = (.213 + .787 * tip) * (.477 + .523 * open) * (1. - .761 * recess);
            float nape = (1. - smoothstep(.072, .196, localPosition.x)) * crown;
            float depth = sat(.52 + .537 * (vane.z - .5) + .612 * (open - .68));
            float contrast = mix(.546, .94, crown);
            float tips = (.261 + .819 * depth) * overlap * barb * contrast;
            vec3 frost = vec3(.12, .142, .17) * (.163 + .504 * glint);
            vec3 copper = mix(vec3(.1, .104, .166), vec3(.441, .321, .25), uSun.z);
            float back = (.373 + .627 * rim) * nape * (.12 + 2.11 * edge);
            float cheek = kind == 3 ? .223 : .0;
            color *= .552 + .288 * depth + .122 * tip + cheek;
            color += air * tips * (frost + copper * back);
            float flank = ellipse((orbit - vec2(-1.68, -.51)) / vec2(1.71, 1.31));
            float highlights = (1. - .893 * recess) * (.42 + .58 * open) * crown;
            color += cool * (.477 * flank + .024 * nape) * (1. - recess);
            color = coastalBarbs(color, n, v, air, highlights);
            float shade = (.56 + .44 * smoothstep(.063, .354, orbit.y)) * (1. - .63 * nape);
            color *= mix(vec3(1.), vec3(.963, .887, .859), shade);
            color *= mix(vec3(1.), vec3(.942, .92, .86), nape);
        }
        if (kind == 4) color *= .578;
        if (kind == 3) color += cool * (.13 + .15 * sky) * open * rim;
        return color * (1. - (kind == 16 ? .04 : .163) * nose);
    }
    if (kind >= 18 && kind <= 25) {
        float shine = spec(n, v, vec3(-.248, -.725, .72), 8.);
        float centre = exp(-3.36 * abs(vane.y));
        float root = smoothstep(.46, .83, vane.x);
        float occlusion = smoothstep(.512, .967, open);
        float perched = 1. - smoothstep(.0, .74, uReach.x);
        vec3 ambient = color * vec3(.769, .836, .941) +
                       cool * (.203 * shine + .116 * sky) * (.54 + .46 * open);
        if (kind == 25) {
            float blade = (.133 + .861 * centre) * (.342 + .658 * occlusion);
            color *= vec3(.717, .861, .947) * (.273 + .964 * blade);
            color += cool * (.044 + .584 * blade) * root * (.186 + .914 * sky);
        } else if (kind <= 20) {
            color *= vec3(.381, .555, .754) * (.46 + .49 * occlusion + .338 * centre);
            color += cool * (.074 + .362 * centre) * root * (.37 + .63 * occlusion);
        } else {
            float reflectance = spec(n, v, vec3(-.708, .595, .649), 18.);
            float glow = reflectance * (.338 + .662 * uSun.z) * (.27 + .73 * open);
            glow /= 1. + .39 * glow * uSun.z;
            float soft = smoothstep(.594, .972, vane.x) * (.53 + .47 * open);
            float barbs = .986 + .23 * (vane.z - .57) + .19 * centre;
            vec3 dawn = mix(vec3(.27, .421, .678), vec3(.661, .524, .47), air);
            color = ambient * (.753 + .22 * occlusion) * (.847 + .193 * soft);
            color += dawn * glow * barbs * air;
            color += cool * (.084 + .11 * shine) * soft;
            color += vec3(.048, .091, .167) * uMoon.z * (rim + .39 * shine) * soft;
        }
        return mix(ambient, color, perched);
    }
    return color;
}

vec3 gneiss(vec3 n, vec3 v) {
    vec3 texel = texture(uRock, signal).rgb;
    float strata = dot(texel, vec3(.31, .62, .07));
    float fracture = texture(uRock, signal * 3.31).g - .258;
    float fleck = texture(uRock, signal * 9.97).r - .271;
    float pin = texture(uRock, signal * 14.17).g;
    vec3 noise = textureLod(uWeather, localPosition * .386, .0).rgr;
    float track = dot(noise, vec3(.25, .5, .25));
    vec3 stone = vec3(.312, .373, .47) * (.42 * strata + .42 * sqrt(strata) + .11 * vane.z);
    float grain = dot(texel, vec3(.44, .19, .36)) - .235;
    stone *= .589 + .52 * pin + .95 * fracture + .87 * fleck + 1.28 * grain;
    float iron = smoothstep(.31, .43, track + fracture * .38 - .196) *
                 smoothstep(.28, .47, strata + fleck * .37);
    stone = mix(stone, vec3(.315, .277, .17) * (.34 + strata), iron * .73);
    vec2 detail = vec2(.00049, .0);
    vec2 grad =
        vec2(texture(uRock, signal + detail.xy).g, texture(uRock, signal + detail.yx).g) - texel.g;
    vec3 d = vec3(.57 * fleck + .158 * grain, .347 * fracture, .0) + vec3(grad, .0) * 2.53;
    n = normalize(n + d);
    float light = .284 + .385 * sat(.16 + n.z) + .241 * spec(n, v, vec3(.23, .77, .65), 4.);
    float water = uCoast.x;
    float wet = spec(n, v, vec3(.18, .56, .38), 19.) * (.27 + sat(.64 - strata));
    stone *= (.615 + light) * (1. - water * .31);
    stone += vec3(.331, .42, .54) * wet * (.62 + .78 * water) * (.53 + 1.32 * strata);
    float belly = ellipse((localPosition.xy - vec2(-.093, -.016)) / vec2(.357, .211));
    float contact = 1. - max(uDeparture.w, smoothstep(.014, .38, length(uDeparture.xyz)));
    float landed = 1. - max(uDeparture.w, uReach.w);
    float shade = landed * (1. - exposure.x);
    float shadeSun = landed * (1. - exposure.y);
    float access = (1. - .737 * shade) * (1. - .371 * belly * contact);
    stone *= access;
    float gold = uSun.z * (1. - .938 * shadeSun) * (1. - .377 * contact * belly);
    float glint =
        spec(n, v, vec3(-.092, .85, .38), 29.) * sat(.24 + 1.71 * strata) * (.63 + water * .57);
    stone *= mix(vec3(1.), vec3(1.127, 1.019, .934), gold);
    stone += vec3(.381, .212, .099) * gold * glint * (.76 + fleck);
    stone *= 1. - .731 * uLight.y - .31 * uLight.z;
    return stone;
}
#endif

float furrows(float path, float rate) {
#ifdef ROOST
    if (kind >= 18) rate *= 3.9;
#endif
#ifndef ROOST
    float grain = textureLod(uWeather, localPosition * 1.235, .0).x - .5;
    path += .061 * abs(signal.y) * grain;
    rate *= kind >= 18 ? 3.16 : 1.43;
#endif
    float u = path * rate;
    float fineness = 1. - smoothstep(.11, .51, fwidth(u));
    return fineness * (.56 * sin(turn * u) + .44 * sin(turn * u * .473));
}
vec3 iris(vec3 n, vec3 v) {
    float r = length(signal);
    float shine = spec(n, v, vec3(.86, -.65, .87), 112.);
    float edge = pow(1. - sat(dot(n, v)), 2.);
    float lower = .5 - .5 * signal.y;
    vec3 water = vec3(.194, .261, .348);
    vec3 base = vec3(.02, .025, .037);
    if (kind == 5 || kind == 6) {
        float irisBand = smoothstep(.554, .739, r) * (1. - smoothstep(.817, .996, r));
        float depth = pow(sat(1. - r), 1.8);
        float angle = atan(signal.x, signal.y);
        float radial = .913 + .034 * sin(28. * angle) + .052 * cos(51. * angle);
        vec3 brown = vec3(.13, .087, .049) * radial * (.264 + .657 * lower);
        vec3 globe = base * (1.27 - .66 * depth) + brown * irisBand;
        vec2 centre = vec2(.142 + .094 * v.x + .081 * uSun.x, .264 + .128 * v.z);
        vec2 diff = signal - centre;
        float sky = .164 + dot(n, vec3(.107, .0, .584));
        float horizonLine = signal.y + .113 * v.z - .116 + .37 * signal.x * signal.x;
        float slope = smoothstep(-.081, .116, horizonLine);
        float reflection = .21 * sky + slope * (.537 - .291 * r);
        vec2 glintSize = uPassing.x == 1. ? vec2(.203, .149) : vec2(.164, .117);
        vec2 width = fwidth(signal);
        vec2 extent = sqrt(glintSize * glintSize + .241 * width * width);
        float energy = glintSize.x * glintSize.y / (extent.x * extent.y);
        float window = ellipse(diff / extent) * pow(energy, .647);
        float rim = ellipse((diff - vec2(-.32, -.085)) / vec2(.072, .04));
        float light = ellipse((diff - vec2(.155, -.014)) / vec2(.067, .052));
        float lowerRim = bell((r - .861) / .127) * smoothstep(.2, .86, -signal.y);
        globe += water * (reflection * (.78 + .31 * uMoon.z) + .253 * lowerRim + .29 * edge);
        globe += vec3(.91, .951, .998) * (window * .967 + rim * .36 + light * .516);
        return globe + shine * .238;
    }
    if (kind == 7 || kind == 10)
        return base + water * (.211 + .329 * lower + shine * .937 + .137 * edge);
    return vec3(.047, .057, .078) + water * (.067 + shine * .493 + .116 * edge);
}

vec3 beak(vec3 n, vec3 v, float roughness, float rim) {
    float blaze = spec(n, v, vec3(.52, -.16, 1.14), 16.);
    float polish = spec(n, v, vec3(.04, -.92, .25), 41.);
    float ridge = spec(n, v, vec3(-.26, .4, .84), 14.);
    vec3 axis = localPosition * vec3(1.66, 7.3, 6.9);
    float grain = textureLod(uWeather, axis, .0).g - .5;
    float pits = textureLod(uWeather, localPosition * 14.66, .0).g - .5;
    float textureWeight = 1. - smoothstep(.0019, .0078, length(fwidth(localPosition)));
    float contour = smoothstep(.38, .95, n.z);
    float pith = .29 + .71 * smoothstep(.0, .73, dot(n, v));
    float edge = spec(n, v, vec3(-.584, .878, .379), 49.);
    float keratin = (.64 + .189 * rim + .13 * contour) * roughness;
    keratin += (.19 * grain + .23 * pits) * textureWeight;
    vec3 c = vec3(.034, .041, .056) + vec3(.099, .127, .155) * sat(.233 + .467 * n.z);
    c += vec3(.139, .168, .202) * (blaze + .37 * polish + .762 * ridge) * keratin;
    c += vec3(.063, .081, .114) * contour * (.442 + .23 * pith + grain * .37);
    c += vec3(.245, .31, .371) * (.87 * edge + .347 * rim) * contour;
    c *= 1. + textureWeight * (.391 * grain + .284 * pits);
    if (kind == 12) c *= .317;
    if (kind == 13) c *= .858;
    if (kind == 14) c *= .749;
    if (kind == 15) c += vec3(.189, .216, .275) * (.61 + .45 * rim);
    return c;
}

float striations(float path, float rate) {
    float u = path * rate;
    float slope = fwidth(u);
    float k = floor(u);
    float seed = floor(vane.z * 127. + .5) + rate * .367;
    vec2 streaks = vec2(rand(vec2(k, seed)), rand(vec2(k + 1., seed)));
    float f = smoothstep(.02, .98, fract(u));
    return (mix(streaks.x, streaks.y, f) - .5) * (1. - smoothstep(.471, 1.47, slope));
}

vec3 contourFeathers(vec3 c, vec3 n, vec3 v, float open) {
    float t = vane.x;
    float q = abs(vane.y);
    bool covert = kind == 23 || kind == 24;
    float angle = .617 + 1.075 * t + .41 * vane.z;
    float barbs = signal.x - angle * abs(signal.y);
    barbs +=
        .077 * signal.y * sin(5.75 * t + 7.8 * vane.z) + .00087 * sin(4.94 * t + .514 * vane.y);
    float age = 1. - smoothstep(.002, .009, fwidth(barbs));
    float filament = 1. - smoothstep(.00069, .0061, fwidth(signal.y));
    float comb =
        textureLod(uWeather, vec3(barbs * 9.73, signal.y * 3.147, vane.z * 3.39), .0).g - .5;
    float ripple =
        textureLod(uWeather, vec3(barbs * 2.13, signal.y * 23.1, vane.z * 2.17), .0).g - .5;
    float variation = textureLod(uWeather, localPosition * vec3(1.47, 4.13, 4.54), .0).g - .5;
    float textureWeight =
        (.659 * age * comb + .476 * filament * ripple) * (covert ? .737 : .988) + .293 * variation;
    float split = furrows(barbs, 268.7 + 74.12 * vane.z);
    float fillet = bell(signal.y / .00082) * (1. - smoothstep(.65, .96, t)) * filament;
    textureWeight += .165 * split + .211 * fillet;
    textureWeight +=
        .176 * striations(barbs, 477.) + .211 * striations(barbs - .31 * signal.y, 864.);
    float crease = exp(-q * 7.74);
    float ridge = smoothstep(.227, .964, t);
    float fringe = smoothstep(.67, .988, q);
    float turn = sat(.5 + .53 * n.z);
    float side = sat(dot(n, v));
    float sheen = spec(n, v, vec3(-.24, .51, .775), 15.);
    float back = spec(n, v, vec3(-.19, -.71, .867), 17.);
    float warm = smoothstep(.45, .95, vane.z);
    float air = (.48 + .52 * turn) * (.42 + .58 * open);
    vec3 blue = mix(vec3(.039, .077, .067), vec3(.067, .034, .086),
                    .5 + .5 * sin(5.57 * side + 1.41 * warm));
    float layer = kind == 1 ? .641 : kind == 24 ? .698 : kind == 23 ? .752 : .897;
    float value = .783 + .139 * ridge + .177 * crease - .066 * fringe + textureWeight;
    c *= layer * max(.25, value);
    c += blue * (.105 + .436 * back + .23 * sheen) * air;
    c += vec3(.071, .089, .118) * air * (.11 + .67 * back + .44 * sheen) *
         sat(.36 + .89 * textureWeight + .161 * ridge);
    return c;
}

vec3 plumage(vec3 n, vec3 v, float grain, float rim) {
    bool outer = kind >= 18;
    bool wing = kind == 18 || kind == 20 || kind == 21 || kind == 25;
    bool flight = wing || kind == 23;
    float fibre = furrows(signal.x - .68 * abs(signal.y), outer ? 143. : 412.);
    float ridges = furrows(signal.x + .51 * abs(signal.y), outer ? 39. : 114.);
    float sky = sat(.49 + .56 * n.z);
    float fill = spec(n, v, vec3(.24, .26, .92), 4.8) + .31 * spec(n, v, vec3(-.89, -.29, .32), 8.);
    float frost = spec(n, v, vec3(-.24, -.912, .741), 9.);
    float surface = sky * .54 + .18 + .337 * fill + .061 * rim + .184 * frost;
    float down = .47 + .52 * smoothstep(.0, .915, vane.x);
    float seam = abs(vane.y);
    float fringe = smoothstep(.76, 1., seam);
    float variation = .761 + .419 * vane.z;
    float density = variation * grain * (1. + .069 * fibre + .021 * ridges);
    float small = .57 + .497 * smoothstep(.18, .86, vane.x) - .078 * fringe;
    vec3 base = mix(vec3(.051, .07, .083), vec3(.186, .224, .296), surface);
    vec3 iridescence = mix(vec3(.038, .006, .045), vec3(.008, .052, .051),
                           .5 + .5 * sin(dot(n, v) * 9.34 - .43 + 3.4 * vane.z));
    base += iridescence * rim * (.269 + fill);
    vec3 color = base * density;
    if (wing) {
        float shadow = mix(.58, .942, down) * (.927 + .069 * seam);
        color *= shadow;
        color += vec3(.053, .071, .095) * fringe * sky;
        color += vec3(.04, .04, .051) * smoothstep(.957, 1., vane.x);
    } else if (kind == 19 || kind == 22) {
        color *= .756 + .177 * fill;
    } else if (kind == 0)
        color *= .63;
    else if (kind == 16)
        color *= .65;
    else if (kind == 17)
        color *= .57;
    else
        color *= small * (flight ? .983 : .977);
    if (kind == 2 || kind == 3 || kind == 4) color *= .885;
    float glancing = spec(n, v, vec3(-.34, .74, .42), 39.);
    color += vec3(.9, .615, .412) * uPassing.z * (.079 * rim * rim + .32 * glancing) *
             (.41 + .59 * uLight.x);
    if ((kind == 21 || kind == 22) && uPassing.x < .5) {
        float light = smoothstep(.044, .47, dorsal);
        vec3 ice =
            vec3(.144, .504, .612) * (.657 + .448 * surface) * (.96 + .063 * fibre + .029 * ridges);
        ice += vec3(.139, .147, .165) * fringe * (.21 + .61 * sky);
        if (kind == 22) ice *= .73;
        color = mix(color, ice * grain, light);
    }
    return color;
}
void main() {
#ifndef ROOST
    if (uBrush.y != .0) {
        float height = eye.z + uTravel.z - toLens.z;
        if ((uPassing.x < 3.5 && height < .0) || (uPassing.x > 3.5 && height > .0)) discard;
    }
    if (uPassing.x > 3.5) {
        result =
            uStrait.w != .0 ? vec4(.01, .019, .027, 1.) * uPassing.y : vec4(uPassing.y, .0, .0, .0);
        return;
    }
#endif
    vec3 v = normalize(toLens);
    vec3 n = normalize(plumeNormal);
    float facing = dot(v, n);
    if (facing < 0.) n = -n;
#ifdef ROOST
    if (kind == 26) {
        vec2 plane = windowAt(gl_FragCoord.xy);
        result = vec4(finish(gneiss(n, v), plane), 1.);
        return;
    }
#endif
    float open = sat(mix(exposure.y, exposure.x, smoothstep(-.18, .18, facing)));
    float rim = square(1. - sat(dot(n, v)));
    vec2 field = textureLod(uWeather, localPosition * vec3(1.6, 1.07, 1.9), .0).rg;
    float grain = 1. + .146 * (field.x - .5) + .192 * (field.y - .5);
    vec3 c;
    if (kind >= 5 && kind <= 10)
        c = iris(n, v);
    else if (kind >= 11 && kind <= 15)
        c = beak(n, v, grain, rim);
    else
        c = plumage(n, v, grain, rim);
    if (kind < 5 || kind > 15) c *= mix(.468, 1.105, sqrt(open));
    if (kind == 18 || kind == 20 || kind == 21 || kind == 25) {
        float threads = furrows(signal.x - .773 * abs(signal.y), 83.);
        c *= .986 + .113 * threads + .086 * (field.y - .5);
        c *= .69 + .31 * smoothstep(.48, .85, vane.x);
    }
    vec3 skylight = vec3(.086, .12, .167) * sat(.327 + .673 * n.z);
    float slide = 1. - smoothstep(.073, .166, abs(localPosition.y));
    float crown = smoothstep(.117, .279, localPosition.x);
    if (kind == 1 || kind == 3 || kind == 24) c *= .978 + .168 * slide * (1. - crown);
    if (kind == 18 || kind == 20 || kind == 25 || kind == 23) {
        float softness = smoothstep(.53, 1., vane.x);
        float glint = spec(n, v, vec3(-.664, -.517, .714), 11.);
        c += skylight * (.024 + .136 * rim + .143 * softness * glint);
    }
#ifndef ROOST
    if (kind >= 18) {
        float micro = textureLod(uWeather, vec3(signal * vec2(1.89, 4.18), vane.z), .0).x - .5;
        float seam = abs(vane.y);
        float root = smoothstep(.01, .92, vane.x);
        float layer = smoothstep(.76, .996, seam);
        float softness = smoothstep(.38, .989, vane.x);
        float leading = clamp(.15 + .89 * n.z, 0., 1.);
        float tilt = dot(v, n);
        float angle = dot(normalize(vec3(.38, .916, .214)), n);
        float gloss = spec(n, v, vec3(.11, -.91, .687), 14.);
        float arc = spec(n, v, vec3(-.82, .633, .672), 7.);
        vec3 tint = mix(vec3(.034, .071, .083), vec3(.081, .027, .095),
                        .5 + .5 * sin(9.37 * tilt + angle * 3.3 + 1.63 * vane.z));
        float sheen = .14 + .34 * gloss + .17 * arc;
        c += tint * sheen * (.25 + .7 * leading + .19 * rim);
        if (kind == 18 || kind == 20 || kind == 25 || kind == 21) {
            float path =
                signal.x - abs(signal.y) * (.962 + .57 * root + .128 * vane.z + .094 * micro);
            float strip = path + .0037 * micro + .00141 * cos(37. * path + 22.4 * vane.z);
            float footprint = fwidth(strip);
            float detail = 1. - smoothstep(.0015, .0078, footprint);
            vec3 atlas = vec3(strip * 5.87, signal.y * 1.73, vane.z * 3.467);
            vec2 filaments = textureLod(uWeather, atlas, 0.).rg - .5;
            vec2 coarse = textureLod(uWeather, atlas * vec3(.359, .7, .67), 0.).rg - .5;
            float wear = furrows(strip, 42. + vane.z * 13.);
            float grain = furrows(strip, 114.6 + 27.9 * vane.z);
            float splits = furrows(strip, 63.8 + 5.2 * vane.z);
            float fine = detail * (.57 * filaments.g + .25 * filaments.r) + .238 * coarse.g;
            float iris = sat(.552 + .356 * n.z + .69 * arc + .53 * gloss);
            float distance = signal.y;
            float pen = .00181 * (1. - .729 * root);
            float pixel = max(.000024, fwidth(distance));
            float thickness = pen + .496 * pixel;
            float taper = 1. - smoothstep(.817, .976, vane.x);
            float shaft = bell((distance - .148 * pen) / thickness) * (pen / thickness) * taper;
            float spine =
                bell((distance + 1.42 * pen) / (pen + pixel)) * taper * min(1., .006 / pixel);
            float recess =
                bell((abs(distance) - .0039) / (.0033 + pixel)) * taper * min(1., .011 / pixel);
            float trench = exp(-seam * 3.74);
            float curling = sat(.93 - seam * (.161 - .136 * leading));
            float grainStrength = .65 + .35 * softness;
            float line = striations(strip, 157.);
            float grooves = striations(path, 343.);
            float threads = striations(strip + .013 * distance, 679.);
            float ripple = .228 * line + .315 * grooves + .278 * threads;
            float streaks = fine * .526 + .13 * splits + .116 * grain + .067 * wear + ripple;
            float worn = sat(.539 + filaments.y * detail + coarse.y);
            float chips =
                smoothstep(.798, 1.017, seam + .193 * coarse.y + .166 * filaments.g * detail);
            float tip = smoothstep(.87, 1., vane.x + .068 * coarse.g);
            float edge = max(chips, tip);
            float side = sat(.5 + distance * 133.);
            float sweep =
                (1. - .259 * trench - .123 * recess - .201 * spine) * (.876 + .131 * side);
            c *= curling * sweep * (.901 + .148 * root + .091 * softness);
            c *= max(.374, .94 + grainStrength * streaks + .092 * micro);
            vec3 steel = vec3(.127, .168, .211) * (.372 + .603 * iris + .347 * arc);
            c += steel * (.098 + .052 * seam + .049 * softness) * (1. + .54 * streaks);
            c += vec3(.048, .057, .073) * (.265 + .474 * iris) * (.461 + .67 * wear + .19 * grain) *
                 edge;
            c *= 1. - .237 * layer * (.45 + .55 * softness) - .139 * edge * (1. - worn);
            c +=
                vec3(.218, .254, .319) * shaft * (.39 + .58 * iris + .178 * gloss + .18 * coarse.y);
            c += vec3(.046, .057, .074) * edge * sat(.41 + .917 * worn + .302 * wear);
            c += tint * sheen * (.231 + .579 * softness) * (.87 + coarse.x);
            float fissure = smoothstep(.293, .473, line) * smoothstep(.627, .997, seam);
            c *= 1. - fissure * .397;
        } else if (kind == 24 || kind == 23) {
            float sheet = furrows(signal.x - .968 * abs(signal.y), 228.);
            float facing = sat(.52 + .47 * tilt);
            float mantle = 1. - smoothstep(.18, .774, abs(localPosition.y));
            vec3 blue = vec3(.132, .176, .232) * (.61 + .417 * leading);
            c = mix(c, blue, .203 * mantle);
            float dist = signal.x - 1.13 * abs(signal.y) + .00237 * micro;
            float downy =
                textureLod(uWeather, vec3(dist * 4.14, signal.y * 1.92, vane.z), 0.).g - .5;
            float barb = (.5 * furrows(dist, 118.) + .5 * furrows(dist, 62.)) *
                         (1. - smoothstep(.35, 1.65, 228. * fwidth(dist)));
            float ends = smoothstep(.716, 1., vane.x + .291 * downy);
            float edge = smoothstep(.51, .97, seam);
            float rachis = exp(-seam * 19.);
            c *= .736 + .113 * sheet + .123 * micro + .068 * facing + .24 * downy + .121 * barb +
                 .093 * rachis + .138 * ends;
            c *= .76 + .24 * sqrt(open);
            c += vec3(.045, .067, .091) * (.14 * edge + .187 * ends) *
                 (.65 + .43 * gloss + .34 * leading);
            c += vec3(.054, .071, .097) * gloss * (.07 + .31 * root + .232 * edge);
            c *= .867 + .127 * smoothstep(.074, .369, abs(localPosition.y));
            c += vec3(.01, .023, .036) * rim * leading * softness;
        }
    } else if (kind < 5) {
        float crest = spec(n, v, vec3(.76, .15, 1.04), 14.);
        float contour = smoothstep(-.17, .16, localPosition.x);
        c += vec3(.027, .047, .072) * (crest + .284 * rim) * contour;
    }
#endif
    if (kind == 1 || kind == 2 || kind == 3 || kind == 4 || kind == 23 || kind == 24)
        c = contourFeathers(c, n, v, open);
    if (kind == 21) c *= .85 + .16 * smoothstep(.5, .91, vane.x);
    float distance = uCentre.y;
    vec2 p = windowAt(gl_FragCoord.xy);
    float cover = 1. - inFront(p, distance);
    float fog = smoothstep(23., 913., distance) * (.176 + .195 * uLight.w);
    float weight = .981 - .152 * uLight.z + .061 * uLight.x;
    c *= mix(weight, .438, uLight.y);
    float sunshine = sat(uCoast.y + .628 * uSun.z) * (.18 + .82 * rim);
    float sheenLight = smoothstep(.064, .48, n.z + .33 * n.y);
    c += vec3(.128, .068, .034) * rim * sheenLight * uSun.z;
    c += vec3(.291, .148, .077) * sunshine * (.24 + spec(n, v, vec3(-.56, .796, .49), 11.));
    c += vec3(.081, .116, .158) * uMoon.z * spec(n, v, vec3(uMoon.x, .71, .68), 14.);

    c *= .269 + .731 * (1. - smoothstep(12., 61., distance));
    float colourAtRock = smoothstep(.94, 1.4, -p.x) * .47 + .38 * uPassing.z;
    c += vec3(.067, .084, .106) * colourAtRock * (1. - smoothstep(14., 34., distance)) *
         sat(.48 + rim + .42 * n.z);
    c = mix(c, vec3(.486, .594, .718) * (.54 - .26 * uLight.y), fog);
#ifndef ROOST
    if (uPassing.x == 1.) {
        float reach = 1. - smoothstep(12., 42., distance);
        vec3 sky = mix(vec3(.205, .289, .391), vec3(.314, .241, .181), uLight.x);
        float underwing = sat(.328 - .672 * n.z);
        float frost = pow(rim, 1.26) * sat(.43 + .54 * n.z + .143 * n.x);
        float glow = spec(n, v, vec3(uBeam.x, .68, .461), 8.);
        float fill = spec(n, v, vec3(-.429, -.61, .884), 11.);
        float shine = .067 * underwing + .263 * fill + .371 * glow + .477 * frost;
        if (kind >= 18) {
            float shaft = smoothstep(.67, .99, abs(vane.y));
            shine *= .387 + .659 * shaft + .41 * vane.x;
            shine += .128 * shaft * sat(.57 - .4 * n.z);
            shine += (.036 + .093 * pow(sat(vane.x), 1.4)) * (1. - sat(n.z));
        } else if (kind >= 11 && kind <= 15) {
            shine += .374 * square(sat(n.z)) + .143 * rim;
            float tip = 1. - smoothstep(.444, .486, localPosition.x);
            shine += .127 * tip * (.38 + .62 * sat(n.z));
            if (kind == 12 || kind == 13) shine *= .287;
        } else if (kind == 5 || kind == 6) {
            c += max(vec3(0.), c - .037) * (1.59 * reach);
            shine = 0.;
        } else if (kind >= 7 && kind <= 10) {
            shine *= .18;
        } else {
            float throat = smoothstep(.0, .227, localPosition.x) * (1. - smoothstep(.25, .339, localPosition.x));
            vec3 flow = localPosition * vec3(1.42, 5.91, 5.48);
            flow.z -= 1.42 * localPosition.x;
            float feather = textureLod(uWeather, flow, .0).g;
            float layers = 1. - smoothstep(.002, .008, length(fwidth(localPosition)));
            float fibres = (.381 + 1.32 * feather) * (.718 + .523 * field.r);
            shine += .086 + .292 * sat(.45 + .55 * n.z) + .146 * throat;
            shine *= mix(1., fibres, layers);
            vec2 brow = localPosition.xz - vec2(.274, .069);
            brow.y += .262 * brow.x;
            float arch = ellipse((brow - vec2(-.004, .014)) / vec2(.054, .009));
            float hollow = ellipse((brow + vec2(.006, .001)) / vec2(.038, .016));
            float mantle = smoothstep(.033, .066, abs(localPosition.y));
            float ridge = mantle * (.284 * arch - .227 * hollow);
            shine = max(.0, shine + ridge);
            c *= 1. - .481 * hollow * mantle;
            if (kind == 4) shine += .146 * sat(.26 + n.z);
            if (kind == 2 || kind == 3) shine *= .961;
        }
        c += sky * shine * (.59 + .41 * open) * grain * reach * (1. - .47 * uLight.y);
    }
    if (kind == 21 && uPassing.x < .5) {
        float cyan = smoothstep(.08, .57, dorsal) * smoothstep(.503, .883, vane.x);
        c += vec3(.005, .142, .204) * cyan * (.291 + .56 * sat(n.z + .19) + .182 * rim) *
             (1. - .36 * uLight.y);
    }
    if (kind >= 18 && kind <= 25) {
        float hue = sat(.53 + .58 * n.z - .22 * n.x);
        float sunward = sat(.45 + .82 * n.y - .178 * n.x);
        float boundary = pow(rim, 1.71) * (.146 + .784 * sunward + .21 * hue);
        float red = (uSun.z * .91 + .31 * uLight.x) * (1. - .774 * uFalls.w);
        c *= mix(vec3(.918, .943, .965), vec3(1.061, 1.044, 1.01), hue);
        c += vec3(.253, .134, .046) * boundary * red * (.6 + .4 * sqrt(open));
    }
    if (uPassing.x > 2.5) {
        float wet = 1. - smoothstep(.9, 7., uCentre.z + uTravel.z);
        float shine = .24 + .76 * sat(.44 - n.z);
        vec3 wash = mix(vec3(.097, .153, .192), vec3(.186, .137, .096), uSun.z);
        c += wash * (.087 + .362 * wet + .303 * rim) * shine * (1. - uLight.y * .72);
    }
    if (uFalls.w > .0) {
        float altitude = uFalls.z - toLens.z;
        float rise = smoothstep(67., 141., altitude);
        float close = 1. - smoothstep(28., 123., distance);
        vec3 source = normalize(vec3(uBeam.x, 1., uBeam.y + .15));
        float back = pow(rim, 1.66) * sat(.67 + .41 * n.z + .36 * n.y);
        float polish = spec(n, v, source, 22.);
        float silver = spec(n, v, vec3(.218, .49, .78), 7.2);
        float toward = spec(n, v, vec3(-.09, .96, -.27), 13.);
        float mist =
            (.142 + .181 * sat(.41 + n.z) + .26 * silver + .352 * toward) * (.29 + .71 * open);
        float sunSeen = (.37 + .63 * rise) * uBeam.z;
        float moon = uMoon.z * (1. - .43 * uLight.z);
        float shaft = spec(n, v, vec3(uMoon.x, .89, .365), 16.);
        float fringe = sat(.57 + .44 * n.z - .16 * n.x) * pow(rim, 1.13);
        vec3 steel =
            vec3(.321, .491, .753) * moon * (.17 * shaft + .119 * fringe) * (.37 + .63 * open);
        vec3 amber = mix(vec3(.472, .619, .864), vec3(.972, .756, .551), uSun.z);
        vec3 shade = vec3(.056, .094, .163) * (.53 + .41 * uLight.x + .36 * uMoon.z);
        vec3 scatter = amber * sunSeen * (.283 * back + .211 * polish) * (.283 + .717 * open);
        vec3 wash = shade * mist * (.37 + .91 * uCoast.x);
        float grain = .68 + .29 * field.r + .34 * field.g;
        float weight = (kind == 5 || kind == 6) ? .38 : 1.;
        c *= mix(vec3(1.), vec3(.821, .914, .967), uFalls.w * close);
        c += (wash + scatter + steel) * grain * weight * uFalls.w * (.27 + .73 * close);
    }
    if (uSummit.w > .0) {
        float mist = textureLod(uShelf, peaksAt(p), 0.).a;
        float gap = uSummit.z - uMountain.x;
        float deep = smoothstep(uThermal.w - 52., uThermal.w + 19., uSummit.z) *
                     (1. - smoothstep(-63., 28., gap));
        float density = mist * deep * (1. - exp(-.0127 * max(.0, distance - 2.)));
        vec3 fogColour = textureLod(uShelf, peaksAt(p), 0.).rgb;
        vec3 light = mix(vec3(.568, .684, .827), vec3(1., .76, .56), uSun.z);
        float edge = pow(rim, 2.34) * (.41 + .59 * sat(.31 + n.y));
        c += light * edge * (.139 + .221 * open) * (.314 + .63 * uSun.z) * uSummit.w;
        c = mix(c, fogColour / max(.3, mist), uSummit.w * density);
    }
    if (uWaterFocus.y > 0.) {
        float near = 1. - smoothstep(24., 84., distance);
        float line = bell((p.x - uSun.x) / .34);
        vec3 sunRay = normalize(vec3(uSun.x, lens, horizon - uSun.y));
        float tip = pow(rim, 2.72) * sat(.43 + .79 * n.z - .34 * n.x);
        float silver = spec(n, v, sunRay, 29.);
        float bounce = spec(n, v, sunRay * vec3(1., 1., -1.), 8.) * .68 + .43 * sat(-n.z);
        float warmth = .218 * tip + .231 * silver + .117 * line * bounce;
        vec3 flash = vec3(.927, .579, .345) * warmth * uSun.z;
        vec3 fill = vec3(.049, .092, .152) * (.27 + tip) * (.24 + .86 * uLight.x);
        float sheen = kind == 5 || kind == 6 ? .36 : 1.;
        c += (flash + fill) * uWaterFocus.y * near * sheen * (.32 + .68 * open);
    }
    if (uShallows.x > .0) {
        float near = 1. - smoothstep(16., 67., distance);
        float toward = sat(-v.y);
        float glow = uSun.z * (.135 + .73 * sheenLight);
        vec3 copper = vec3(.249, .146, .083) * glow;
        vec3 dusk = vec3(.036, .05, .069);
        vec3 shade = c / (1. + c * vec3(3.94, 3.38, 2.91)) * .691;
        if (kind == 21 && uPassing.x < .5)
            shade = mix(shade, c, smoothstep(.08, .37, dorsal) * .82);
        shade += dusk * (.21 + .61 * open) * (.54 + .46 * n.z);
        shade += copper * pow(rim, 2.83) * (.133 + .68 * open) * (.07 + .41 * sat(n.z));
        c = mix(c, shade, near * uShallows.x * (.483 + .491 * toward));
    }
    if (uStill > .0) {
        vec3 dew = vec3(.102, .131, .198) * (.41 + .59 * sat(.5 + n.z));
        if (uPassing.x > .5) {
            float haze = smoothstep(5., 39., distance);
            vec3 mist = vec3(.438, .512, .627) * (1. - .62 * uLight.y);
            c = mix(c, mist, uStill * (.08 + .51 * haze));
        } else {
            float fine = spec(n, v, vec3(-.724, -.26, .564), 12.);
            c += dew * uStill * (.066 + .128 * rim + .16 * fine);
            c += vec3(.044, .057, .076) * uStill * uLight.y;
        }
    }
#endif
#ifdef ROOST
    if (kind >= 27) {
        float s = signal.x;
        float a = signal.y * turn;
        float rough = textureLod(uWeather, localPosition * 9.74, .0).g - .5;
        float sky = sat(.481 + .647 * n.z);
        float back = spec(n, v, vec3(-.29, .61, .64), 21.);
        float band = spec(n, v, vec3(.032, -.52, .87), 12.);
        if (kind == 27) {
            float curl = signal.y + .0127 * sin(4.21 * s + a);
            float hairs = striations(curl, 29.) + .37 * striations(curl, 62.);
            float scratch = .317 * hairs + .58 * rough;
            float polish = spec(n, v, vec3(-.094, -.26, .95), 49.);
            c = mix(vec3(.037, .041, .052), vec3(.101, .123, .155), sky);
            c *= .78 + .22 * smoothstep(.0, .3, s) + scratch;
            c += vec3(.231, .268, .303) * (1.18 * polish + .617 * band + .57 * back + .27 * rim) *
                 (1. + scratch);
            c += vec3(.079, .061, .046) * smoothstep(.63, .97, s);
        } else {
            float ankle = kind == 29 ? 1. : .0;
            float turnIn = mix(.0, .143, ankle);
            float face = .5 + .5 * cos(a + turnIn);
            float front = smoothstep(.21, .59, face);
            float cells = 11.71 + 8.83 * ankle;
            float stripe = s * cells + .247 * sin(10.7 * s) + .112 * sin(23.31 * s + 4.7 * ankle);
            float crease =
                stripe + .19 * sin(a - .56) + .041 * cos(a * 4. + s * 16.) + .137 * rough;
            float web =
                5. * signal.y + .117 * sin(7.93 * s) + .278 * sin(3.1 * stripe + .724 * cos(a));
            float side = (1. - front) * (1. - smoothstep(.131, .691, fwidth(web)));
            float walls = bell((fract(web) - .5) / .109) * side;
            float u = crease + .117 * side * cos(turn * web);
            float sharp = 1. - smoothstep(.146, .686, fwidth(u));
            float ridge = bell((fract(u) - .712) / .166);
            float cut = bell((fract(u) - .875) / .142);
            float scute = .077 * striations(u, 1.) + .156 * striations(u, 2.57) + .47 * rough;
            float lip = (ridge * .213 - .383 * cut) * sharp;
            float tone = max(.257, .898 + scute + lip - .316 * walls);
            c = mix(vec3(.068, .066, .073), vec3(.13, .157, .192), sky) * tone;
            c += vec3(.166, .187, .218) * (.19 * rim + .37 * back + .51 * band) *
                 max(.0, .6 + lip + .72 * sharp * ridge + scute - .36 * walls);
            c += vec3(.022, .025, .029) * (.74 + .237 * front) * tone;
        }
        c *= (.741 + .399 * open) * (1. - .61 * uLight.y);
    }
    if (kind > 17 && kind <= 25 && kind != 21 && kind != 22) {
        float stretch = abs(signal.y);
        float jitter = textureLod(uWeather, vec3(signal * 1.51, vane.z), 0.).x - .5;
        float place = signal.x - (1.12 + .56 * vane.x + .16 * vane.z + .17 * jitter) * stretch +
                      .00211 * jitter;
        float striae = furrows(place, 112.4 + 19. * vane.z);
        float blade =
            furrows(place + .041 * stretch * sin(68. * signal.x + 12. * vane.z), 41. + 8. * vane.z);
        float chip = textureLod(uWeather, vec3(place * 2.81, signal.y * 1.63, vane.z), 0.).y - .5;
        float filament = place * 5.21;
        float fine = textureLod(uWeather, vec3(filament, signal.y * 1.43, vane.z), 0.).g - .5;
        fine *= 1. - smoothstep(.31, .98, 96. * fwidth(filament));
        float vein = exp(-abs(vane.y) * 19.);
        float fringe = smoothstep(.625, .999, abs(vane.y));
        float flutter = textureLod(uWeather, localPosition * 2.87, 0.).y - .5;
        float shaft = exp(-abs(signal.y) * 621.);
        float cut = exp(-abs(signal.y - .00067) * 932.);
        float dust = abs(blade * .12 + chip * .18);
        c *= .925 + .123 * striae + .061 * blade + .113 * vein + .26 * flutter + .141 * chip +
             .266 * fine - .132 * fringe + .114 * shaft - .187 * cut;
        c *= 1. - dust * .191 + .102 * striations(place, 367.) + .198 * striations(place, 871.);
        c -= vec3(.012, .014, .017) * (1. - smoothstep(.0, .08, abs(vane.x - .93))) * fringe;
        float polish = spec(n, v, vec3(-.26, -.58, .59), 11.);
        vec3 hue = mix(vec3(.061, .012, .058), vec3(.0, .046, .056),
                       .5 + .5 * sin(6.84 * dot(n, v) + vane.z * 1.6 + 3. * localPosition.z));
        c += hue * (.041 + .39 * polish) * (.934 + .39 * striae);
        c += vec3(.029, .048, .069) * spec(n, v, vec3(.55, -.81, .82), 17.);
        float cool = sat(.43 + .56 * n.z);
        c = mix(c, vec3(.018, .058, .083), rim * .083 * cool);
        c *= .931 + .168 * sat(.46 + n.z);
    }
    float ventral = 1. - smoothstep(.07, .367, localPosition.z);
    if (kind != 21 && kind != 22) c *= 1. - .288 * ventral;
    if (kind == 21 && dorsal > .04) {
        c *= vec3(.67, 1.04, 1.12);
        float centre = pow(abs(vane.y), 1.35);
        c *= 1. - .29 * centre;
        c *= 1. - .42 * (1. - smoothstep(.58, .991, vane.x));
        c += vec3(.014, .143, .191) * exp(-abs(vane.y) * 33.);
    }
    if (kind == 5) c += vec3(.171, .217, .26) * spec(n, v, vec3(.6, -.63, 1.5), 64.);
    if (kind <= 4) {
        c += vec3(.03, .041, .059) * smoothstep(.57, .83, n.z);
        float ridge = smoothstep(.21, .46, localPosition.z) * spec(n, v, vec3(.41, -.79, .66), 8.);
        float sheen = smoothstep(.51, .614, localPosition.z) * spec(n, v, vec3(.16, .79, .46), 7.);
        c += vec3(.046, .056, .083) * (ridge * .4 + sheen * .59);
    }
    if (kind == 21 && dorsal > .04) {
        float barb = signal.x - (1.15 + .5 * vane.x) * abs(signal.y);
        float ribs = textureLod(uWeather, vec3(barb * 5.1, signal.y * 1.34, .73), 0.).y - .5;
        c *= 1. + .17 * furrows(barb, 127.) + .071 * furrows(barb, 51.) + .197 * ribs +
             .199 * striations(barb, 636.);
        c += vec3(.03, .116, .162) * smoothstep(.73, .991, vane.x) *
             (.63 + .37 * spec(n, v, vec3(-.44, .28, .81), 8.));
    }
    float glow = uSun.z;
    float silk = (kind > 0 && kind < 5) || (kind > 15 && kind < 26) ? .51 + .49 * sqrt(open) : .39;
    float leading = sat(.476 - .246 * n.x + .52 * n.z);
    float backlit = pow(rim, 1.52) * leading * (.453 + .71 * open);
    float scatter = glow * (.76 + .24 * field.r) * silk;
    if (kind < 5) backlit *= .42 + .33 * smoothstep(.27, .58, localPosition.z);
    if (kind == 3) backlit *= .62;
    float warm = spec(n, v, vec3(-.43, .91, .73), 7.2);
    if (kind != 21 && kind != 22) {
        c *= mix(vec3(1.), vec3(1.137, 1.032, .927), glow * (.39 + .61 * leading));
        c += vec3(.402, .224, .109) * scatter * (backlit + .143 * warm);
    }
    c +=
        vec3(.113, .141, .201) * pow(rim, 1.37) * sat(.34 + n.x * .43 + .29 * n.z) * uMoon.z * silk;
    if (uLookout.x > .5) c = coastalLight(c, n, v, rim, open);
    if (kind == 5 || kind == 6) {
        float travel = signal.x + .128 * signal.y - .211 * signal.y * signal.y;
        float front = travel - (1.284 - 2.626 * uVigil.x);
        float width = max(.075, .65 * fwidth(front));
        float closed = smoothstep(-width, width, front);
        float lid = bell(front / (.072 + width));
        float light = sat(.44 + .46 * signal.y + .184 * spec(n, v, vec3(.1, -.4, 1.), 11.));
        vec3 membrane = mix(vec3(.057, .072, .091), vec3(.168, .204, .242), light);
        if (uLookout.x > .5) {
            float sky = smoothstep(-.81, .91, signal.y);
            membrane = mix(vec3(.196, .279, .386), vec3(.487, .576, .676), sky);
            membrane += .215 * c + vec3(.024, .035, .041);
            membrane *= 1. - .62 * uLight.y;
        }
        membrane += vec3(.051, .062, .085) * lid;
        c = mix(c, membrane * grain, .864 * closed);
    }
#endif
    float alpha = uPassing.y * (1. - cover);
    result = vec4(finish(c, p) * alpha, alpha);
}
