in vec4 natural;
in float translucence;
out vec4 result;
void main() {
    vec2 p = windowAt(gl_FragCoord.xy / uPixels);
    if (inFront(p, natural.w) < .5) discard;
    float alpha = translucence;
    result = vec4(finish(natural.rgb, p) * alpha, alpha);
}
