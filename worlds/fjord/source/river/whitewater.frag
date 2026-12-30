in vec2 streak;
flat in vec4 tint;
flat in vec3 extent;
out vec4 result;

void main() {
    vec2 local = vec2(streak.x, max(0., abs(streak.y) - extent.y));
    float cover = ellipse(local / extent.x) * extent.z;
    result = vec4(tint.rgb, tint.a * cover);
}
