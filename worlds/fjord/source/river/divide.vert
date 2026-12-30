layout(location = 0) in vec4 aPlace;
layout(location = 1) in vec4 aNormal;
layout(location = 2) in vec4 aSky;

centroid out vec3 mountain;
centroid out vec3 incline;
centroid out vec3 deposit;
centroid out vec4 daylight;

void main() {
    vec3 p = aPlace.xyz * vec3(.5, .5, .0625);
    vec3 ray = p - uSummit.xyz;
    vec2 centre = vec2(.0, horizon) - uWorld.xy;
    vec2 film = (ray.xz * vec2(1., -1.) * lens + centre * ray.y) * vec2(2., -2.) / uWorld.zw;
    gl_Position = vec4(film, ray.y - 16., ray.y);
    mountain = p;
    incline = aNormal.xyz / 127.;
    deposit = vec3(aNormal.w / 127., floor(aPlace.w / 128.) / 255., mod(aPlace.w, 128.) / 127.);
    daylight = aSky / 255.;
}
