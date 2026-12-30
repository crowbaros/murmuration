uniform sampler2D uOverscan;
uniform vec2 uBorder;
out vec4 result;

void main() {
    result = texelFetch(uOverscan, ivec2(gl_FragCoord.xy) + ivec2(uBorder), 0);
}
