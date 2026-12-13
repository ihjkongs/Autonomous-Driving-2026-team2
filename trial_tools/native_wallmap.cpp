// Exact-operation WallMap array kernels. No search, filter or controller logic.
// Build without fast-math and with contraction disabled: NumPy's float32
// multiply, subtract and add are distinct rounded operations.
#include <cmath>
#include <cstdint>
#include <cstddef>

extern "C" int wallmap_kernel_abi() { return 1; }

static inline int clip_index(float value, int limit) {
    const float rounded = std::nearbyintf(value); // ties to even, default fenv
    if (rounded <= 0.f) return 0;
    if (rounded >= static_cast<float>(limit - 1)) return limit - 1;
    return static_cast<int>(rounded);
}

extern "C" int wallmap_gather(
    const float* likelihood, int height, int width,
    const float* cosine, const float* sine, const float* ox, const float* oy,
    const float* px, const float* py, std::size_t poses, std::size_t points,
    float* out) {
    if (height < 2 || width < 2) return 1;
    for (std::size_t i = 0; i < poses; ++i) {
        const float c = cosine[i], s = sine[i];
        for (std::size_t j = 0; j < points; ++j) {
            const float xx = (c * px[j] - s * py[j]) + ox[i];
            const float yy = (s * px[j] + c * py[j]) + oy[i];
            if (std::isnan(xx) || std::isnan(yy)) return 2;
            const int ix = clip_index(xx, width), iy = clip_index(yy, height);
            out[i * points + j] = likelihood[static_cast<std::size_t>(iy) * width + ix];
        }
    }
    return 0;
}

static inline double clip_double(double x, double lower, double upper) {
    return x < lower ? lower : (x > upper ? upper : x);
}

extern "C" int wallmap_lookup(
    const float* distance_gradient, int height, int width,
    double origin_x, double origin_y, double resolution,
    const double* wx, const double* wy, std::size_t n, float* out) {
    if (height < 2 || width < 2 || resolution <= 0.) return 1;
    for (std::size_t j = 0; j < n; ++j) {
        const double fx = (wx[j] - origin_x) / resolution - .5;
        const double fy = (wy[j] - origin_y) / resolution - .5;
        if (std::isnan(fx) || std::isnan(fy)) return 2;
        const int ix = static_cast<int>(clip_double(std::floor(fx), 0., width - 2.));
        const int iy = static_cast<int>(clip_double(std::floor(fy), 0., height - 2.));
        const float ax = static_cast<float>(clip_double(fx - ix, 0., 1.));
        const float ay = static_cast<float>(clip_double(fy - iy, 0., 1.));
        const float bx = 1.f - ax, by = 1.f - ay;
        const std::size_t k = (static_cast<std::size_t>(iy) * width + ix) * 3;
        for (int q = 0; q < 3; ++q) {
            const float top = distance_gradient[k + q] * bx + distance_gradient[k + 3 + q] * ax;
            const float bottom = distance_gradient[k + width * 3 + q] * bx + distance_gradient[k + (width + 1) * 3 + q] * ax;
            out[j * 3 + q] = top * by + bottom * ay;
        }
    }
    return 0;
}
