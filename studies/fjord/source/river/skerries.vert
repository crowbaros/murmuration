uniform float uBelow;
out vec3 slope;
out vec4 stone;
out vec3 sight;

float levelAt(ivec2 p) {
    return relief(texelFetch(uSkerries, p, 0).rgb);
}

void main() {
    int i = gl_VertexID;
    ivec2 pixel = ivec2(i % 1664, i / 1664);
    vec3 land = texelFetch(uSkerries, pixel, 0).rgb;
    vec2 m = vec2(pixel - ivec2(832, 0)) * grid * vec2(uShallows.z, 1.) + vec2(.0, 6.);
    float height = relief(land);
    vec3 place = vec3(m, height);
    vec3 world = place - uTravel.xyz;
    ivec2 x = ivec2(1, 0);
    ivec2 y = ivec2(0, 1);
    slope = normalize(vec3((levelAt(pixel - x) - levelAt(pixel + x)) * uShallows.z,
                           levelAt(pixel - y) - levelAt(pixel + y), grid * 2.));
    stone = vec4(place, land.b);
    if (uBelow > .5) world.z = 2. * waterline(m) - world.z - 2. * uTravel.z;
    sight = eye - world;
    vec2 at = raster(project(world)) * 2. - 1.;
    gl_Position = vec4(at * world.y, world.y * .997 - 4., world.y);
}
