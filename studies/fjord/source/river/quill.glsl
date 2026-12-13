uniform vec4 uQuill;
vec2 tangent(vec2 p) {
    vec2 rotation = uQuill.xy;
    vec2 v = mat2(rotation, vec2(-rotation.y, rotation.x)) * p;
    return vec2(v.x * uBrush.y, v.y);
}
vec2 pointOfContact(float t) {
    vec2 forward = vec2(.06622 + 10.34 * t - .55 * t * t, -.48346 - 6.48 * t * t);
    vec2 reverse = vec2(.05655 + 10.38 * t - .61 * t * t, -.43566 - .028 * t - 7.23 * t * t);
    return uBrush.zw + tangent(uBrush.y > 0. ? forward : reverse);
}
float strokeAt(float f) {
    return mix(uQuill.z, uQuill.w, f);
}
