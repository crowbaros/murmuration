uniform vec4 uWind;
in vec4 natural;
in float translucence;
out vec4 result;
void main() {
    vec2 p = windowAt(gl_FragCoord.xy);
    float clear = inFront(p, natural.w);
    if (clear < mix(.5, .005, uSummit.w)) discard;
    float alpha = translucence * mix(1., clear, uSummit.w);
    vec3 plumage = natural.rgb;
    if (int(uWind.y) == 8) {
        const float knee = .74;
        vec3 excess = max(plumage - knee, vec3(0.));
        plumage -= excess * excess / (1. - knee + excess);
    }
    result = vec4(finish(plumage, p) * alpha, alpha);
}
