#include "alpine.glsl"
uniform sampler3D uWeather;
out vec4 result;
const vec3 weatherScale = vec3(.000213, .000174, .000427);

vec3 drift(vec3 v) {
    return v * weatherScale + vec3(uThermal.xy, uAnvil.z);
}

float billow(vec3 p, float z) {
    vec2 a = textureLod(uWeather, p, .0).rg - .5;
    vec2 b = textureLod(uWeather, p * 3. + vec3(.146, .417, .22) + .099 * a.x, .0).rg - .5;
    vec2 c = textureLod(uWeather, p * 7. + vec3(.074 * b, .63), .0).rg - .5;
    float deck = uMountain.x - z;
    float contour = dot(a, vec2(184., 62.)) + dot(b, vec2(94., 29.)) + dot(c, vec2(43., 17.));
    return deck + contour + 31. * (uMountain.w - .5);
}

float wick(vec3 p, float z) {
    vec2 a = textureLod(uWeather, p, .0).rg - .5;
    vec2 b = textureLod(uWeather, p * 3. + vec3(.146, .417, .22) + .099 * a.x, .0).rg - .5;
    return uMountain.x - z + dot(a, vec2(186., 66.)) + dot(b, vec2(97., 28.)) +
           31. * (uMountain.w - .5);
}
float liquid(vec3 p, float z, out float curlLight) {
    float d = billow(p, z);
    if (d < -53.) return .0;
    vec2 noise = textureLod(uWeather, p * 13. + vec3(.18, .44, .0) + uAnvil.zxy, .0).rg - .5;
    vec2 curl = textureLod(uWeather, p * 31. + vec3(.031 * noise, .47) + uAnvil.xzy, .0).rg - .5;
    vec2 veil = textureLod(uWeather, p * 4. + vec3(.061 * noise, .387), .0).rg - .5;
    float core =
        dot(veil, vec2(.697, .321)) + dot(noise, vec2(.372, .224)) + dot(curl, vec2(.266, .179));
    curlLight = smoothstep(-.28, .26, core);
    float bulk = .263 + .952 * curlLight;
    return bulk * smoothstep(-23., 43., d + dot(noise, vec2(26., 13.)) + dot(curl, vec2(11., 4.)));
}
float sunlit(vec3 p, vec3 beam, float z) {
    vec3 d = beam * weatherScale;
    float a = wick(p + d * 28., z + beam.z * 28.);
    float b = wick(p + d * 93., z + beam.z * 93.);
    float c = wick(p + d * 282., z + beam.z * 282.);
    float load = .61 * smoothstep(-27., 22., a) + 1.03 * smoothstep(-27., 30., b) +
                 1.64 * smoothstep(-39., 40., c);
    return exp(-load);
}

// The soundings include the lake as well as its far bank. Keep the
// cloud in front of that surface and the two closer layers of rock.
float coastalDepth(vec2 p) {
    float lod = log2(max(1., 2160. * uWorld.w / uPixels.y));
    vec3 shore = textureLod(uShelter, coast(p), lod).rgb;
    float depth = mix(10420., min(depthAt(shore.b), 10420.), shore.r);
    depth = mix(depth, min(depth, spurDepth(p) - uTravel.y), lowerRidges(p, .0, lod).a);
    depth = mix(depth, min(depth, capeDepth - uTravel.y), headland(p, .0, lod).a);
    return max(1., depth);
}

