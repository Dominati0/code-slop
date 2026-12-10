"""What the common standard C headers declare, for CS025 unused-include.

Each set lists the functions, types, macros and constants a header makes visible under C17, plus the common
POSIX additions (`fileno`, `strdup`, `clock_gettime`, `M_PI`, …) so that code using them never sees its
header reported. A name several headers provide (`NULL`, `size_t`) is listed under each of them. Headers that
are not listed here are never reported.
"""

from __future__ import annotations


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


def _math() -> frozenset[str]:
    base = """acos asin atan atan2 cos sin tan acosh asinh atanh cosh sinh tanh exp exp2 expm1 frexp ilogb ldexp
    log log10 log1p log2 logb modf scalbn scalbln cbrt fabs hypot pow sqrt erf erfc lgamma tgamma ceil floor
    nearbyint rint lrint llrint round lround llround trunc fmod remainder remquo copysign nan nextafter
    nexttoward fdim fmax fmin fma"""
    names = set(base.split())
    names |= {n + "f" for n in base.split()} | {n + "l" for n in base.split()}
    names |= _words("""float_t double_t HUGE_VAL HUGE_VALF HUGE_VALL INFINITY NAN FP_INFINITE FP_NAN FP_NORMAL
    FP_SUBNORMAL FP_ZERO FP_FAST_FMA FP_ILOGB0 FP_ILOGBNAN MATH_ERRNO MATH_ERREXCEPT math_errhandling fpclassify
    isfinite isinf isnan isnormal signbit isgreater isgreaterequal isless islessequal islessgreater isunordered
    M_E M_LOG2E M_LOG10E M_LN2 M_LN10 M_PI M_PI_2 M_PI_4 M_1_PI M_2_PI M_2_SQRTPI M_SQRT2 M_SQRT1_2""")
    return frozenset(names)


