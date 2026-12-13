uniform sampler3D uWeather;
uniform vec4 uCentre;
uniform vec4 uPassing;
in vec3 plumeNormal;
in vec2 exposure;
in vec3 toLens;
in vec2 signal;
in vec3 vane;
in float dorsal;
in vec3 localPosition;
flat in int kind;
out vec4 result;

float spec(vec3 n, vec3 v, vec3 l, float falloff) {
    vec3 h = normalize(normalize(l) + v);
    return pow(max(0., dot(n, h)), falloff);
}
#ifdef ROOST
uniform sampler2D uRock;
uniform vec4 uVigil;
uniform vec4 uReach;
uniform vec4 uDeparture;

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
    vec2 at = localPosition.xy;
    vec2 near = (at - vec2(.038, -.05)) / vec2(.128, .034);
    vec2 far = (at - vec2(.003, .051)) / vec2(.109, .031);
    float cover = .576 * ellipse(near) + .52 * ellipse(far) +
                  .32 * ellipse((at - vec2(-.093, -.016)) / vec2(.35, .207));
    float contact =
        1. - max(uDeparture.w, max(uReach.z, smoothstep(.012, .383, length(uDeparture.xyz))));
    stone *= 1. - cover * contact;
    float gold = uSun.z * (1. - .51 * contact * cover);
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
    vec3 wet = vec3(.022, .034, .052);
    if (kind == 5) {
        float reflected = pow(1. - sat(dot(n, v)), 2.);
        vec2 centre = vec2(.162, .283);
        vec2 diff = (signal - centre) * vec2(1., 1.33);
        float catchLight = exp(-dot(diff, diff) * 43.);
        catchLight += .433 * ellipse((diff - vec2(.154, .028)) / .052);
        return wet * .62 + vec3(.064, .093, .151) * smoothstep(.03, .66, n.z) + shine * .289 +
               catchLight * vec3(.81, .914, .974) + reflected * .11;
    }
    if (kind == 6) return wet + vec3(.066, .038, .025) * smoothstep(.67, .934, r) + shine * .23;
    if (kind == 7 || kind == 10) return vec3(.094, .123, .155) + shine * .36;
    return vec3(.062, .089, .125) + shine * .186;
}
vec3 beak(vec3 n, vec3 v, float roughness, float rim) {
    float blaze = spec(n, v, vec3(.52, -.16, 1.14), 16.);
    float polish = spec(n, v, vec3(.04, -.92, .25), 41.);
    float ridge = spec(n, v, vec3(-.26, .4, .84), 14.);
    float sheen = roughness * (.65 + .248 * rim);
    vec3 c = vec3(.041, .054, .073) + vec3(.116, .128, .16) * sat(.23 + .78 * n.z);
    c += vec3(.168, .195, .25) * (blaze + .27 * polish + .73 * ridge) * sheen;
    if (kind == 12) c *= .38;
    if (kind == 13) c *= .883;
    if (kind == 15) c += vec3(.159, .198, .226) * (.51 + .72 * rim);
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
        ice += vec3(.344, .147, .14) * fringe;
        if (kind == 22) ice *= .73;
        color = mix(color, ice * grain, light);
    }
    return color;
}
void main() {
#ifndef ROOST
    if (uPassing.x > 3.5) {
        result = vec4(uPassing.y, .0, .0, .0);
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
    float open = mix(exposure.y, exposure.x, smoothstep(-.18, .18, facing));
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
            float ridge = furrows(path, 74. + vane.z * 26.);
            float ripple = furrows(path, 42. + vane.z * 24.);
            float wear =
                textureLod(uWeather, vec3(path * 3.66, signal.y * 2.31, vane.z), 0.).y - .5;
            float strip = path + .01 * micro + .0039 * cos(41. * path + 23.7 * vane.z);
            float fit = 1. - smoothstep(.34, 1.7, fwidth(strip) * 155.);
            vec2 filaments =
                textureLod(uWeather, vec3(strip * 2.15, signal.y * .96, vane.z), .0).rg - .5;
            float fine = fit * (.45 * filaments.g + .261 * filaments.r);
            float breaks = furrows(strip, 29.81 + 7.61 * vane.z);
            float ribs = furrows(strip, 52.05 + 3.71 * vane.z);
            float vaneShade = .72 + .239 * root + .075 * seam + .107 * softness;
            float crease = exp(-seam * 6.42) - exp(-seam * 24.);
            float edgeWidth = max(fwidth(signal.y), .00001);
            float pen = .00138 * (1. - .618 * root);
            float shaft = 1. - smoothstep(.0, pen + edgeWidth, abs(signal.y));
            shaft *= min(1., pen * 2.24 / edgeWidth) * (1. - smoothstep(.79, .996, vane.x));
            c *= vaneShade *
                 (1. - .116 * crease + .261 * ridge + .138 * ripple + .137 * wear + .097 * micro);
            c += vec3(.152, .191, .24) * shaft * (.35 + .31 * leading + .57 * arc);
            c -= vec3(.017, .022, .025) * bell((abs(signal.y) - .0019) / .00165) *
                 (.37 + .63 * root);
            c += vec3(.037, .053, .09) * (.014 + .149 * leading + .36 * gloss + .137 * arc) *
                 (.29 + .557 * softness + .18 * seam);
            c *= 1. - .146 * layer * (.45 + .55 * softness);
            c *= .887 + fine + .132 * breaks + .098 * ribs + .106 * softness + .036 * sheen;
            c *= .834 + .166 * smoothstep(.389, .761, vane.x);
            float fray = smoothstep(.863, 1., seam + .27 * filaments.g * fit);
            float tips = smoothstep(.81, 1., vane.x);
            vec3 shine = vec3(.173, .226, .284) * (.58 + .234 * leading + .54 * arc + .53 * gloss);
            c += shine * (.13 * fray + .09 * tips) * (.67 + .37 * root + fine);
            c += vec3(.088, .1, .125) * (.21 + .046 * breaks) * sheen * softness;
            float edge = exp(-33. * abs(root - .941)) * layer;
            c -= vec3(.016, .018, .023) * edge;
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
    if (kind == 21 && uPassing.x < .5) {
        float cyan = smoothstep(.08, .57, dorsal) * smoothstep(.503, .883, vane.x);
        c += vec3(.005, .136, .211) * cyan * (.291 + .56 * sat(n.z + .19) + .182 * rim) *
             (1. - .36 * uLight.y);
    }
    if (kind >= 18 && kind <= 25) {
        float hue = sat(.53 + .58 * n.z - .22 * n.x);
        float sunward = sat(.45 + .82 * n.y - .178 * n.x);
        float boundary = pow(rim, 1.71) * (.146 + .784 * sunward + .21 * hue);
        float red = uSun.z * .91 + .31 * uLight.x;
        c *= mix(vec3(.918, .943, .965), vec3(1.061, 1.044, 1.01), hue);
        c += vec3(.253, .134, .046) * boundary * red * (.6 + .4 * sqrt(open));
    }
    if (uPassing.x > 2.5) {
        float wet = 1. - smoothstep(.9, 7., uCentre.z + uTravel.z);
        float shine = .24 + .76 * sat(.44 - n.z);
        vec3 wash = mix(vec3(.097, .153, .192), vec3(.186, .137, .096), uSun.z);
        c += wash * (.087 + .362 * wet + .303 * rim) * shine * (1. - uLight.y * .72);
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
        float ridge = .69 + .32 * spec(n, v, vec3(.49, .34, .8), 21.);
        float foot = kind == 28 ? 14. : 30.5;
        float joint = .5 + .5 * cos(turn * (signal.x * foot + .061 * sin(signal.y * turn * 2.)));
        float edge = .5 + .5 * sin(turn * (signal.y + .2 * signal.x) * 9.);
        float fleck = textureLod(uWeather, localPosition * 8.11, .0).g;
        c = vec3(.087, .113, .14) * ridge *
            (.65 + .276 * joint * joint + .47 * fleck + .127 * edge);
        c += vec3(.21, .257, .294) * spec(n, v, vec3(.06, -.54, .8), 18.) * (.37 + .75 * joint);
        if (kind == 27) c *= .67;
        c *= 1.36 - .32 * sat(localPosition.z * 6.);
        c *= (.64 + .36 * open) * (1. - .59 * uLight.y);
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
        c *= 1. - dust * .191;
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
        c *= 1. + .17 * furrows(barb, 127.) + .071 * furrows(barb, 51.) + .297 * ribs;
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
    if (kind == 5 || kind == 6) {
        float shade = smoothstep(-.156, .08, signal.y - (1.45 - 2.73 * uVigil.x));
        c = mix(c, vec3(.079, .107, .143) * (.78 + .252 * grain), shade);
    }
#endif
    float alpha = uPassing.y * (1. - cover);
    result = vec4(finish(c, p) * alpha, alpha);
}
