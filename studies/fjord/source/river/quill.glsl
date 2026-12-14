uniform vec4 uQuill;
vec2 tangent(vec2 p) {
    vec2 rotation = uQuill.xy;
    vec2 v = mat2(rotation, vec2(-rotation.y, rotation.x)) * p;
    return vec2(v.x * uBrush.y, v.y);
}
vec2 pointOfContact(float t) {
    vec2 forward = vec2(.06596 + 10.334 * t - .505 * t * t, -.48525 - .00177 * t - 6.575 * t * t);
    vec2 reverse = vec2(.0566 + 10.391 * t - .555 * t * t, -.43545 - .03162 * t - 7.117 * t * t);
    return uBrush.zw + tangent(uBrush.y > 0. ? forward : reverse);
}
float strokeAt(float f) {
    return mix(uQuill.z, uQuill.w, f);
}
