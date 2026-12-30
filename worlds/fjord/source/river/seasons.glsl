// Both the visible coast and each reflected ray use the same plate coordinates.
// uSeason gives the weights of winter, spring, summer and autumn, in order.
vec3 seasonalRock(vec3 stone, vec2 q, float depth, float lod) {
    float height = eye.z + (horizon - q.y) * (depth / lens);
    if (height < .2) return stone;

    // Wide beds of windblown snow break up at the finer seams in the rock.
    // Keep the noise on the face as the observer passes or turns away.
    float near = 1. - smoothstep(275., 1100., depth);
    float far = smoothstep(2400., 7900., depth);
    vec2 p = vec2(q.x, horizon - q.y);
    vec2 fold = vec2(p.x - .41 * p.y, .34 * p.x + .78 * p.y);
    vec2 bed = weather(vec3(fold * vec2(.294, .173), .471)) - .5;
    vec2 seam = weather(vec3(p * vec2(1.21, .72) + .13 * bed, .872)) - .5;
    vec2 loc = fold * vec2(1.871, 1.273) + .271;
    vec3 ledge = textureLod(uRock, loc, lod + .95).rgb;
    float fleck = dot(ledge, vec3(.29, .58, .13)) - .26;
    float face = dot(stone, vec3(.27, .54, .19));
    // In the painted distance the air itself is blue. Remove its contribution
    // before deciding which exposed shelves can catch and keep a drift.
    float air = .046 + .068 * smoothstep(279., 1490., depth) +
                .083 * smoothstep(1720., 3640., depth) + .203 * smoothstep(3390., 7150., depth);
    float exposed = smoothstep(air - .024, air + .116, face);
    float split = dot(bed, vec2(.42, .29)) + dot(seam, vec2(.34, .24)) + .48 * fleck;
    float groove = weather(vec3(p * vec2(2.93, .746) + .047 * seam, .153)).r - .5;
    float broken = split + .36 * groove + .27 * fleck;
    float pocket = smoothstep(.241, .714, .57 * exposed + broken + .131);
    float drift = dot(uSeason, vec4(62., 302., 836., 516.));
    float snowline = drift + (94. + .24 * drift) * bed.g;
    float high = smoothstep(-71., 161., height - snowline + 108. * split);
    float dust = uSeason.x * smoothstep(1.8, 81., height) * (.61 + .22 * near);
    float snow = max(high, dust) * (.066 + .934 * pocket) * (1. - .29 * far);
    float canopy = smoothstep(.014, .073, face);
    snow *= canopy * (.69 + .31 * exposed);

    // Older snow already present in the inlet light gives way to dark stone
    // in summer. Keep the permanent cover on the far peaks.
    float old = smoothstep(.293 + .139 * far, .489 + .096 * far, face);
    float thawed = (uSeason.z + .61 * uSeason.w + .27 * uSeason.y) * (1. - high);
    stone *= 1. - .26 * old * thawed * (1. - far);

    // Low plants cling to the broken shelves. The dark cracks and the
    // steep faces below them keep their slate colour through the summer.
    float ceiling = 174. + 83. * bed.g + 27. * groove;
    float soil = smoothstep(1., 31., height) * (1. - smoothstep(ceiling, ceiling + 145., height));
    float shelf = smoothstep(.071, .74, exposed + .31 * seam.x + .17 * groove);
    float lichen = clamp(.72 + 3.31 * fleck + .47 * groove + .316 * seam.y, .087, 1.);
    float groundCover = soil * (.21 + .79 * shelf) * lichen * canopy * (1. - far) * (1. - old);
    vec3 green = vec3(.034, .058, -.004) * uSeason.z + vec3(.022, .039, .004) * uSeason.y;
    vec3 bracken = vec3(.093, .041, -.008) * uSeason.w;
    stone += (green + bracken) * groundCover;

    float shelter = .63 + .26 * exposed + .31 * fleck + .117 * bed.x;
    vec3 frost = vec3(.531, .632, .743) * shelter * mix(1., .78, near);
    return mix(stone, max(stone, frost), snow);
}

vec4 seasonalPlane(vec4 rock, vec2 q, float depth, float lod) {
    if (rock.a > .01) rock.rgb = seasonalRock(rock.rgb / rock.a, q, depth, lod) * rock.a;
    return rock;
}

vec3 seasonalReflection(vec3 colour, vec2 q, float lod) {
    vec3 data = textureLod(uShelter, coast(q), lod).rgb;
    if (data.r < .01 || q.y >= horizon) return colour;
    vec3 wall = seasonalRock(colour, q, depthAt(data.b), lod);
    return mix(colour, wall, smoothstep(.11, .91, data.r));
}
