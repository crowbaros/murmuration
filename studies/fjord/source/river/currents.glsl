vec3 billow(float t, vec4 seed, vec3 h, int style) {
    float w = uWind.z;
    float phase = uShape.y;
    float u = .872 * seed.x + .223 * (h.x - .5);
    vec2 plane = rotate2(seed.yz, uSeed.z);
    plane = plane * inversesqrt(2.8 + plane * plane * .63);
    float v = plane.x * .693;
    float n = plane.y * .67;
    float r = seed.w;
    float width = uShape.z * (.83 + .047 * sin(phase));
    float centre = .312 * sin(phase);
    float speed = .781 + .163 * w;
    float now = t * speed;
    float tilt = (w - .5) * .91 + .13 * cos(phase);
    float lane = u * .81 + v * .627 + n * .32;
    float signal = now - (u * 9.32 + v * 2.47 + n * 1.15) - 4.31 * sin(phase);
    float phaseA = .171 * now + phase;
    float phaseB = .227 * signal + .324 * phase;
    float pulse = bell(.178 * signal);
    float peel = bell(.155 * (signal - 4.46));
    float bend = phaseB - 1.4 * u + .38 * n;
    float draught = .69 + .31 * cos(3.03 * (u - centre));
    float shear = sin(phaseA + 2.19 * u - 1.61 * n);
    float front = sin(3.71 * lane + .213 * now + phase * .618);
    float crowd = .72 + .243 * cos(3.81 * v + 2.76 * u - .201 * now);
    vec2 fan = rotate2(vec2(v, n), bend * .517);
    float x = width * u;
    float y = 45. * fan.x;
    float z = 21. * fan.y;
    if (style == 0) {
        float wind = .31 * sin(phaseA - 1.92 * u);
        vec2 sheet = rotate2(vec2(48. * v * draught, 7.6 * n), 1.63 * sin(.82 * bend) + wind);
        x += 21. * shear + 13. * v + 6. * n;
        y = sheet.x + 22. * cos(bend) + 11. * r;
        z = sheet.y + 18. * sin(bend) + 9. * front;
    } else if (style == 1) {
        float fork = tanh(2.9 * (v + .367 * u - .137 * r + .21 * shear));
        float gap = bell((signal - 2.47) * .114);
        x = width * (u * .941 + .24 * n) + 13. * fork;
        y = 29. * n + fork * (34. - 19. * gap) + 17. * shear;
        z = 11.4 * fan.x + fork * (5. + 28. * gap) + 26. * sin(bend - .928) + 7.1 * front;
    } else if (style == 2) {
        float crest = cos(phaseA - 1.83 * u - .642 * v);
        float opening = .148 + .852 * square(sin(bend + .83 * v));
        x = width * (u + .27 * v) + 15. * shear;
        y = 61. * n + 14. * r + 23. * front;
        z = (9. + 21. * opening) * v + 22. * crest + 13. * shear + 5.8 * front;
        z += 7.26 * tanh(3.4 * front) * draught;
    } else if (style == 3) {
        float roll = 3.72 * u + .48 * fan.x + .219 * now + phase;
        float radius = (31. + 14. * v) * (.71 + .29 * draught);
        float curl = sin(roll + 1.14 * n);
        x = width * (.526 * u + .21 * v) + radius * cos(roll) + 14. * n + 9. * shear;
        y = 32. * n + radius * curl + 6. * r;
        z = radius * sin(roll) + 7. * n + 12. * cos(phaseA + 1.64 * u);
    } else if (style == 4) {
        float axis = 4.37 * u + .79 * v + phase + .25 * now;
        float radius = 29. + 14. * fan.x + 13. * front;
        vec2 turn = radius * vec2(sin(axis), cos(axis));
        x = .281 * width * u + turn.x + 9. * n;
        y = turn.y + 18. * n + 13. * r;
        z = (53. + 13. * sin(phaseA)) * u + 17. * fan.x + 12. * shear + 6. * r;
    } else {
        float hollow = sin(.158 * signal + phase + .961 * v);
        float face = cos(phaseA * .793 - 1.8 * u - .71 * v);
        float roll = 1.22 * sin(.179 * now + phase - 2.41 * u);
        vec2 fold = rotate2(vec2(39. * v + 22. * face, 10. * n + 17. * hollow), roll);
        x = width * (.86 * u + .125 * n) + fold.x * .49;
        y = 36. * n + 17. * front + 14. * r;
        z = fold.y + 22. * shear + 12. * sin(bend) + 6.2 * r;
    }
    float edge = pow(max(0., abs(r) - .661), 2.);
    float wave = sin(.455 * now - 3.99 * lane + phase);
    float scatter = .32 + .31 * abs(r) + edge * 7.3;
    x += 5.81 * wave + 7.41 * scatter * (h.z - .5) - 253. * edge;
    y += 2.79 * wave + 26.4 * scatter * (h.y - .5);
    z += 1.72 * wave + (8.41 * scatter + 123. * edge) * (h.x - .5);
    vec2 bank = rotate2(vec2(x, z * uShape.w), tilt * .45);
    return vec3(bank.x, y, bank.y * mix(crowd, .963, .216) + 14. * (pulse - peel));
}
