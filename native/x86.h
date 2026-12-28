/* MIT, ACA contributors. Restrict optional vector code to separate functions.
   The distribution as a whole must run without AVX or BMI2. */
#ifndef ACA_X86_H
#define ACA_X86_H
#if !defined(ACA_NO_SIMD)
#if defined(_M_X64) && defined(_MSC_VER) && !defined(_M_ARM64EC)
#define ACA_X86
#include <intrin.h>
#include <immintrin.h>
#define ACA_VECTOR_INLINE(targets) static __forceinline
#define ACA_VECTOR_FN(targets) static __declspec(noinline)
static inline int aca_avx2(int need_bits) {
    int regs[4];
    __cpuid(regs,0);
    if (regs[0]<7) return 0;
    __cpuidex(regs,1,0);
    /* OSXSAVE, AVX and OS support for both XMM and YMM. */
    if (!(regs[2]&(1<<27)) || !(regs[2]&(1<<28)) || (_xgetbv(0)&6)!=6) return 0;
    if (need_bits && !(regs[2]&(1<<23))) return 0;  /* POPCNT */
    __cpuidex(regs,7,0);
    return (regs[1]&(1<<5)) && (!need_bits || (regs[1]&(1<<8)));  /* AVX2, BMI2 */
}
#elif defined(__x86_64__) && (defined(__GNUC__) || defined(__clang__))
#define ACA_X86
#include <immintrin.h>
#define ACA_VECTOR_INLINE(targets) static inline __attribute__((always_inline,target(targets)))
#define ACA_VECTOR_FN(targets) static __attribute__((noinline,target(targets)))
static inline int aca_avx2(int need_bits) {
    return __builtin_cpu_supports("avx2") &&
        (!need_bits || (__builtin_cpu_supports("bmi2") && __builtin_cpu_supports("popcnt")));
}
#endif
#endif
#endif
