// Parallel matte refinement and edge decontamination for Apple Silicon.
#include <dispatch/dispatch.h>
#include <math.h>
#include <stdint.h>

static inline float smooth(float x) {
    x = fmaxf(0, fminf(1, x));
    return x*x*(3-2*x);
}

void finish_mask(float *alpha, const float *old, size_t count, float keep, float change) {
    dispatch_apply(10, dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^(size_t stripe){
        size_t end = (stripe+1)*count/10;
        for (size_t j = stripe*count/10; j < end; ++j) {
            float a = smooth((alpha[j]-.12f)*(1.f/.76f));
            if (old && fabsf(a-old[j]) < change) a = a*(1-keep)+old[j]*keep;
            alpha[j] = a;
        }
    });
}

// Same edge unmixing as Mirage followed by the OpenCV blendLinear weights.
void composite_bgr(const uint8_t *fg, const float *alpha, const uint8_t *bg,
                   const float *behind, uint8_t *dst, size_t count) {
    dispatch_apply(12, dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^(size_t stripe){
        size_t end = (stripe+1)*count/12;
        for (size_t j = stripe*count/12; j < end; ++j) {
            float a = alpha[j];
            size_t p = j*3;
            if (a == 0.f || a == 1.f) {
                __builtin_memcpy(dst+p, (a == 0.f ? bg : fg)+p, 3);
                continue;
            }
            float edge = 0.f;
            if (a > .15f && a < .985f)
                edge = (1-a)/fmaxf(a,.3f)*smooth((a-.15f)*(1.f/.45f));
            for (size_t k = p; k < p+3; ++k) {
                float f = fg[k];
                if (edge) f = (uint8_t)fminf(255, fmaxf(0, f+edge*(f-behind[k])));
                dst[k] = (uint8_t)nearbyintf((a*f+(1-a)*bg[k])/1.00001f);
            }
        }
    });
}