void main() {
    // The same fade covers arrival and departure. The veil reaches zero
    // before we skip the volume so no cloud vanishes in a single frame.
    if (uThermal.z <= .0001 && uSummit.w <= .05) {
        result = vec4(0.);
        return;
    }
    vec2 uv = gl_FragCoord.xy / uPixels;
    vec2 screen = uWorld.xy + (uv - .5) * uWorld.zw * vec2(1., -1.);
    float depth = valleyDepth(textureLod(uPeaks, uv, 0.).a);
    vec3 ray = vec3(screen.x / lens, 1., (horizon - screen.y) / lens);
    vec3 start = uSummit.xyz;
    float top = uMountain.x + 164.;
    // Fade the mountain's depth with its image. Otherwise the last
    // spur still cuts a hole in the cloud after the coast returns.
    float shore = uThermal.z < 1. ? coastalDepth(screen) : 10420.;
    float cap = 1. / mix(1. / shore, 1. / clamp(depth, 1., 10420.), uThermal.z);
    float vertical = abs(ray.z) < .00001 ? .00001 : ray.z;
    float a = (top - start.z) / vertical;
    float b = (uThermal.w - 41. - start.z) / vertical;
    float near = max(.0, min(a, b));
    const float reach = 6810.;
    float far = min(min(cap, max(a, b)), near + reach);
    if (far <= near) {
        result = vec4(.0);
        return;
    }
    vec3 beam = mountainSun();
    float looking = max(.0, dot(normalize(ray), beam));
    float glare = pow(looking, 26.);
    float rim = ellipse((screen - vec2(uSun.x, .616)) / vec2(.364, .276));
    float rain = uLight.z;
    float night = uLight.y;
    float fire = uSun.z;
    vec3 cool = mix(vec3(.205, .286, .415), vec3(.103, .177, .302), rain);
    vec3 warm = mix(vec3(.726, .811, .927), vec3(1., .754, .61), fire);
    vec3 wash = mix(vec3(.69, .762, .869), vec3(.934, .676, .487), fire);
    vec3 sky = mix(cool, wash, .256 + .319 * glare);
    vec3 secondary = mix(vec3(.976, .917, .754), vec3(1., .659, .371), fire);
    vec3 bounce = mix(cool, vec3(.459, .41, .53), .45 * fire);
    vec3 moon = vec3(.254, .359, .551) * (.466 + .58 * uMoon.z);
    float weight = sat(.413 + uBeam.z * .526 + .093 * fire - .292 * rain);
    float thickness = .0068 + .0046 * uMountain.w;
    // A bank thins unevenly where it meets the drier air over the
    // inlet. Keep the deep cap overhead and the thick rain curtains.
    float fringeAir = (1. - uThermal.z) * (1. - .61 * rain);
    float lengthRay = length(ray);
    // March through planes that move with the weather. Starting a new
    // set of steps at each ray's entry height draws stripes across the
    // ridge. A whole number of planes per repeat keeps the wind seamless.
    const float planes = 160.;
    const float spacing = 1. / (weatherScale.y * planes);
    const int layers = 2 + int(reach / spacing);
    float offset = fract(drift(start).y * planes);
    float first = floor(near / spacing + offset) - offset;
    // The four neighbours combined in highCountry cover the entire
    // interval between planes, even on the first and last partial steps.
    vec2 index = mod(floor(gl_FragCoord.xy), 2.);
    float layer = 2. * mod(index.x + index.y, 2.) + index.y;
    float phase = .25 * (layer + .5);
    float remaining = 1.;
    vec3 colour = vec3(0.);
    float centre = 0.;
    for (int i = 0; i < layers; i++) {
        float plane = (first + float(i)) * spacing;
        float begin = max(near, plane);
        if (begin >= far) break;
        float stepSize = min(far, plane + spacing) - begin;
        float y = begin + stepSize * phase;
        vec3 world = start + ray * y;
        vec3 p = drift(world);
        vec2 lower = textureLod(uWeather, p * 2. + vec3(.16, .44, .0), .0).rg - .5;
        float base = uThermal.w + 64. * lower.x;
        float spiral = .0;
        float amount = liquid(p, world.z, spiral) * smoothstep(base - 26., base + 31., world.z);
        if (amount < .001) continue;
        float light = sunlit(p, beam, world.z);
        float high = smoothstep(uMountain.x - 125., top - 37., world.z);
        float fringe = 1. - sat(amount);
        float scatter = light * (.62 + .38 * glare) + .32 * fringe * fringe;
        vec3 cloud = mix(bounce, sky, .16 + .76 * high);
        cloud *= .57 + .545 * high + .21 * light;
        cloud += warm * (.114 + .132 * high + .244 * light) * weight;
        cloud += secondary * scatter * weight * (.175 + .437 * rim + .219 * fire);
        float halo = .054 * glare * weight + rim * .113 * fire;
        cloud += secondary * halo;
        float scatterLight = 1. - spiral;
        float wind = .126 + .37 * high + .274 * light;
        cloud *= .714 + .36 * scatterLight + .143 * light;
        cloud += warm * (.086 + .217 * wind) * scatterLight * scatterLight;
        cloud += warm * .069 * high * weight;
        cloud = mix(cloud, moon * cloud * (.717 + .613 * glare), night);
        vec3 distant = mix(wash, moon * .51, night);
        cloud = mix(cloud, distant, .71 * (1. - exp(-.000117 * y)));
        float gap = smoothstep(-.12, .23, lower.y + .49 * lower.x + .18 * (spiral - .5));
        float density = thickness * mix(1., .55 - .43 * gap, fringeAir);
        float opacity = 1. - exp(-amount * stepSize * lengthRay * density);
        colour += cloud * (opacity * remaining);
        centre += y * (opacity * remaining);
        remaining *= 1. - opacity;
        if (remaining < .003) break;
    }
    if (remaining < .999) {
        vec3 crest = start + ray * (centre / (1. - remaining));
        float lit = openSky(crest, beam, 67.);
        float shade = (1. - lit) * (.57 + .431 * weight);
        vec3 dark = vec3(.457, .588, .826);
        colour *= mix(vec3(1.), dark, shade);
    }
    float entering = smoothstep(uThermal.w - 58., uThermal.w + 23., start.z) *
                     (1. - smoothstep(-67., 32., start.z - uMountain.x));
    if (entering > .001) {
        vec3 roll = drift(start + ray * 168.);
        vec2 a = textureLod(uWeather, roll * 7. + vec3(.28, .14, .22), .0).rg - .5;
        vec2 b = textureLod(uWeather, roll * 16. + vec3(.054 * a, .29), .0).rg - .5;
        vec2 c = textureLod(uWeather, roll * 33. + vec3(.037 * b, .12), .0).rg - .5;
        vec2 d = textureLod(uWeather, roll * 72. + vec3(.043 * c, .34), .0).rg - .5;
        float gust = dot(a, vec2(.51, .31)) + dot(b, vec2(.301, .179)) + dot(c, vec2(.179, .106)) +
                     dot(d, vec2(.093, .057));
        float opening = smoothstep(-.241, .266, gust);
        vec3 air = mix(cool, warm, .27 + .27 * glare);
        air += secondary * .227 * pow(looking, 99.) * weight;
        air = mix(air, moon * air, night);
        float turn = entering * (1. - remaining);
        colour += turn * air * (.31 * gust + .141 * opening);
        colour *= 1. + .204 * turn * gust;
        // Rain dims the direct beam. Light scattered through the cloud
        // still reaches the shadowed side of each passing fold.
        float overcast = night * smoothstep(.16, .74, rain);
        float diffuse = .58 + .34 * opening + .21 * glare;
        colour += turn * overcast * diffuse * vec3(.090, .125, .155);
    }
    // Fade premultiplied light and opacity together. Keep the complete
    // layer wherever the mountain still contributes depth.
    float veil = max(smoothstep(.05, .11, uSummit.w), smoothstep(.0001, .01, uThermal.z));
    result = vec4(shoulder(colour), 1. - remaining) * veil;
}
