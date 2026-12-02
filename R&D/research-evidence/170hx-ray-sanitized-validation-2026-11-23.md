# 170HX-RAY 3.3.0 sanitized-edition validation

Validation date: 2026-11-23 (Europe/Rome)

## Result

The research and shareable editions retain the same version, helper ABI, generated
register semantics, decoders, certification/safety gates, six-level capability
model, planner refusal behavior and kernel helper. The shareable edition is not
byte-identical because non-public provenance strings are generalized, workspace-
specific automatic header discovery is disabled, and its README/credits are
standalone.

This is a source/parity record, not a hardware safety certificate or authorization
to use a volatile/OTP write path.

## Pinned identities

| Item | SHA-256 | Result |
|---|---|---|
| Research Python | `9631ecb7b2944f2acc0e0dc4d292dfbc1619bdd54547e4185955cc1c5faedf56` | RAY 3.3.0 |
| Shareable Python | `9c0ed7f62f4392feac59063678a306585ed43dcc362ad31b9e5cf03b1c49e5b6` | RAY 3.3.0 |
| Kernel helper, both | `003513e974c961aebfe27639a280bc1aba2aae74f2fd161c2591878b0833f4c0` | byte-identical, helper 3.3.0 / ABI 5 |
| UAPI, both | `c775501b461b1aa091d0b830c3c2150c9681fc3f231d591d790fcda6e040e339` | byte-identical |
| Makefile, both | `e85a7d5585b25d4d2d3d4fb1696872d2cde02a8bb7b424ff3c22dc4abbac9c81` | byte-identical |
| Research credits | `002301fa6f40c7e99c125e4e5fe713a1bd57a23af05adf43fc3b8e51c63d3956` | detailed source-qualified edition |
| Shareable credits | `28babc5ed5925558af0f16cbf73a610482481974c21a79d5f9e458dcaa0744da` | standalone generalized edition |
| Research release manifest | `5796195f8cabee611d80bec6bc49be732da461294b835af893c92e7de4eb00c0` | current |
| Shareable release manifest | `9d5c76756ef10cb3b22b53f5b70944cfb2ad40bd97ad1705b74e3acb215b39e1` | current |

## Intended differences

The reviewed functional differences are limited to:

1. generic GA100 implementation-evidence labels in place of non-public project,
   path, filename and class identifiers;
2. no workspace-specific default header probing; callers can still pass an
   independently obtained compatible definition with `--header`;
3. generalized human-readable provenance/help strings; and
4. standalone README/credits/release documentation without parent-tree links.

No register address, access effect, mask, decoder, controller transaction,
certification predicate, topology formula, goal, planning model, conversion gate,
confirmation gate or write refusal intentionally differs. Normalized AST and
operational constant/register-semantic comparisons pass after removing the declared
provenance/default-discovery deltas.

## Validation performed

Both exact Python sources passed:

- `py_compile` under Python 3.14 and 3.15;
- complete built-in self-test: `PASS`, 25 checks under both runtimes;
- Python 3.9 grammar parsing via `ast.parse(feature_version=(3,9))`;
- exact Python/kernel registry audit: `PASS`, 1,066 unique safe-read offsets on each
  side, no duplicate or one-sided addresses;
- 1,091 primary registry addresses, of which 25 I1500 `DATA` ports are stateful and
  excluded;
- generated manifest integrity: 771 names at 770 primary addresses, profiles
  `209/250/874/322/442/1066`;
- conversion/import/export regressions, current/legacy Danylo recognition, explicit
  loss reports and unsafe-projection refusal;
- normal/sanitized operational AST/constants/register-semantics parity; and
- complete-tree forbidden-provenance scan.

The prohibited-reference scan is case-insensitive and includes the forbidden project
literal, internal tree/path/filename/class identifiers and generated caches. It found
zero matches after a final adversarial identifier sweep generalized the remaining
explanatory-only method/member labels. The shareable tree contains no `.pyc`,
`__pycache__` or compiled module.

## Live boundary

The exact research edition was compiled and loaded on `ai-ws` only for the final
bound-driver Level-2 survey. Module SHA-256 was
`a6f721a30389a6fd8899ef1758a4e23ff3bb59114c64f120997106b842998982`.
The final capture SHA-256 is
`2d2b063f112faaff6c35527132df6bc0b61e72b18e340b73843a52075a826d65`:
four cards, 13,080 allowlisted reads, all coherent, zero direct writes/controller/OTP
commands. The module was removed and existing allocations remained.

The sanitized Python itself was not live-loaded. Because the kernel is byte-identical
and operational parity tests pass, the live result is strong implementation evidence
for the shareable logic, not a claim that its exact Python hash generated that
artifact.

## Limits

- A real Python 3.9 runtime was unavailable; 3.9 is a grammar/API claim only.
- Provenance generalization does not turn non-public evidence into a redistributable
  dependency or public specification.
- Offline parity does not establish electrical safety, an authoritative GA100 fuse
  descriptor or correctness of an irreversible plan.
- Both editions intentionally have no volatile or OTP execution backend.
