in vec2 bead;
flat in vec4 caustic;
out vec4 result;
void main() {
    float r = length(bead);
    float d = 1. - smoothstep(.39, 1., r);
    if (d <= 0.) discard;
    float spark = ellipse((bead - vec2(.18, .37)) / .582);
    float edge = bell((r - .693) / .194);
    vec3 stone = vec3(.134, .166, .205);
    vec3 beam = mix(vec3(.73, .823, .927), vec3(1., .879, .689), uSun.z);
    float light = (.35 + .81 * uLight.x + .16 * uMoon.z);
    float glint = caustic.w * (.568 + .61 * spark) + .471 * edge + .231 * spark;
    vec3 c = stone + beam * glint * light;
    float alpha = d * caustic.z * .84;
    result = vec4(finish(c, caustic.xy) * alpha, alpha);
}
