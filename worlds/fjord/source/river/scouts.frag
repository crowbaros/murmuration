uniform vec4 uWind;
uniform float uFlockLayer;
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
    if (uFlockLayer == .0) plumage = finish(plumage, p);
    result = vec4(plumage * alpha, alpha);
}
