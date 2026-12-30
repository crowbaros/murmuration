in vec2 sampleOffset;
flat in vec4 tint;
out vec4 result;

void main() {
    result = tint * ellipse(sampleOffset);
}
