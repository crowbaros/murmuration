layout(local_size_x=64) in;
layout(std430, set=1, binding=0) readonly buffer Atlas { uint words[]; };
layout(std430, set=1, binding=1) buffer Census { vec4 paths[]; };
vec4 aSculpture;
vec4 aFirst;
vec4 aLast;
vec4 aWhale;
vec4 aFace;
vec3 aKey;
vec2 pairAt(uint offset) {
    uint word = words[offset];
    return vec2(int(word << 16u) >> 16, int(word) >> 16);
}
vec4 pointAt(uint offset) {
    return vec4(pairAt(offset), pairAt(offset+1u));
}
void loadInstance(uint index) {
    uint offset = index * 13u;
    aSculpture = pointAt(offset);
    aFirst = pointAt(offset+2u);
    aLast = pointAt(offset+4u);
    aWhale = pointAt(offset+6u);
    aFace = pointAt(offset+8u);
    aKey = uintBitsToFloat(uvec3(words[offset+10u],words[offset+11u],words[offset+12u]));
}
