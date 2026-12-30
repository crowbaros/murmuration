#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>
using namespace std;
struct V {
  float x, y, z;
  V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
  V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
  V operator*(float f) const { return {x * f, y * f, z * f}; }
  float norm2() const { return x * x + y * y + z * z; }
  V limit(float bound) const {
    return norm2() > bound * bound ? (*this) * (bound / sqrtf(norm2())) : *this;
  }
};
constexpr int l = 128;
constexpr int len = l * l * l;
int key(int x, int y, int z) {
  return (x & 127) + l * ((y & 127) + l * (z & 127));
}
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  FILE *input = fopen(argv[1], "rb");
  int n, hz, m;
  if (!input || fread(&n, 4, 1, input) != 1 || fread(&hz, 4, 1, input) != 1 ||
      fread(&m, 4, 1, input) != 1)
    return 1;
  const int sub = 2;
  float dt = 1.f / (hz * sub);
  vector<V> targets(m * n), pos(n), vel(n), next(n), drive(n);
  vector<int> cells(len, -1), links(n);
  if (fread(targets.data(), sizeof(V), m * n, input) != size_t(m * n))
    return 1;
  fclose(input);
  FILE *out = fopen(argv[2], "wb");
  if (!out)
    return 1;
  for (int i = 0; i < n; i++) {
    pos[i] = targets[i];
    vel[i] = (targets[i + n] - pos[i]).limit(40.f / hz) * float(hz);
  }
  for (int f = 0; f < m; f++) {
    if (fwrite(pos.data(), sizeof(V), n, out) != size_t(n))
      return 1;
    if (f == m - 1)
      break;
    for (int s = 0; s < sub; ++s) {
      constexpr float bin = 3.25f;
      for (int i = 0; i < n; i++) {
        V a = pos[i];
        int k = key(floorf(a.x / bin), floorf(a.y / bin), floorf(a.z / bin));
        links[i] = cells[k];
        cells[k] = i;
      }
#pragma omp parallel for schedule(static)
      for (int i = 0; i < n; i++) {
        V a = pos[i], v = vel[i];
        int x = floorf(a.x / bin), y = floorf(a.y / bin), z = floorf(a.z / bin);
        V separate = {}, align = {}, centre = {};
        float weight = 0;
        for (int dz = -1; dz <= 1; ++dz)
          for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx) {
              for (int j = cells[key(x + dx, y + dy, z + dz)]; j >= 0;
                   j = links[j]) {
                if (j == i)
                  continue;
                V r = a - pos[j];
                float q = r.norm2();
                if (q > 10.5f)
                  continue;
                float w = (1.f - q / 10.5f);
                align = align + (vel[j] - v) * w;
                centre = centre - r * w;
                if (q < 2.25f) {
                  float d = sqrtf(q + .0001f);
                  separate = separate + r * ((1.5f - d) * 14.f / d);
                }
                weight += w;
              }
            }
        int k = i + n * f;
        V t0 = targets[k], t1 = targets[k + n],
          t2 = targets[min(f + 2, m - 1) * n + i];
        V guide = t0 + (t1 - t0) * (s / float(sub));
        V speed = (t1 - t0) * float(hz);
        V feed = (t2 - t1 - (t1 - t0)) * (hz * hz * .68f);
        V social = (align * (2.f / (2.4f + weight))).limit(9.f) +
                   centre * (.75f / (weight + 1)) + separate.limit(17.f);
        V desired = (speed + (guide - a) * 2.25f).limit(42.f);
        float len = sqrtf(desired.norm2() + 1.e-5f);
        if (len < 10.f)
          desired = desired * (10.f / len);
        V accel =
            ((desired - v) * 4.8f + feed.limit(23.f) + social).limit(31.f);
        drive[i] = drive[i] * .56f + accel * .44f;
        next[i] = (v + drive[i] * dt).limit(43.5f);
      }
      for (int i = 0; i < n; ++i) {
        V a = pos[i];
        cells[key(floorf(a.x / bin), floorf(a.y / bin), floorf(a.z / bin))] =
            -1;
        pos[i] = a + (vel[i] + next[i]) * (dt * .5f);
        vel[i] = next[i];
      }
    }
  }
  fclose(out);
}
