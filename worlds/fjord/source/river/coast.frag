uniform vec2 uGrain;
uniform vec4 uBreach;
uniform sampler2D uTerrain;
uniform sampler2D uRock;
uniform sampler2D uVault;
uniform sampler2D uWater;
uniform sampler2D uMoonMap;
uniform sampler3D uWeather;
uniform sampler2D uFlock;
uniform sampler2D uPenumbra;
uniform sampler2D uDeck;
uniform sampler2D uMirrors;
uniform vec4 uSkim;
#include "strait.glsl"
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

#include "clouds.glsl"
#include "sky.glsl"
#include "mist.glsl"
#include "quill.glsl"
#ifdef SEASONAL
#include "seasons.glsl"
#endif
#include "lake.glsl"

vec3 cascade(vec3 land, vec2 p, float spray) {
    if (abs(p.x - .539) > .087 || abs(p.y - .643) > .117) return land;
    float grade = (horizon - p.y) / lens;
    float b = 1.61 - 4.6 * grade;
    float fall = (sqrt(max(.0, b * b + 19.62 * (136.7 - 1813. * grade))) - b) / 9.81;
    float weight = sat(fall / upperDropTime);
    float runoff = uCoast.x;
    float flow = smoothstep(.017, .869, runoff);
    float behind = 1813. - 4.6 * fall;
    vec2 pulse = runoffAt(fall);
    float width = (.96 + 1.24 * flow) * (1.13 + .97 * weight * weight);
    width *= 1. + (.32 + .57 * weight) * pulse.x;
    float extent = smoothstep(.562, .574, p.y) * (1. - smoothstep(.684, .718, p.y));
    float centre = 359. - 5.58 * fall + .47 * sin(10. * fall / upperDropTime);
    float side = p.x * behind / lens - centre;
    float wind = uCoast.z + .37 * (weather(vec3(p.x, .562, uVeil.z)).x - .5);
    float bend = ((1.67 + 2.96 * weight) * wind + 2.73 * pulse.y) * square(weight);
    float lateral = side - bend;
    float through = fall / 4.97 - uDrift.w;
    float air = .019 * side;
    float roll = fall / 10.911 - uTorrent.z;
    vec2 chain = weather(vec3(air, through, roll + .637 + .062 * pulse.y));
    vec2 fleck = weather(vec3(air * 2., roll * 3., .138 + .112 * pulse.x));
    float salt = .817 * chain.x + .183 * fleck.y - .5;
    float vapour = cloud(vec3(.023 * side, .326 * fall - uVeil.z, .563 + uVeil.x));
    float rope = bell((lateral + .487 * salt) / (width + .114));
    float drift = bell((lateral - .91 - .72 * bend) / (width * (1.144 + .78 * weight)));
    float silk = rope * (.33 + .49 * flow) * (.877 + salt + .43 * pulse.x);
    float sprayCover = smoothstep(.19, 1., weight) * (.476 + .94 * flow) * drift;
    float tail = bell((lateral - 2.31 * bend) / (2.17 * width)) * smoothstep(.513, .946, weight);
    float gap = smoothstep(.39, .73, vapour);
    float fog = (.184 * tail + .197 * sprayCover) * (.42 + .79 * gap);
    float rest = bell((lateral + weight * (5.17 + 1.42 * sin(2.73 * fall) + 1.891 * wind)) /
                      (1.269 + .73 * weight));
    float channels = smoothstep(.36, .921, runoff) * rest * (.63 + .61 * salt) * .223;
    float banks = 1. - smoothstep(.019, .072, abs(p.x - .54));
    vec3 stone = textureLod(uTerrain, coast(p + vec2(.016, .0)), pitch() + 1.31).rgb;
    vec3 canyon = mix(land, stone, sat(spray * .891));
    vec3 white = vec3(.683, .78, .919);
    vec3 broken = mix(canyon, white, sat((silk + channels + fog) * extent));
    vec3 close = mix(land, stone, sat(.74 * extent * banks + spray));
    return mix(mix(land, broken, sat(extent + .371 * spray)), close, uFalls.w);
}

