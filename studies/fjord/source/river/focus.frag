uniform sampler2D uHaze;
uniform vec2 uBorder;
uniform vec2 uGrain;
out vec4 result;

void main() {
    vec2 extent = vec2(textureSize(uHaze, 0));
    vec2 at = (gl_FragCoord.xy + uBorder) / extent;
    float radius = uFocus.x * uPixels.y / uView.w;
    if (uWaterFocus.y > 0.) {
        float plane = windowAt(gl_FragCoord.xy).y - horizon;
        float best = lens * (eye.z + uTravel.z) / max(1., uWaterFocus.x);
        float offset = abs(plane / best - 1.);
        float shore = smoothstep(.015, .126, plane);
        float blur = mix(.151, 1., smoothstep(.01, .485, offset));
        float rise = mix(1., 2.61, shore);
        radius *= mix(1., mix(rise, blur, uWaterFocus.z), uWaterFocus.y);
    }
    float falloff = log2(max(1., radius * .306));
    vec3 colour = textureLod(uHaze, at, falloff).rgb;
    vec3 energy = colour * colour;
    float total = 1.;
    vec2 axis = vec2(1., 0.);
    for (int i = 0; i < 19; i++) {
        float r = sqrt((float(i) + .57) / 19.);
        axis = mat2(-.73736888, .67549029, -.67549029, -.73736888) * axis;
        vec2 p = at + axis * r * radius / extent;
        vec3 sampleColour = textureLod(uHaze, p, falloff).rgb;
        float weight = (1. - .41 * r * r) * (.81 + .58 * sampleColour.g);
        energy += weight * sampleColour * sampleColour;
        total += weight;
    }
    vec3 c = mix(colour, sqrt(energy / total), smoothstep(.0, .76, radius));
    float grain = (rand(gl_FragCoord.xy + uGrain) - .5) * .0045;
    result = vec4(c + grain * smoothstep(.0, 1., radius), 1.);
}
