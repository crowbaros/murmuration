uniform sampler2D uFronds;
uniform sampler3D uWeather;
in vec2 blade;
in vec3 wood;
in float alignment;
in float level;
in vec3 radiance;
flat in float shoot;
out vec4 colour;
void main() {
    float alpha = 1.;
    vec3 light = radiance;
    if (shoot > .5) {
        float coverage = textureLod(uFronds, blade, level).r;
        alpha = sat(coverage * 1.43 - .009) * smoothstep(.142, .418, alignment);
        light *= mix(1.135, .946, coverage);
#ifdef SEASONAL
        float rim = smoothstep(.102, .251, radiance.g + .048 * coverage);
        light += rim * (vec3(.143, .179, .206) * uSeason.x + vec3(.013, .027, .0) * uSeason.y) *
                 (1. - .73 * uLight.y) * uComfort.x;
#endif
    } else {
        vec3 vein = wood * vec3(1.49, 1.49, .34);
        float scale = textureLod(uWeather, vein, .0).g;
        vec2 stripe = vec2(wood.x + .32 * wood.y, wood.z) * vec2(.57, .147);
        float grain = textureLod(uGust, stripe + .013 * scale, .81).r;
        light *= .61 + .36 * scale + .465 * grain;
        float lichen = smoothstep(.55, .76, scale + .42 * (grain - .5));
        light += vec3(.042, .05, .037) * lichen * (.73 + .27 * alignment) * uComfort.x *
                 (1. - .63 * uLight.y);
    }
    colour = vec4(alpha * light, alpha);
}