SYMBOLS: dict[str, frozenset[str]] = {
    "assert.h": _words("assert static_assert NDEBUG"),
    "ctype.h": _words("isalnum isalpha isblank iscntrl isdigit isgraph islower isprint ispunct isspace isupper "
                      "isxdigit tolower toupper isascii toascii"),
    "errno.h": _words("errno EDOM EILSEQ ERANGE EINVAL ENOMEM ENOENT EEXIST EACCES EAGAIN EINTR EBADF EIO EPERM "
                      "EPIPE ENOSPC EBUSY ETIMEDOUT EWOULDBLOCK ENOTDIR EISDIR ENOSYS errno_t"),
    "float.h": _words("FLT_RADIX FLT_MANT_DIG DBL_MANT_DIG LDBL_MANT_DIG FLT_DIG DBL_DIG LDBL_DIG FLT_MIN_EXP "
                      "DBL_MIN_EXP FLT_MAX_EXP DBL_MAX_EXP FLT_MAX DBL_MAX LDBL_MAX FLT_MIN DBL_MIN LDBL_MIN "
                      "FLT_EPSILON DBL_EPSILON LDBL_EPSILON FLT_EVAL_METHOD DECIMAL_DIG FLT_TRUE_MIN "
                      "DBL_TRUE_MIN FLT_ROUNDS"),
    "limits.h": _words("CHAR_BIT SCHAR_MIN SCHAR_MAX UCHAR_MAX CHAR_MIN CHAR_MAX MB_LEN_MAX SHRT_MIN SHRT_MAX "
                       "USHRT_MAX INT_MIN INT_MAX UINT_MAX LONG_MIN LONG_MAX ULONG_MAX LLONG_MIN LLONG_MAX "
                       "ULLONG_MAX PATH_MAX SSIZE_MAX"),
    "math.h": _math(),
    "stdbool.h": _words("bool true false __bool_true_false_are_defined"),
    "stddef.h": _words("size_t ptrdiff_t NULL offsetof max_align_t wchar_t"),
    "stdint.h": _words("int8_t int16_t int32_t int64_t uint8_t uint16_t uint32_t uint64_t int_least8_t "
                       "int_least16_t int_least32_t int_least64_t uint_least8_t uint_least16_t uint_least32_t "
                       "uint_least64_t int_fast8_t int_fast16_t int_fast32_t int_fast64_t uint_fast8_t "
                       "uint_fast16_t uint_fast32_t uint_fast64_t intptr_t uintptr_t intmax_t uintmax_t "
                       "INT8_MIN INT16_MIN INT32_MIN INT64_MIN INT8_MAX INT16_MAX INT32_MAX INT64_MAX UINT8_MAX "
                       "UINT16_MAX UINT32_MAX UINT64_MAX INTPTR_MIN INTPTR_MAX UINTPTR_MAX INTMAX_MIN INTMAX_MAX "
                       "UINTMAX_MAX PTRDIFF_MIN PTRDIFF_MAX SIZE_MAX SIG_ATOMIC_MIN SIG_ATOMIC_MAX WCHAR_MIN "
                       "WCHAR_MAX WINT_MIN WINT_MAX INT8_C INT16_C INT32_C INT64_C UINT8_C UINT16_C UINT32_C "
                       "UINT64_C INTMAX_C UINTMAX_C"),
    "stdio.h": _words("FILE fpos_t size_t NULL EOF BUFSIZ FILENAME_MAX FOPEN_MAX L_tmpnam TMP_MAX SEEK_CUR "
                      "SEEK_END SEEK_SET _IOFBF _IOLBF _IONBF stdin stdout stderr remove rename tmpfile tmpnam "
                      "fclose fflush fopen freopen setbuf setvbuf fprintf fscanf printf scanf snprintf sprintf "
                      "sscanf vfprintf vfscanf vprintf vscanf vsnprintf vsprintf vsscanf fgetc fgets fputc fputs "
                      "getc getchar gets putc putchar puts ungetc fread fwrite fgetpos fseek fsetpos ftell "
                      "rewind clearerr feof ferror perror fileno fdopen popen pclose getline getdelim dprintf "
                      "fseeko ftello flockfile funlockfile getc_unlocked putc_unlocked asprintf vasprintf "
                      "ssize_t off_t va_list"),
    "stdlib.h": _words("size_t wchar_t div_t ldiv_t lldiv_t NULL EXIT_FAILURE EXIT_SUCCESS RAND_MAX MB_CUR_MAX "
                       "atof atoi atol atoll strtod strtof strtold strtol strtoll strtoul strtoull rand srand "
                       "aligned_alloc calloc free malloc realloc abort atexit at_quick_exit exit _Exit getenv "
                       "quick_exit system bsearch qsort abs labs llabs div ldiv lldiv mblen mbtowc wctomb "
                       "mbstowcs wcstombs setenv unsetenv putenv mkstemp mkdtemp realpath posix_memalign random "
                       "srandom drand48 erand48 lrand48 srand48 reallocarray arc4random"),
    "string.h": _words("size_t NULL memcpy memmove strcpy strncpy strcat strncat memcmp strcmp strcoll strncmp "
                       "strxfrm memchr strchr strcspn strpbrk strrchr strspn strstr strtok memset strerror "
                       "strlen strdup strndup strnlen strtok_r strerror_r memccpy stpcpy stpncpy strsignal "
                       "strcasestr memmem strlcpy strlcat explicit_bzero memset_s"),
    "time.h": _words("NULL CLOCKS_PER_SEC size_t clock_t time_t tm timespec clock difftime mktime time "
                     "timespec_get asctime ctime gmtime localtime strftime TIME_UTC asctime_r ctime_r gmtime_r "
                     "localtime_r strptime nanosleep clock_gettime clock_settime clock_getres clockid_t "
                     "CLOCK_REALTIME CLOCK_MONOTONIC CLOCK_PROCESS_CPUTIME_ID CLOCK_THREAD_CPUTIME_ID tzset "
                     "timezone daylight tzname timegm"),
}

#: The header a name shared by several headers belongs to. A header is never called unneeded for using one of
#: its own names, even when another included header also provides it ("include what you use").
CANONICAL: dict[str, str] = {
    "NULL": "stddef.h", "size_t": "stddef.h", "wchar_t": "stddef.h",
    "bool": "stdbool.h", "true": "stdbool.h", "false": "stdbool.h",
    "abs": "stdlib.h", "labs": "stdlib.h", "llabs": "stdlib.h",
}
