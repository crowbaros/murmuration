vec3 vapourTint(float splash) {
    vec3 overcast = vec3(.631, .733, .837);
    vec3 white = mix(overcast, vec3(.982, .937, .879), .35 + .61 * uLight.x);
    white = mix(white, vec3(.327, .41, .58) * (.69 + .31 * uMoon.z), uLight.y);
    return white * (.752 + .248 * splash);
}

vec3 freeFall(vec3 c, vec3 ray, float depth, vec3 lip, vec3 launch, float duration, float flux) {
    vec3 start = lip - uFalls.xyz;
    float drop = start.z - start.y * ray.z;
    float b = launch.z - launch.y * ray.z;
    float age = (sqrt(max(0., b * b + 19.62 * drop)) - b) / 9.81;
    float q = sat(age / duration);
    float dist = start.y - launch.y * age;
    if (drop < -.81 || age > duration + .166 || dist > depth + 5.4) return c;
    float side = ray.x * dist - start.x + launch.x * age;
    if (abs(side) > 21. * flux + 8.) return c;
    float scale = .997 + 1.06 * smoothstep(.013, .918, uCoast.x);
    float wind = uCoast.z + uAir.w * .14;
    float spray = q * q;
    float k = side - .463 * sin(10. * q) - (3.1 * wind + .41) * spray;
    float through = age / 31.381 - uTorrent.w;
    float roll = age / 19.497 - uTorrent.y;
    float detail = age / 10.911 - uTorrent.z;
    vec2 chain = weather(vec3(.011 * k, detail, .537));
    vec2 pulse = weather(vec3(-.036 * k, roll * 3., .184));
    float wake = chain.r - .5;
    float gust = pulse.g - .5;
    float width = flux * scale * (1.18 + .417 * spray + 1.09 * q * spray * spray);
    vec2 draw = weather(vec3(.023 * side, through, .78 + uVeil.y));
    float rush = .65 * (draw.x - .5) + .39 * (draw.y - .5);
    width *= 1. + (.213 + .47 * q) * rush;
    k += q * .919 * rush;
    float edge = width * (1.22 + .573 * wake + .327 * gust);
    float lateral = k + (.1 + .89 * q) * wake + (.041 + .83 * q) * gust;
    vec2 release = weather(vec3(.019 * k, roll * 2., .142 + uFront.w));
    float curl = .527 * sin(.78 * q + 3.41 * release.x) + .611 * wake + .473 * gust;
    lateral += q * (1.71 * curl + 1.46 * wind * release.g);
    vec2 breakUp = weather(vec3(.052 * lateral, detail * 2., .314 + .52 * q));
    float ripple = (breakUp.x - .5) * (.237 + .36 * q) + .91 * (breakUp.y - .5) * q;
    lateral += ripple;
    vec2 lace = weather(vec3(lateral * .071, roll * 6., .142 + q * .314));
    vec2 foam = weather(vec3(lateral * .163, detail * 5., .581 + q * .543));
    vec2 streak = weather(vec3(lateral * .491 + lace.r * .017, roll * 6., .493));
    float folds = dot(vec4(lace, foam), vec4(.32, .25, .21, .22)) - .5;
    float mist = bell((lateral + .433 * wind) / (edge * (1.21 + 1.04 * q)));
    float core = lateral / edge;
    float chute = 1. - smoothstep(.46, 1.33, abs(core + .237 * curl));
    float channel = .411 * bell(core) + .589 * chute;
    float river = channel * (1.19 - .22 * spray + 1.13 * folds + .351 * wake + .37 * gust);
    float spare = bell((lateral + width * 1.29 - .577 * gust) / (.33 * edge + .28));
    float sheet = bell((lateral - width * 1.39 + .67 * spray + .61 * gust) / (.84 * edge));
    float lines = dot(vec4(streak, foam), vec4(.31, .31, .17, .21)) - .5;
    float runout = bell((side + scale * 1.74 + 2.16 + 1.84 * sin(1.46 * age) + 2.7 * wind * spray) /
                        (.461 + .93 * q));
    float veil = spare * (.44 + 1.19 * folds + .41 * wake) + sheet * (.33 + .78 * folds);
    float extra = smoothstep(.14, .951, uCoast.x) * runout * (.277 + .473 * lines + .46 * gust);
    float fleck = smoothstep(.051, .168, folds + .51 * lines);
    float wisp = (.17 + fleck * .18) * mist * (.54 + spray);
    float opening = smoothstep(.041, .741, q);
    float strands = 3.7 * (core + .517 * curl + .117 * wake) * (.71 + .29 * opening);
    float spine = .61 + .19 * cos(strands + .631 * sin(1.73 * strands + .617)) + .39 * folds;
    spine += .291 * (breakUp.y - .5);
    float air = smoothstep(.31, .71, release.r + .27 * lines);
    float fracture = .733 + (.85 * spine + .37 * air - .526) * opening;
    float bank = bell((lateral - 1.51 * edge + 2.14 * gust) / (width * (.31 + .34 * q)));
    float clump = smoothstep(.327, .663, chain.y + .41 * lines + .141 * wake);
    float trail = bank * .413 * clump;
    float water = sat(1.07 * river * fracture + .831 * veil + .61 * wisp + extra +
                      lines * .41 * mist + trail);
    float brim = .11 * sin(3.74 * side) + .17 * cos(1.94 * side) + .13 * wake - .18 * core * core;
    float intro = smoothstep(-.312, .019, drop + brim);
    float tail = 1. - smoothstep(duration - .07, duration + .13, age);
    float clear = smoothstep(-3.4 - .43 * spray, 1.23, depth - dist);
    float glow = .752 + folds * .327 + lines * .263 + .089 * wake + .082 * gust + .073 * fleck;
    glow *= 1.017 - .158 * q + .098 * channel + .07 * spine + .096 * air;
    return mix(c, vapourTint(1.) * glow, water * intro * tail * clear * (1. - .237 * spray));
}