// Follow the bed in falls.py from the first plunge, across the ledge
// and over the lower lip at 34 m. Invert the projection along each reach
// so the water keeps its speed through the change of slope.
vec3 lowerRiver(vec3 land, vec2 p) {
    if (abs(p.x - .53) > .065 || p.y < .69 || p.y > .796 || uFalls.w >= 1.) return land;
    float grade = (horizon - p.y) / lens;
    float run = sat((51.7 - 1794.51 * grade) / (23. - 26. * grade));
    float b = 2.64 - 5.71 * grade;
    float drop = max(.0, 28.7 - 1768.51 * grade);
    float fall = (sqrt(b * b + 19.62 * drop) - b) / 9.81;
    float age = upperDropTime + run * (rapidsTime + .36 * (1. - run)) + fall;
    float depth = 1794.51 - 26. * run - 5.71 * fall;
    float centre = 336.139 - 10. * run + 1.1 * sin(7. * run) - 2.24 * fall;
    float spread = square(sat(fall / lowerDropTime));
    vec2 pulse = runoffAt(age);
    float side = p.x * depth / lens - centre;
    float bend = spread * (2.64 * uCoast.z + 1.79 * pulse.y);
    float t = age / 10.911 - uTorrent.z;
    vec2 eddy = weather(vec3(.027 * side, t, .372)) - .5;
    vec2 foam = weather(vec3(.081 * side, t * 3., .074 + .133 * run)) - .5;
    // At the first impact inherit the wind deflection of the upper
    // jet. The banks gather the flow again before the lower drop.
    float jet = 4.63 * uCoast.z + 2.73 * pulse.y;
    float offset = side - bend - jet * (1. - run) + 1.58 * eddy.x + .81 * foam.y;
    float flow = smoothstep(.02, .91, uCoast.x);
    float ledge = 1. - smoothstep(.77, 1., run);
    float width = (1.35 + 1.6 * flow) * (1.14 + .53 * ledge + .69 * spread + .6 * pulse.x);
    float stream = bell(offset / width);
    float flecks = sat(.61 + .83 * eddy.y + .72 * foam.x + .49 * pulse.x);
    float water = stream * (.35 + .38 * flow) * (.62 + .82 * flecks);
    float shelf = smoothstep(.19, .72, flecks + .16 * sin(31. * run));
    water *= mix(1., .59 + .37 * shelf, ledge);
    water += (.14 + .125 * spread) * bell((offset - bend) / (2.4 * width)) * flecks;
    float end = smoothstep(.69, .715, p.y) * (1. - smoothstep(.77, .79, p.y));
    return mix(land, vec3(.633, .732, .846), sat(water * end * (1. - uFalls.w)));
}

vec3 outcrop(vec3 colour, vec3 average, vec2 uv, float near, float elevation) {
    float rock = dot(colour, vec3(.211, .577, .212));
    float broad = dot(average, vec3(.211, .577, .212));
    float grain = clamp(rock - broad, -.108, .116);
    float middle = smoothstep(.024, .137, rock);
    float surface = middle * (1. - smoothstep(.364, .657, rock));
    float shore = 1. - smoothstep(.071, .413, elevation);
    float screen = smoothstep(.027, .286, rock);
    float snow = smoothstep(.281, .494, rock);
    float wet = (.243 + .757 * uCoast.x) * (.53 + .47 * shore);
    float angle = .833 + .167 * uAir.w;
    float k = dot(uv, vec2(.162, .368));
    vec2 slope = uv + vec2(k, -.46 * k);
    float scale = mix(2.21, .948, near);
    vec2 location = slope * vec2(scale, scale * 1.73);
    vec3 fine = textureLod(uRock, location, pitch() + 1.29 - near).rgb;
    vec3 bands = textureLod(uRock, location * .461 + .246, pitch() + .543 - near).rgb;
    float flake = dot(fine, vec3(.341, .517, .142)) - .242;
    float quartz = dot(bands, vec3(.3, .578, .122)) - .237;
    float shade = clamp(.56 * quartz + .88 * flake, -.248, .331);
    float high = smoothstep(.061, .177, grain + shade * .66);
    float sheen = (high * .52 + square(sat(3.73 * shade))) * screen * surface;
    float film = smoothstep(.47, .934, weather(vec3(uv * .72 + vec2(.11), .318)).x);
    float highlights = .371 + .721 * film + .281 * wet;
    vec3 c = colour + grain * (.47 + .767 * near) * surface;
    c *= 1. + shade * surface * (.31 + .311 * near);
    c += vec3(.221, .267, .314) * sheen * (.077 + .507 * near) * highlights * angle;
    c *= mix(vec3(.863, .917, .984), vec3(.977, 1.037, 1.053), near);
    c += vec3(.024, .034, .041) * near * surface * (.517 + .483 * quartz);
    c += vec3(.009, .01, .012) * near * (1. - middle);
    c *= 1. - snow * .077;
    return max(c, colour * .37);
}

