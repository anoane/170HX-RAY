# Exact-current helper static-analysis logs

These logs were produced on `ai-ws` against the exact v3.6.1 helper source
SHA-256 `c7e43f4f5ee445089ee405eeea7dff40c700a28fecea44c35bc29554997a4690`
and Linux headers for `6.12.116+deb13-amd64`.

The matrix comprises GCC `W=1 KCFLAGS=-Werror`, sparse `C=2` with endian
checking and warnings fatal, Clang/LLVM `W=1 KCFLAGS=-Werror`, GCC
`KCFLAGS='-Werror -fanalyzer'`, and the native LP64 ABI/ioctl oracle. Every
command passed. These are compiler/static results; they are not KASAN, KCSAN,
lockdep, electrical-fault, or OTP evidence. No module was loaded for this
rerun and no GPU MMIO was performed.
