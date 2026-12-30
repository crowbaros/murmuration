vec3 inletLight() {
    vec3 day = mix(vec3(.639, .762, .945), vec3(1., .609, .28), .04 + .96 * uSun.z);
    return mix(day, vec3(.221, .367, .57), uLight.y);
}

vec3 straitAir(vec3 colour, vec2 screen, float range) {
    float depth = min(range, max(.0, -uStrait.y + 58.));
    vec3 ray = vec3(screen.x / lens, 1., (horizon - screen.y) / lens);
    vec3 start = uStrait.xyz + eye;
    float rim = ellipse((screen - uSun.xy) / vec2(.531, .402));
    float bank = .0;
    float veil = .0;
    vec3 scale = vec3(.00257, .00178, .0158);
    vec3 thread = vec3(-.0014, .00143, .00837);
    for (int i = 0; i < 6; i++) {
        float distance = (float(i) + .5) * (depth / 6.);
        vec3 p = start + ray * distance;
        vec3 q = p * scale + uVeil.xwy;
        vec2 cloud = textureLod(uWeather, q, .0).rg;
        vec2 eddy = textureLod(uWeather, p * thread + uFront.xyz + .31 * cloud.x, .0).rg;
        float mist = dot(vec4(cloud, eddy), vec4(.408, .155, .29, .147));
        float threshold = 1. - smoothstep(1.4, 9.1, p.z + 5.3 * (cloud.r - .5));
        float wisp = bell((p.z - 9.3 - (eddy.g - .5) * 5.7) / 5.77);
        float wet = (.12 + .83 * smoothstep(.296, .672, mist));
        bank += wet * (.49 * threshold + .571 * wisp + .15);
        veil += bell((p.z - 12.7) / 25.3);
    }
    float air = depth * (.00017 + .00032 * uLight.z + .00019 * uLight.w);
    float thickness = depth * (bank * (.00032 + .00458 * uReachMist.x) + .000109 * veil) / 6.;
    float amount = (1. - exp(-air - thickness)) * uReachMist.y;
    vec3 haze = mix(vec3(.406, .523, .691), vec3(.104, .177, .268), uLight.y);
    haze += rim * inletLight() * (.106 + .397 * uSun.z);
    float slope = (screen.x - uBeam.x * lens) * .42 + (horizon - screen.y) * .263;
    float breaks = textureLod(uWeather, vec3(slope, .12 * screen.y, .35) + uVeil.xzw, .0).g;
    haze += inletLight() * sat(.48 + 1.35 * (breaks - .5)) * .248 * uBeam.z;
    return mix(colour, haze, sat(amount));
}