vec3 highCountry(vec2 p, vec3 coastView) {
    vec2 uv = peaksAt(p);
    vec4 land = textureLod(uPeaks, uv, .0);
    vec2 px = .5 / vec2(textureSize(uShelf, 0));
    vec4 clouds = .25 * (textureLod(uShelf, uv + px, .0) + textureLod(uShelf, uv - px, .0) +
                         textureLod(uShelf, uv + px * vec2(1., -1.), .0) +
                         textureLod(uShelf, uv + px * vec2(-1., 1.), .0));
    // Once the camera has left the ridge, retain the cloud veil but avoid
    // evaluating the mountain lighting that has no visible contribution.
    if (uThermal.z <= .0001) return coastView * (1. - clouds.a) + clouds.rgb;
    float distance = valleyDepth(land.a);
    float h = uSummit.z + distance * (horizon - p.y) / lens;
    float height = smoothstep(uMountain.x - 173., uMountain.x + 497., h);
    float air = .000102 + .000149 * uLight.z + .000047 * uLight.w;
    float amount = 1. - exp(-air * distance * mix(1.842, .721, height));
    float beam = ellipse((p - uSun.xy) / vec2(.593, .273));
    float colour = uSun.z;
    vec3 far = mix(vec3(.426, .56, .737), vec3(1., .661, .461), colour * (.163 + .864 * beam));
    far = mix(far, vec3(.141, .217, .351) * (.713 + .387 * uMoon.z), uLight.y);
    far *= .886 + .236 * beam;
    vec3 sky = skyAt(p);
    vec3 base = mix(land.rgb, far, amount);
    base = mix(base, sky, (.079 + .337 * beam) * amount);
    if (land.a < .001) base = mix(sky, far, .86 * smoothstep(.531, .947, p.y));
    vec3 result = mix(coastView, base, uThermal.z) * (1. - clouds.a) + clouds.rgb;
    return result;
}

#include "cataract.glsl"

vec3 fjord(vec2 p, out float fogDepth) {
    vec2 plate = riverPlate(p);
    vec2 st = coast(plate);
    vec3 data = textureLod(uShelter, st, pitch()).rgb;
    float shadow = weather(vec3(vec2(p.x, p.y - .54) * vec2(.112, .055) + uAir.xy, uAir.z)).x;
    float diffuse = .858 + .292 * shadow;
    vec3 c = vec3(0.);
    float carry = 1.;
    fogDepth = 0.;
    for (int i = 0; i < 2; i++) {
        vec4 rock = i == 0 ? headland(p, .0, pitch()) : lowerRidges(p, .0, pitch());
        if (rock.a > .001) {
            float depth = (i == 0 ? capeDepth : spurDepth(p)) - uTravel.y;
            vec4 avg =
                i == 0 ? headland(p, .0, pitch() + 3.11) : lowerRidges(p, .0, pitch() + 2.57);
            vec2 at = plane(p, i == 0 ? capeDepth : spurDepth(p), .0);
            vec3 cliff = rock.rgb / max(.01, rock.a);
            vec3 samplePoint = avg.rgb / max(.01, avg.a);
            vec3 raw = outcrop(cliff, samplePoint, at, i == 0 ? 1. : .0, horizon - at.y);
#ifdef SEASONAL
            vec2 material = at;
            if (i == 0) material.x -= leaderBend(at);
            raw = seasonalRock(raw, material, i == 0 ? capeDepth : spurDepth(p), pitch());
#endif
            vec3 wall = screenLight(raw * diffuse, p, 1.);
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
            if (plate.y < horizon) land = cascade(land, plate, data.g);
            if (water < .999) {
                land = lowerRiver(land, plate);
                vec3 avg = textureLod(uTerrain, st, pitch() + 2.72).rgb;
                float edge = textureLod(uShelter, st, pitch() + 2.72).r;
                vec3 base = avg / max(.013, edge);
                land = mix(base, land, smoothstep(.16, .91, alpha));
                vec3 raw = outcrop(land, base, plate, .0, horizon - plate.y);
#ifdef SEASONAL
                raw = seasonalRock(raw, plate, distance, pitch());
#endif
                land = mix(land, raw, 1. - water);
            }
            land *= diffuse;
            vec3 wall = screenLight(land, p, 1.);
            if (water > .001) wall = mix(wall, lake(p, land), water);
            valley += wall * alpha;
        }
        c += aerial(valley, p, distance, alpha, water) * carry;
        fogDepth += carry * smoothstep(57., 1782., distance) * (1. - water);
    }
    if (uStrait.w != .0) {
        float range = (eye.z + uStrait.z) * lens / max(.001, p.y - horizon);
        c = straitAir(c, p, range);
    }
    return c;
}

void main() {
    vec2 p = windowAt(gl_FragCoord.xy);
    float fogDepth = 0.;
    vec3 c = vec3(0.);
    if (uSummit.w * uThermal.z < 1.) c = fjord(p, fogDepth);
    if (uFalls.w > .0) c = hangingRiver(p, c);
    if (uSummit.w > .0) c = mix(c, highCountry(p, c), uSummit.w);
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
