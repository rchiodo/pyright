# b57-vararg-reassign-imageset: Call-site return inference binds *args to the argument type; reassigning the vararg from itself now yields Expr instead of Unknown (SymPy ImageSet)

- Records: P2928, P2929, P2930, P2931, P2932, P2933, P3033, P3034, P3035, P3036, P3037, P3038, P3039, P3040, P3041, P3042, P3043, P3044, P3045, P3046, P3047, P3048, P3049, P3050, P3051, P3052, P3053, P3054, P3055, P3056, P3057, P3058, P3059, P3060, P3061, P3062, P3063, P3064, P3065, P3066, P3067, P3068, P3069, P3070, P3071, P3072, P3073, P3074, P3075, P3076, P3077, P3078, P3079, P3080, P3081, P3082, P3083, P3084, P3085, P3086, P3087, P3088, P3089, P3090, P3091, P3092, P3093, P3094, P3095, P3096, P3097, P3098, P3099, P3185, P3186, P3187, P3188, P3189, P3190, P3191, P3192, P3193, P3194, P3195, P3196, P3197, P3198, P3199, P3200, P3201, P3202, P3203, P3204, P3205, P3206, P3207, P3208, P3209, P3210, P3211, P3212, P3213, P3214, P3215, P3216, P3217, P3218, P3219, P3220, P3221, P3222, P3223, P3224, P3225, P3226, P3227, P3228, P3229, P3230, P3231, P3232, P3233, P3234, P3235, P3236, P3237, P3238, P3239, P3240, P3241, P3242, P3243, P3244, P3245, P3246, P3247, P3248, P3249, P3250, P3251, P3252, P3253, P3254, P3255, P3256, P3257, P3258, P3259, P3260, P3261, P3262, P3263, P3264, P3265, P3266, P3267, P3268, P3269, P3270, P3271, P3272, P3273, P3274, P3275, P3276, P3277, P3278, P3279, P3280, P3281, P3282, P3283, P3284, P3285, P3286, P3287, P3288, P3289, P3290, P3291, P3292, P3293, P3294, P3295, P3296, P3297, P3298, P3299, P3300, P3301, P3302, P3303, P3304, P3305, P3306, P3307, P3308, P3309, P3310, P3311, P3312, P3313, P3314, P3315, P3316, P3317, P3318, P3319, P3320, P3321, P3322, P3323, P3324, P3325, P3326, P3327, P3328, P3329, P3330, P3331, P3332, P3333, P3334, P3335, P3336, P3337, P3338, P3339, P3340, P3341, P3342, P3343, P3344, P3345, P3346, P3347, P3348, P3349, P3350, P3351, P3352, P3353, P3354, P3355, P3356, P3357, P3358, P3411, P3412, P3413, P3414
- Responsible commit: b57fefae2 (#11953)
- Rule(s): 
- Status: verified

## Notes

Mimics SymPy ImageSet.__new__ (sets = [_sympify(s) for s in sets]; return sets[0]). Root cause is a pre-existing defect: call-site return inference binds a *args parameter to the single argument's type instead of tuple[...]; b57fefae2 newly exposes it. reveal_type is for static use only. Also verified on bd343ad2a (old) and b57fefae2 (new).

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:34:13 - information: Type of "value" is "ImageSet"
```

## Output on main 2981f9f1ce

```
main.py:34:13 - information: Type of "value" is "Expr | ImageSet"
main.py:35:7 - error: Argument of type "Expr | ImageSet" cannot be assigned to parameter "args" of type "Set" in function "Union"
  Type "Expr | ImageSet" is not assignable to type "Set"
    "Expr" is not assignable to "Set" (reportArgumentType)
```
