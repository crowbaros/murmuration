#include "alpine.glsl"
uniform sampler2D uRock;
uniform sampler3D uWeather;
centroid in vec3 mountain;
centroid in vec3 incline;
centroid in vec3 deposit;
centroid in vec4 daylight;
out vec4 result;

vec3 flake(vec3 p, vec3 weight, float level) {
    return textureLod(uRock, p.yz, level).rgb * weight.x +
           textureLod(uRock, p.xz, level).rgb * weight.y +
           textureLod(uRock, p.xy, level).rgb * weight.z;
}

void main() {
    vec3 ray = mountain - uSummit.xyz;
    float depth = ray.y;
    float pitch = depth * uWorld.w / (lens * uPixels.y);
    vec3 n = normalize(incline);
    vec3 v = normalize(-ray);
    float lod = log2(max(1., pitch * 13.91)) + .86 * (1. - abs(dot(v, n)));
    vec3 q = mountain * vec3(.0051, .0061, .0047);
    q.x += .21 * q.z;
    q.z += .16 * q.y;
    vec3 blend = n * n;
    blend *= blend;
    blend /= dot(blend, vec3(1.));
    vec3 blocks = flake(q, blend, lod - .49);
    vec3 rock = flake(q * 2.74 + .431, blend, lod + 1.01);
    vec3 stone = flake(q * 8.9 - .127, blend, lod + 2.688);
    vec3 sampleAt = mountain * vec3(.00146, .00112, .0021);
    vec2 talus = textureLod(uWeather, sampleAt, 0.).rg - .5;
    vec3 cracks = mountain * vec3(.0038, .0023, .00089);
    cracks.x += .617 * cracks.z + .164 * cracks.y;
    cracks.y += .19 * cracks.z;
    vec2 channel = textureLod(uWeather, cracks + .091 * talus.x, 0.).rg - .5;
    vec2 shard = textureLod(uWeather, cracks * 3. + vec3(.027 * channel, .37), 0.).rg - .5;
    vec2 slip = textureLod(uWeather, cracks * 7. + vec3(.068 * channel, .17), 0.).rg - .5;
    float planes = dot(channel, vec2(.79, .43)) + dot(shard, vec2(.34, .18)) + .12 * slip.x;
    float quartz = smoothstep(.017, .18, abs(planes));
    float ledge = dot(vec3(blocks.r, rock.g, stone.b), vec3(.432, .338, .23)) - .285;
    float vein = .56 * quartz + 2.41 * ledge + .37 * sat(.71 + 1.56 * shard.y);
    float dark = 1. - smoothstep(.01, .136, abs(planes + .084 * slip.y));
    float open = daylight.r;
    float shelter = deposit.z;
    float soil = deposit.x;
    float ice = deposit.y;
    float snowline = mix(251., 535., uMountain.y) + 37. * uLight.y;
#ifdef SEASONAL
    snowline += dot(uSeason, vec4(-312., -89., 356., 143.));
#endif
    float hold = smoothstep(-96., 178., mountain.z - snowline + 129. * talus.x);
    float flurry = dot(channel, vec2(.283, .172)) + .136 * shard.x + .064 * slip.y + .413 * ledge;
    float powder =
        .324 * ice + .723 * n.z + .184 * hold + .23 * (.73 - shelter) + flurry + .077 * dark;
#ifdef SEASONAL
    powder += (.237 * uSeason.x + .079 * uSeason.y - .127 * uSeason.z - .049 * uSeason.w) *
              smoothstep(.18, .71, n.z + .15 * talus.y);
#endif
    float aa = .077 + .036 * sat(pitch - .31);
    float cover = smoothstep(.876 - aa, .919 + aa, powder) * sat(.18 + .87 * hold + .48 * ice);
    float mist = smoothstep(88., 1466., mountain.z);
    vec3 key = mountainSun();
    float left = sat(.52 + .98 * key.x);
    float star = mix(daylight.g, daylight.a, left);
    float window = mix(star, daylight.b, .68 * (1. - abs(left * 2. - 1.)));
    float shine = pow(window, 2.15);
    vec3 sun = normalize(vec3(key.x * 1.65, 1., key.z));
    float through = openSky(mountain + 4.1 * n, key, 9.);
    vec3 broken =
        vec3(shard.x + slip.y * .53, shard.y * .61 + talus.x, planes * .84 + ledge * 2.27);
    vec3 slope = normalize(n + broken * (1.182 - .63 * cover));
    float light = sat(dot(slope, sun));
    float slant = sat(.117 + dot(n, sun));
    float rim = smoothstep(.836, 1., dot(v, reflect(-sun, slope)));
    float brightness = .162 + .427 * open + .364 * sat(slope.z) + .127 * shelter;
    float value = .263 * sat(.52 + .83 * vein) * mix(.39, 1.23, soil);
    vec3 cold = vec3(.452, .531, .654) * (value + .014) * brightness;
    cold *= mix(.29, 1.31, shelter) * (.713 + .413 * quartz) * (1. - .454 * dark);
    cold += vec3(.098, .124, .157) * sat((talus.g + .077) * 1.792) * (.21 + .61 * mist);
    float gleam = .183 + .281 * open + .193 * shelter + .109 * vein + .113 * sat(slope.z);
    vec3 frost = vec3(.551, .694, .922) * gleam * (.912 - .131 * dark);
    vec3 colour = mix(cold, frost, cover);
    colour += vec3(.148, .132, .12) * smoothstep(.66, 1.14, vein) * shelter * shelter *
              (.83 - .55 * cover);
    vec3 sunPatch = vec3(mountain.xy * .000377, mountain.z * .000537) + uFront.xyz;
    float local = textureLod(uWeather, sunPatch, 0.).x;
    float burst = textureLod(uWeather, sunPatch * 2. + vec3(.17, .31, .47), 0.).y;
    float shift = smoothstep(.38, .736, local + .203 * (burst - .5));
    float lit =
        (.326 + .674 * shift) * shine * (.411 * light + .589 * slant) * (.148 + .852 * through);
    float sunset = uSun.z;
    float glimmer = smoothstep(.019, .78, n.z + flurry) * cover;
    vec3 warm = mix(vec3(.95, .896, .811), vec3(1., .529, .273), sunset);
    vec3 ember = warm * (.274 + .813 * sunset + .477 * uCoast.y);
    colour *= .965 - .301 * sunset - .247 * uLight.z;
    colour += ember * lit * (.587 + .946 * value + .914 * glimmer + .248 * rim);
    colour += ember * through * shift * (.113 + .131 * glimmer) * smoothstep(.57, .92, shelter);
    colour += ember * (.113 * mist + .117 * shift) * smoothstep(.3, .88, shelter) * cover;
    colour *= mix(vec3(.678, .792, .912), vec3(1.), through);
    vec3 night = (vec3(.236, .401, .678) * (.287 + .378 * uMoon.z)) * colour;
    night += vec3(.181, .242, .371) * uMoon.z * lit * (.283 + .547 * glimmer);
    colour = mix(colour, night, uLight.y);
    result = vec4(shoulder(colour), summitDepth(depth));
}
