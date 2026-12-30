layout(location = 0) in vec4 aPlace;
layout(location = 1) in vec4 aNormal;
layout(location = 2) in vec4 aSky;
uniform float uBelow;
out vec3 surfacePoint;
out vec4 biology;
out vec3 towards;
out vec4 ambient;
out vec3 slope;
#ifdef SPRUCE
layout(location = 3) in vec4 aRoot;
layout(location = 4) in vec4 aSpin;
#endif

vec4 shorePosition(vec3 p) {
    if (p.y > .017) {
        vec2 screen = raster(project(p)) * 2. - 1.;
        return vec4(screen * p.y, .997 * p.y - 4., p.y);
    }
    vec2 point = vec2(p.x, eye.z - p.z) * lens;
    vec2 center = vec2(.0, horizon) - uWorld.xy;
    vec2 film = ((point + center * p.y) * vec2(1., -1.) / uWorld.zw + .5 * p.y) * uFilm.zw;
    vec2 at = 2. * (film - uFilm.xy * p.y) / uPixels - p.y;
    return vec4(at, .997 * p.y - 4., p.y);
}

void main() {
    vec3 p;
#ifdef SPRUCE
    vec3 model = aPlace.xyz / 24000.;
    vec4 data = aNormal / 16384.;
    vec4 root = aRoot / 128.;
    vec4 spin = aSpin / 16384.;
    mat2 rot = mat2(spin.x, spin.y, -spin.y, spin.x);
    model.xy = rot * model.xy * spin.z;
    float phase = turn * spin.w;
    float side = length(model.xy);
    float top = model.z;
    float gust = sin(turn * uDrift.w + dot(root.xy, vec2(.131, .217)) + phase * .47);
    float pulse = sin(turn * 12. * uComfort.z + root.x * .019 + top + .31 * phase);
    float wind = (.003 + .011 * uAir.w) * (.61 * uCoast.z + .4 * gust + .34 * pulse);
    model.x += wind * top * top;
    model.z -= side * .022 * gust;
    p = root.xyz + model * root.w;
    float outside = side * 1.63 + top * .39;
    float bright = .28 + .49 * outside + .46 * data.z;
    biology = vec4(data.xy, bright, spin.w);
    float azimuth = turn * fract(aNormal.w / 256.);
    float h = floor(aNormal.w / 256.) / 127.;
    vec2 face = rot * vec2(cos(azimuth), sin(azimuth)) * sqrt(max(.0, 1. - h * h));
    vec3 plane = normalize(vec3(face, h * spin.z));
    vec3 observer = (uStrait.xyz + eye) * vec3(uStrait.w, 1., uBelow > .5 ? -1. : 1.);
    float alignment = abs(dot(plane, normalize(observer - p)));
    float extent = aPlace.w * root.w * sqrt(spin.z) / 24000.;
    ambient = vec4((p.z - root.z) / root.w, alignment, extent, min(1., side * 13.));
    slope = vec3(model.xy, .019 + .051 * top);
#else
    p = aPlace.xyz / 128.;
    biology = vec4(aPlace.w / 16384., aNormal.w / 127., 0., 0.);
    slope = aNormal.xyz / 127.;
    ambient = aSky / 255.;
#endif
    p.x *= uStrait.w;
    slope.x *= uStrait.w;
    vec3 relative = p - uStrait.xyz;
    surfacePoint = p;
    towards = eye - relative;
    if (uBelow > .5) relative.z = -p.z - uStrait.z;
    gl_Position = shorePosition(relative);
}
