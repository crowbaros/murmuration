in vec4 natural;
in float translucence;
out vec4 result;
void main() {
    vec2 p = windowAt(gl_FragCoord.xy);
    float clear = inFront(p, natural.w);
    if (clear < mix(.5, .005, uSummit.w)) discard;
    float alpha = translucence * mix(1., clear, uSummit.w);
    result = vec4(finish(natural.rgb, p) * alpha, alpha);
}
