flat in vec4 spine;
flat in vec4 bill;
flat in vec4 wingA;
flat in vec4 wingB;
flat in vec4 tint;
flat in vec4 joint;
#ifdef STEERING_BANK
flat in vec2 wingLight;
#endif
in vec2 sampleOffset;
uniform vec4 uFlow;
out vec4 result;
float traceLine(vec2 a, vec2 b, float wide, float narrow) {
    vec2 delta = b - a;
    float t = sat(dot(sampleOffset - a, delta) / max(.00001, dot(delta, delta)));
    vec2 d = sampleOffset - a - delta * t;
    float r = mix(wide, narrow, t);
    float inner = max(0., r - .56);
    float outer = r + .56;
    return min(1., r * 2.06) * (1. - smoothstep(inner, outer, length(d)));
}
float feather(vec4 ends, float width) {
    vec2 wrist = ends.xy;
    vec2 tip = ends.zw;
    vec2 knuckle = mix(wrist, tip, .608) + .086 * spine.zw;
    float elbow = traceLine(.094 * spine.zw, wrist, width * 1.03, width);
    float hand = traceLine(wrist, knuckle, width * .96, width * .821);
    float flight = traceLine(knuckle, tip, width * .87, width * .079);
    return max(max(elbow, hand), flight);
}
float distant(float size) {
    float weight = size * (.052 + .142 * joint.y);
    float level = max(feather(wingA, weight), feather(wingB, weight));
    vec2 head = .621 * spine.zw + .49 * bill.zw;
    level = max(level, traceLine(.57 * spine.xy, head, size * .123, size * .102));
    level = max(level, traceLine(head, 1.116 * spine.zw + .32 * bill.zw, size * .102, size * .016));
    level = max(level, traceLine(spine.xy - .692 * bill.xy, spine.xy + .692 * bill.xy, size * .055,
                                 size * .055));
    level = max(level, traceLine(spine.xy, .32 * spine.xy, size * .118, size * .078));
    return level;
}
float primaries(vec4 ends, vec2 knuckle, float width, float size) {
    vec2 hand = ends.zw - ends.xy;
    vec2 lead = spine.zw;
    float inner = .36 * width;
    float edge = size * .009;
    float flick = traceLine(knuckle - .199 * lead, ends.xy + .56 * hand - .46 * lead,
                            inner, edge);
    flick = max(flick, traceLine(knuckle - .142 * lead,
                                 ends.xy + .867 * hand - .30 * lead, inner, edge));
    flick = max(flick, traceLine(knuckle - .066 * lead, ends.zw - .099 * lead, inner, edge));
    flick = max(flick, traceLine(knuckle + .041 * lead,
                                 ends.zw + .117 * lead + .08 * bill.zw, inner, edge));
    flick = max(flick, traceLine(knuckle + .129 * lead,
                                 ends.xy + .839 * hand + .247 * lead, inner, edge));
    flick = max(flick, traceLine(knuckle + .182 * lead,
                                 ends.xy + .564 * hand + .359 * lead, inner, edge));
    return flick;
}
float quills(vec4 ends, float detail, float size) {
    vec2 upper = ends.xy;
    vec2 hand = ends.zw - upper;
    vec2 lead = spine.zw;
    vec2 elbow = .541 * upper - .147 * lead + .194 * bill.zw;
    vec2 knuckle = upper + .416 * hand + .048 * lead;
    float facing = abs(dot(vec2(lead.y, -lead.x), hand)) /
                   max(.0001, length(hand) * size * .426);
    float width = size * (.034 + .178 * min(facing, 1.));
    float spread = size * (.039 + .157 * joint.y);
    float arm = traceLine(.013 * lead + .285 * bill.zw, elbow, spread * .69, spread);
    arm = max(arm, traceLine(elbow, upper, spread, spread * 1.07));
    arm = max(arm, traceLine(upper, knuckle, spread * 1.07, width * .87));
    float fan = traceLine(knuckle, ends.zw - .015 * lead, width * .87, width * .093);
    if (detail > .0) fan = mix(fan, primaries(ends, knuckle, width, size), detail);
    return max(arm, fan);
}
float silhouette(float size) {
    float detail = smoothstep(8., 17., size);
    float level = max(quills(wingA, detail, size), quills(wingB, detail, size));
    vec2 head = .617 * spine.zw + .44 * bill.zw;
    vec2 base = .812 * spine.zw + .57 * bill.zw;
    vec2 chest = .206 * spine.zw;
    level = max(level, traceLine(.536 * spine.xy, chest, size * .059, size * .119));
    level = max(level, traceLine(chest, head, size * .119, size * .081));
    level = max(level, traceLine(head, base, size * .081, size * .048));
    level = max(level, traceLine(base, 1.147 * spine.zw + .35 * bill.zw, size * .047, size * .01));
    vec2 tail = 1.048 * spine.xy - .116 * bill.zw;
    vec2 root = .329 * spine.xy;
    level = max(level, traceLine(root, tail, size * .06, size * .046));
    level = max(level, traceLine(root, .94 * tail - 1.11 * bill.xy, size * .062, size * .041));
    level = max(level, traceLine(root, .94 * tail + 1.11 * bill.xy, size * .062, size * .041));
    level = max(level, traceLine(.932 * tail - 1.118 * bill.xy, .932 * tail + 1.118 * bill.xy,
                                 size * .038, size * .038));
    return level;
}

void main() {
    float size = joint.x;
    float level;
    if (size < 3.5) level = distant(size);
    else {
        level = silhouette(size);
        if (size < 6.) level = mix(distant(size), level, smoothstep(3.5, 6., size));
    }
    if (level < .004) discard;
    vec2 p = windowAt(gl_FragCoord.xy);
    float clear = inFront(p, joint.z);
    if (uFlow.w > .5 && p.y > horizon) {
        vec3 sound = textureLod(uShelter, coast(p), pitch()).rgb;
        float openWater = (1. - headland(p, .0, pitch()).a) * (1. - lowerRidges(p, .0, pitch()).a);
        clear = max(clear, sound.g * openWater);
    }
    float alpha = level * clear * tint.a;
    vec3 colour = tint.rgb;
#ifdef STEERING_BANK
    if (max(wingLight.x, wingLight.y) > .0) {
        // Catch the light on the spread feathers and leave the breast dark.
        vec2 reach = vec2(dot(sampleOffset, wingA.zw), dot(sampleOffset, wingB.zw));
        vec2 outer = smoothstep(.066, .297, reach / max(.01, size * size));
        vec2 lit = wingLight * outer;
        vec3 silver = mix(vec3(.319, .402, .537), vec3(.627, .426, .261), uLight.x);
        colour += silver * max(lit.x, lit.y);
    }
#endif
    result = vec4(colour * alpha, alpha);
}
