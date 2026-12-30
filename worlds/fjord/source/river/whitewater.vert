out vec2 streak;
flat out vec4 tint;
flat out vec3 extent;

float driftAt(float i, float factor, float phase) {
    return rand(vec2(i * factor, phase));
}

void main() {
    float i = float(gl_InstanceID);
    bool lower = gl_InstanceID % 3 == 0;
    bool splash = gl_InstanceID % 5 < 2;
    int layer = gl_InstanceID % 7;
    float base = driftAt(i, .421, 6.73);
    float birth = driftAt(i, .516, 13.89);
    float v = driftAt(i, .1791, 354.8);
    float w = driftAt(i, .936, 13.13);
    float spin = driftAt(i, .751, 33.159);
    float width = driftAt(i, .698, 1.984);
    float gust = .217 * sin(turn * (uTorrent.y + w)) + .183 * cos(turn * (uTorrent.w + v));
    float wind = .76 * uCoast.z + gust;
    vec3 p;
    vec3 speed;
    float opacity;
    float water = .634 + .67 * smoothstep(.031, .93, uCoast.x);
    if (splash) {
        float time = fract(uTorrent.x * 3. + birth) * 7.367 / 3.;
        float angle = turn * base;
        float rise = 1.88 + 10.64 * v * v + .81 * gust;
        float range = (1.43 + 9.96 * w) * (.74 + .24 * v);
        vec3 origin = lower ? vec3(-28.3, -57.7, 3.71) : vec3(-14.15, -20.86, 57.2);
        vec3 launch = vec3(range * cos(angle) + 1.61 * wind, -range * abs(sin(angle)) - .74, rise);
        vec3 acceleration = vec3(1.62 * wind, 0., -9.81);
        origin.x += 6.72 * (spin - .5) + .71 * wind;
        origin.y += 4.71 * (width - .88);
        origin.z += 1.83 * (spin - .59);
        speed = launch + time * acceleration;
        p = origin + time * (launch + .5 * time * acceleration);
        opacity = smoothstep(.03, .21, time) * (1. - smoothstep(1.43, 2.44, time));
        opacity *= smoothstep(-2.61, .86, p.z - origin.z);
    } else {
        float time = lower ? fract(uTorrent.z * 4. + birth) * 10.911 / 4.
                           : fract(uTorrent.z * 2. + birth) * 10.911 / 2.;
        float duration = lower ? 2.24 : 4.02;
        float scatter = .477 + .76 * spin;
        float jet = (float(layer) - 3.) * .722;
        vec3 origin = lower ? vec3(-23.14, -44.49, 34.) : vec3(9., 0., 142.);
        vec3 launch = lower ? vec3(-2.24, -5.71, -2.64) : vec3(-5.58, -4.6, -1.61);
        origin.x += water * (.641 * jet + .613 * (base - .5));
        origin.z += .257 * (v - .5);
        origin.y += .98 * (w - .66);
        launch.x += .331 * jet + (base - .5) * 2.217 * scatter + .42 * gust;
        launch.y += 2.46 * (w - .77) * scatter;
        launch.z += 2.61 * (v - .42);
        float drag = .13 + .73 * spin;
        vec3 acceleration = vec3(.51 * wind, -.181 * width, -9.81 + drag);
        speed = launch + time * acceleration;
        p = origin + time * (launch + .5 * time * acceleration);
        opacity =
            smoothstep(.01, .63, time) * (1. - smoothstep(duration - .23, duration + .41, time));
    }
    vec3 eyeSpace = p - uFalls.xyz;
    if (opacity <= 0. || eyeSpace.y <= 2.1 || p.z < .0) {
        gl_Position = vec4(2., 2., 0., 1.);
        return;
    }
    float pixel = lens * uPixels.y / (uWorld.w * eyeSpace.y);
    float size = (.011 + .042 * width * width) * pixel * (splash ? .66 : 1.);
    float thick = max(.627, size);
    vec2 course = pixel * (speed.xz - speed.y * eyeSpace.xz / eyeSpace.y);
    float run = min(18., length(course) * (.0029 + .0026 * spin));
    vec2 axis = normalize(course + vec2(.0, .0001));
    vec2 normal = vec2(axis.y, -axis.x);
    vec2 radius = vec2(thick * 1.98, run + thick * 1.98);
    vec2 vertex = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.;
    streak = vertex * radius;
    extent = vec3(thick, run, 1. / (1. + .22 * run));
    vec2 film = (vec2(0., horizon) + vec2(1., -1.) * lens * eyeSpace.xz / eyeSpace.y - uWorld.xy) /
                uWorld.zw;
    vec2 xy = film * vec2(2., -2.) + 2. * (axis * streak.y + normal * streak.x) / uPixels;
    gl_Position = vec4(xy * eyeSpace.y, .997 * eyeSpace.y - 4., eyeSpace.y);
    vec3 sunlight = mix(vec3(.771, .866, .949), vec3(1., .895, .76), uLight.x);
    vec3 colour = mix(sunlight, vec3(.274, .366, .526), uLight.y);
    float light = .264 + .167 * spin + .031 * exp(-square((v - .83) / .08));
    tint = vec4(colour * light, opacity * (splash ? .463 : .347) * (.53 + .38 * water) *
                                    min(1., square(size / .61)));
}
