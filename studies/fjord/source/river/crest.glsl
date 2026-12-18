vec3 rollingFront(float t, vec4 seed, vec3 h) {
    float phase = uShape.y;
    int style = int(uWind.z);
    float wind = uFlow.y;
    float amplitude = uShape.w;
    float lane = h.x;
    float reach = lane * lane * (.06 + .94 * lane);
    float rank = lane * (.19 + .81 * lane);
    float clock = t * uWind.w;
    float radius = .068 + .932 * pow(h.y, .431);
    float spin = turn * h.z;
    float edge = seed.w;
    float delay = 19.1 * uShape.z * reach + .601 * edge + .26 * seed.x;
    if (style != 3) delay = mix(delay, 19.1 * uShape.z * lane, style == 2 ? .471 : .61);
    float q = clock - delay;
    float roll = turn * (.0182 * q + .37 * lane) + phase;
    float theta = spin + .064 * q + .17 * seed.z;
    float core = 1. - smoothstep(.16, .771, lane);
    float age = clock - uShape.z * 19.1 * rank;
    float rising = smoothstep(-17., -3., q);
    float dense = envelope(age, -21., -1., 4., 22.);
    float up = sin(q * .174 + .37 * phase - .73);
    float launch = 77.9 + 39.3 * tanh(.102 * (q + 8.61)) + 14.1 * up;
    if (style == 0) launch = 88. + 18. * cos(.146 * q + phase + .46 * lane);
    if (style == 1) launch = 103. - 39. * tanh(.131 * (q + 5.9)) + 14. * up;
    if (style == 2) launch = 98. + 10. * up;
    float spiral = roll - .41 * phase;
    float drift = .227 * sin(.139 * age + phase + .4 * seed.y);
    float a = theta + drift;
    float steep = sin(.151 * q + 1.7 * lane + .628 * phase);
    float brow =
        .156 * sin(a * 2. - 2.41 * lane + .119 * q) + .071 * cos(spiral + 3. * a - 5. * radius);
    radius += .102 * sin(2. * a + 7.83 * radius + .24 * spiral);
    float spread = 1.34 - .34 * dense;
    float thick = 10.7 + (.92 + .08 * up) * core * 33.;
    float arc = sin(a + brow) * radius;
    float across = cos(a + brow) * radius;
    float lift = thick * arc;
    float deep = 26. * seed.x + 16. * seed.w + 14. * cos(a + .17 * q);
    float front = (17. + core * 27.) * across;
    vec2 wall = rotate2(vec2(front, lift), .23 + .53 * sin(spiral));
    float ribbon = sin(1.41 * wall.x / 22. + .182 * q + .31 * phase);
    float compression = (1. - .31 * bell(steep / .61)) * (.63 + .37 * rising);
    float lean = .22 * wall.y + .11 * deep;
    float crest = 9.3 * bell(wall.x / 29.) * dense;
    float laneX = wall.x * spread + lean + crest + 1.46 * seed.y;
    float laneZ = wall.y * compression + .112 * deep + 2.11 * seed.z;
    float push = core * bell((q + .67) / 10.54);
    if (style == 0) {
        float fork = tanh(6.91 * (seed.x + .17 * edge));
        float opening = bell((q + 6.71) / 9.67);
        float gust = sin(.173 * age + phase + .55 * seed.w);
        laneX = laneX * .86 + 11. * fork + 9. * gust;
        laneZ = .41 * laneZ + fork * (47. * opening - 9.) + 8. * gust;
        deep += fork * 22. + 30. * lane - 8.;
    } else if (style == 1) {
        float rotor = (.118 * age + phase * .69 + lane * 3.79);
        vec2 bend = rotate2(vec2(29. * seed.x + 11. * seed.y, 7. * seed.z), rotor);
        laneX = .713 * laneX + .48 * bend.x + 7.3 * seed.x;
        laneZ = .48 * laneZ + .816 * bend.y + 16. * sin(rotor + seed.x);
        deep += .84 * bend.x + 39. * lane;
    } else if (style == 2) {
        float twist = phase + .159 * q + lane * 6.88 + .38 * edge;
        vec2 curl = rotate2(vec2(28. * seed.x + 11. * edge, 8. * seed.y), twist);
        vec2 roll = vec2(sin(twist), cos(twist));
        laneX = .48 * laneX + curl.x + (42. + 8. * seed.z) * roll.x;
        laneZ = .39 * laneZ + .81 * curl.y + 36. * roll.y;
        deep += 18. * roll.y + 12. * seed.z;
    } else {
        float inner =
            (wall.y * compression + .112 * deep + 5.02 * sin(roll + .68 * across + .39 * seed.x)) /
            32.;
        float heel = .57 + .32 * sin(spiral + .68 * lane);
        laneX = mix(laneX,
                    53. * tanh(laneX * .027 + .891) - 35. * inner * inner + 9. * inner + 4. * heel +
                        1.9 * seed.z,
                    push);
        laneZ += push * (.223 * wall.y + 8.61 + .22 * wall.x - .05 * deep);
    }
    float ripple = sin(roll + .68 * across + .39 * seed.x);
    float tail = sin(.175 * age + phase + 5.37 * lane + .78 * edge);
    float x = uBand.z * (t - delay) + 61. + laneX + 8. * ripple;
    if (style != 3) x += style == 2 ? 31. : 51.;
    float y =
        uBand.y + deep - 23. * cos(.152 * q + phase) + 42. * wind * sin(.064 * t + .48 * lane);
    float wake = sin(uSeed.z * 9.61 + 4.43 * lane + .15 * clock);
    float strand = sin(.16 * age + phase + 3.87 * lane + 1.26 * seed.x);
    float z = launch * amplitude + laneZ + 5.02 * ripple + 5.4 * ribbon +
              (1. - core) * (7. * tail + 6.74 * wake);
    z += strand * (.21 * wall.x + 7.2 * (1. - dense));
    float breakaway = pow(max(.0, abs(seed.w) - .761), 2.) * 416.;
    vec3 fall = vec3(-1.18, seed.z, .667 * seed.y) * breakaway;
    vec3 sky =
        vec3(x, y, z) + fall + vec3(.691, .777, .621) * sin(h * 9.93 + q * vec3(1.93, 1.36, 1.78));
    float narrow = 1. - smoothstep(.563, 1.47, uWorld.z / uWorld.w);
    if (narrow > 0.) {
        float turnIn = narrow * 1.113;
        float along = 173. * tanh(sky.x / 173.);
        float offset = sky.y - uBand.y;
        vec2 lane = rotate2(vec2(along, offset), -turnIn);
        sky.x += lane.x - along - 27. * narrow;
        sky.y = uBand.y + lane.y + 127. * narrow;
    }
    sky.x = sky.x * uBand.w - 12. * narrow;
    float line = 12. + 5. * sin(roll + phase + seed.y * .53) + 4.66 * seed.x;
    sky.z = line + 8. * log(1. + exp(min((sky.z - line) / 8., 18.))) + max(.0, sky.z - line - 144.);
    return sky;
}
