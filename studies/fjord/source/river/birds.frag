flat in vec4 spine;
flat in vec4 bill;
flat in vec4 wingA;
flat in vec4 wingB;
flat in vec4 tint;
flat in vec4 joint;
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
void main() {
    float size = joint.x;
    float weight = size * (.052 + .142 * joint.y);
    float level = max(feather(wingA, weight), feather(wingB, weight));
    vec2 head = .621 * spine.zw + .49 * bill.zw;
    level = max(level, traceLine(.57 * spine.xy, head, size * .123, size * .102));
    level = max(level, traceLine(head, 1.116 * spine.zw + .32 * bill.zw, size * .102, size * .016));
    level = max(level, traceLine(spine.xy - .692 * bill.xy, spine.xy + .692 * bill.xy, size * .055,
                                 size * .055));
    level = max(level, traceLine(spine.xy, .32 * spine.xy, size * .118, size * .078));
    if (level < .004) discard;
    vec2 p = windowAt(gl_FragCoord.xy / uPixels);
    float clear = inFront(p, joint.z);
    if (uFlow.w > .5 && p.y > horizon) {
        vec3 sound = textureLod(uShelter, coast(p), pitch()).rgb;
        float openWater = (1. - headland(p, .0, pitch()).a) * (1. - lowerRidges(p, .0, pitch()).a);
        clear = max(clear, sound.g * openWater);
    }
    float alpha = level * clear * tint.a;
    result = vec4(tint.rgb * alpha, alpha);
}