vec3 plumeAt(vec3 c, vec3 ray, float depth, vec3 centre, float scale) {
    vec3 towards = centre - uFalls.xyz;
    float l = dot(ray, towards) / dot(ray, ray);
    vec3 v = (l * ray - towards) / scale;
    if (dot(v, v) > 1784. || depth < l - 35. * scale) return c;
    float light = 0.;
    float wet = 0.;
    for (int i = 0; i < 13; i++) {
        float y = (float(i) - 8.61) * 3.12;
        vec3 r = v + y * ray;
        float along = r.x - 1.16 * (r.z - 1.71) * uCoast.z;
        vec2 channel =
            weather(vec3(.013 * along - uTorrent.w, .021 * r.z - uTorrent.y, .021 * r.y + uVeil.z));
        vec2 eddy = weather(
            vec3(.043 * along - .5 * channel.x, .056 * r.z - uTorrent.x, .041 * r.y + uVeil.w));
        float air = dot(vec4(channel, eddy), vec4(.48, .17, .18, .17));
        float base = ellipse(vec2(along * .164, r.y * .146)) * bell((r.z - 1.71) / 5.97);
        float wisp = ellipse(vec2(along * .052, r.y * .057)) * bell((r.z - 4.71) / 11.27);
        float shallow = bell(along * .058) * bell((r.z - 1.48) / 5.17) * bell((r.y + 8.31) / 10.3);
        float baseFog = smoothstep(.343, .701, air + .27 * (eddy.x - .5));
        float up = smoothstep(-5., 1.96, r.z);
        float a = base * (.124 + .681 * air) + (.12 + .473 * baseFog) * wisp * up +
                  .213 * shallow * (.43 + baseFog);
        a *= smoothstep(-4., 4., depth - l - y * scale);
        wet += a;
        light += a * air;
    }
    float visibility = exp(-wet * (.216 + .227 * uCoast.x));
    vec3 spray = vapourTint(sat(wet * .5)) * (.67 + .187 * light / max(.001, wet));
    return mix(spray, c, visibility);
}

vec3 hangingRiver(vec2 p, vec3 scene) {
    vec4 hit = textureLod(uPeaks, peaksAt(p), 0.);
    if (hit.a == 0.) return scene;
    float depth = cliffDepth(hit.a);
    vec3 ray = vec3(p.x / lens, 1., (horizon - p.y) / lens);
    vec3 spot = uFalls.xyz + depth * ray;
    float cover = ridgeCover(spot);
    vec3 stone = hit.rgb;
    float rim = smoothstep(67., 163., spot.z);
    float clear = .73 + .27 * (1. - uLight.z);
    float sun = bell((spot.x + .263 * spot.z - 15. + 14. * uCoast.z) / 49.) * rim;
    stone *= vec3(1.78, 1.73, 1.71) * (.86 + .32 * rim);
    stone += vec3(.863, .526, .28) * uLight.x * sun * stone.g;
    stone = freeFall(stone, ray, depth, vec3(9., 0., 142.), vec3(5.58, 4.6, 1.61), 4.02, 1.);
    stone =
        freeFall(stone, ray, depth, vec3(-23.14, -44.49, 34.), vec3(2.24, 5.71, 2.64), 2.24, 1.13);
    stone = plumeAt(stone, ray, depth, vec3(-13.86, -19.46, 57.3), 1.);
    stone = plumeAt(stone, ray, depth, vec3(-28.42, -57., 3.74), .712);
    vec3 sky = mix(vec3(.498, .577, .713), vec3(.091, .167, .24), uLight.y);
    float air = 1. - exp(-depth * (.00023 + .0002 * uLight.w));
    float beam = rim * sun * (.34 + .66 * uBeam.z);
    sky += vec3(.631, .336, .091) * beam * uLight.x;
    float shafts = bell((spot.x + .52 * spot.z - 74.) / 15.);
    air += .164 * beam * clear * (.51 + .49 * shafts);
    return mix(scene, mix(stone, sky, sat(air)), cover);
}
