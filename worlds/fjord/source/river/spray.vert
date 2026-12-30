#include "quill.glsl"
out vec2 bead;
flat out vec4 caustic;
void main() {
    float n = float(gl_InstanceID);
    vec2 key = vec2(n, uBrush.w);
    float portion = rand(key + .17);
    float start = strokeAt(portion);
    float age = uBrush.x - start;
    float power = sin(portion * pi);
    float kick = .28 + 1.71 * pow(rand(key + 4.8), 1.73) * (.33 + .67 * power);
    float lift = age * (kick - 4.905 * age);
    if (age <= 0. || lift <= 0.) {
        gl_Position = vec4(2., 2., 2., 1.);
        return;
    }
    float spin = turn * rand(key + 1.96);
    vec2 drift = vec2(.612 + 2.48 * rand(key + 1.37), -.24) +
                 vec2(cos(spin), sin(spin)) * (.41 + .873 * power);
    vec2 startXY = pointOfContact(start);
    vec3 world = vec3(startXY + age * tangent(drift), lift) - uTravel.xyz;
    vec2 centre = project(world);
    float radius = .0009 + .0035 * pow(rand(key + 7.13), 2.);
    float pixels = radius * lens / world.y * uPixels.y / uView.w;
    float size = max(1.06, pixels);
    float wink = .5 + .5 * sin(n * 74.39 + age * 18.);
    float gleam = smoothstep(.14, .82, wink);
    float strength = smoothstep(.0, .007, lift) * min(1., 1.84 * pixels / size);
    caustic = vec4(centre, strength, gleam);
    bead = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.;
    vec2 at = raster(centre) + bead * size / uPixels;
    gl_Position = vec4((at * 2. - 1.) * world.y, world.y * .997 - 4., world.y);
}
