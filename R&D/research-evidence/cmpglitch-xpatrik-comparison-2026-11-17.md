# Original CMPGlitch ZIP provenance and publication-copy comparison

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)

## Executive disposition

The owner-supplied root `CMPGlitch.zip` is the byte-exact **original archive** whose size and
SHA-256 were recorded by the retained CMP Wiki publication note and archive page. It is not the
same ZIP as the hosted publication copy: the latter was deliberately normalized, redacted and
pruned for publication.

This establishes the identity of the supplied archive at 100% confidence. It does not
cryptographically authenticate its human author. Attribution to `@._.patrik`/xPatrik comes from
the retained publication record and linked Discord message; the ZIP has no signature, author
field or comment.

The restored content does not overturn the canonical no-go. The 24 files omitted from the hosted
copy are older research/source snapshots, a read-only probe with material metadata errors, and
vendor startup sources. The archive still does not contain the RP2040 firmware used for its
reported successful burns, an authoritative GA100 FF descriptor, a specimen-bound plan or a
fail-closed executor.

## 1. Artifact identities

| Property | Owner-supplied original | Retained hosted publication copy |
|---|---|---|
| Workspace path | `CMPGlitch.zip` | `research-evidence/CMPGlitch-20261115-cmpwiki.zip` |
| Size | 3,560,291 bytes | 3,462,656 bytes |
| SHA-256 | `e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5` | `2ab2e92effeca688acf59cfc04ae587cf3d01f16795d50fcbdbeade13e4a5e76` |
| ZIP entries | 462: 364 regular files + 98 explicit directories | 343 regular files |
| Creator metadata | Windows/FAT/PKWARE 6.3 | Unix-normalized publication packaging |
| Archive comment | none | none |
| Integrity test | all members pass | all members pass |

The original size/hash appear verbatim in:

- `research-sources/cmpglitch-archive/CMPWIKI_NOTE.txt`;
- `research-evidence/cmpglitch-archive-page.html`; and
- the hosted page's statement that the original was preserved.

The note identifies the source as `@._.patrik`, timestamped 2026-11-15 18:18:39 CST /
2026-11-16 00:18:39 UTC, and links a Discord message. That is a documented chain of attribution,
not a signed chain of custody.

## 2. Safety and comparison method

The audit was static. No enclosed script, kernel module, firmware source, BAR tool or hardware
operation was executed.

Checks performed:

1. calculated whole-archive SHA-256 and byte size;
2. ran ZIP integrity validation over every member;
3. rejected absolute names, `..` traversal, backslash-path tricks, symlink entries and encrypted
   members;
4. extracted each archive to a separate temporary directory;
5. inventoried every regular path and calculated per-file SHA-256 values;
6. compared common paths byte-for-byte;
7. decoded the four changed PNGs, compared dimensions/color mode and hashed decoded pixel bytes;
8. compared the restored source subsets to pinned/reachable upstream Git objects after CRLF/LF
   normalization; and
9. cross-checked material register claims against recovered GA100 headers.

The retained extracted publication tree at `research-sources/cmpglitch-archive/CMPGlitch/` is
byte-identical to the corresponding members of the hosted publication ZIP.

## 3. Complete archive delta

Regular-file population:

| Class | Count |
|---|---:|
| Original regular files | 364 |
| Publication regular files | 343 |
| Common paths | 340 |
| Common and byte-identical | 335 |
| Common but byte-different | 5 |
| Original-only | 24 |
| Publication-only | 3 |

### 3.1 Five changed common files

Four image files differ in encoded bytes but have identical dimensions, color type and decoded
pixel SHA-256. The publication operation removed ancillary metadata without changing the visible
image:

- `CMPGlitch/ga100vfi/hardware/p9/D1-assembly-orientation.png`
- `CMPGlitch/pico-ga100vfi/docs/images/campaign-telemetry.png`
- `CMPGlitch/pico-ga100vfi/docs/images/nvvdd-waveform.png`
- `CMPGlitch/tests.png`

The only changed text/structured file is:

- `CMPGlitch/snapshots/registers_20261113_153657.json`

The original already contained the all-zero placeholder
`GPU-00000000-0000-0000-0000-000000000000`; the publication copy replaces it with
`[redacted]00`. No real UUID is present in either archive.

### 3.2 Twenty-four original-only files

The following 16 paths are an older bundled `ga100-fuse-re` snapshot:

- `CMPGlitch/cmprir/ga100-fuse-re/FIELD-DATA-GEN2-AUG-SEP.md`
- `CMPGlitch/cmprir/ga100-fuse-re/FINDINGS.md`
- `CMPGlitch/cmprir/ga100-fuse-re/README.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/external-fuse-intel-analysis-sep23.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/external-fuse-intel-verbatim-sep23.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/fbp-append-80gb-path.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/fuse-bypass-intel2-poisoned-rir-analysis.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/fuse-bypass-intel2-poisoned-rir-verbatim.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/ga100-ff-decode-analyze.py`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/ga100-ff-decode-report.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/ga100-ff-instructions-both-skus.csv`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/ga100-fuse-dump-2026-10-02.json`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/rir-burn-readiness-gates.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/rir-dump-verification.md`
- `CMPGlitch/cmprir/ga100-fuse-re/artifacts/vram-sweep.md`
- `CMPGlitch/cmprir/ga100-fuse-re/tools/fuse_rir_dump.py`

Four paths form the bundled `gpcprobe` source:

- `CMPGlitch/cmprir/gpcprobe/Makefile`
- `CMPGlitch/cmprir/gpcprobe/README.md`
- `CMPGlitch/cmprir/gpcprobe/gpc_probe.py`
- `CMPGlitch/cmprir/gpcprobe/gpcprobe.c`

Four paths are ST startup/system source files:

- `CMPGlitch/ga100vfi/firmware/bootloader/src/startup_stm32g431xx.S`
- `CMPGlitch/ga100vfi/firmware/bootloader/src/system_stm32g4xx.c`
- `CMPGlitch/ga100vfi/firmware/src/startup_stm32g431xx.S`
- `CMPGlitch/ga100vfi/firmware/src/system_stm32g4xx.c`

The hosted note says these paths were intentionally omitted for redistribution/vendor-source
reasons. Their absence was not accidental extraction loss.

### 3.3 Three publication-only files

- `CMPGlitch/cmpunlocker-a100-minimal/LICENSE`
- `CMPWIKI_NOTE.txt`
- `CMPWIKI_MANIFEST.json`

The first is a GPL-2.0 copy added from the sibling project. The latter two record publication
provenance, changes, sizes and hashes. They are not original experiment data.

## 4. Restored source provenance

### 4.1 `ga100-fuse-re`

All 16 restored paths correspond to upstream commit
`7a101722bfd8ebe0672026362162ff9e1c5ae2d3` after line-ending normalization for 15 files. The only
content difference is a README link correction from `fbp-append-96gb-path.md` to the renamed
`fbp-append-80gb-path.md`.

This snapshot predates the separately audited current commit
`74dfb1666e35d87c9460c99c8d209330700a5aee`. It restores provenance and intermediate claims; it
does not supply newer or more trustworthy conclusions. The dedicated adversarial disposition in
`ga100-fuse-re-audit-2026-11-17.md` remains controlling.

### 4.2 `gpcprobe`

All four restored paths match upstream commit
`048c8f21d6c077f27066101a67a1e5ecb2da1df8` after CRLF normalization. The kernel module exposes
bounded 32-bit BAR0 reads through an ioctl and contains no BAR0 write operation. That narrow
read-only property is supported by source inspection.

It is not an authoritative register/field description. Direct GA100 headers disprove at least
five claims used by its README/frontend:

| Bundled claim | Direct GA100 evidence | Certainty |
|---|---|---:|
| `OPT_PCIE_LANE_DISABLE` at `0x820394` is a 16-lane bitmap | `private recovered source (location withheld)` defines data bits `[1:0]` | 99% that bundled width is wrong |
| `0x820580` is `OPT_DISABLE_GEN3_SPEED` | `:2314-2319` names it `OPT_PCIE_BOOT_GEN3_DISABLE`; `OPT_DISABLE_GEN3_SPEED` is `0x820250` at `:1396-1401` | 99% |
| `CTRL_OPT_PERLINK` at `0x820820` is three bits | `:4624-4627` defines `[11:0]` | 99% that bundled width is wrong |
| `CTRL_OPT_PCIE_LANE` at `0x82082c` is 16 bits | `:4677-4684` defines `[1:0]` | 99% that bundled width is wrong |
| `OPT_SPARE_FS` at `0x820398` is 16 bits | `:1762-1765` defines `[31:0]` | 99% that bundled width is wrong |

The module also reads a raw PCI BAR and `ioremap`s a fixed 16-MiB window while another driver may
own the device. “No BAR writes” does not make concurrent mapping, lifecycle or interpretation
automatically safe. Its claims that software-selected capacity proves physical die density or a
96-GiB installed ceiling are inference, not a direct HBM die-ID measurement. Treat its output as
one acquisition lead, then bind and decode raw values with the direct headers.

### 4.3 `ga100vfi` and vendor files

The original contains 157 `ga100vfi` regular files. After line-ending normalization, 155 match the
current pinned `b71e3990cc652a07cdbb5c6d1192e3e8116692d2` tree; two bootloader-test files differ in
test timing/control logic. The older pin `69220fcd…` named in the archive's `sources.md` is no
longer reachable from the current upstream history, so whether those differences are local changes
or simply reflect that unreachable pin cannot be determined. The four publication-omitted ST files
match the current tree after normalization.

These are source files, not the author's successful RP2040 burn firmware. `cmp_burn.md` explicitly
says that firmware is not part of the release and points to public projects only as starting
points. Most of the PWMVID hardware/firmware tree was already in the hosted copy; the original does
not newly reveal a complete executor.

## 5. Binary, ROM and executable disposition

The original archive contains source, scripts, text/data, KiCad files and images. Static extension
and file-type inventory found no compiled executable, `.bin`, `.rom`, `.elf`, `.uf2` or VBIOS
image. This agrees with the publication note. The restored ST files are startup/system source, not
a firmware binary.

This negative result is exact for this ZIP. It does not make firmware elsewhere in the workspace
irrelevant; those objects are covered by `ga100-binary-rom-audit.md` and remain subject to its
opaque/simulator/non-flash conclusions.

## 6. Material facts that do not change

The original preserves the same one-card report and the same limitations as the publication copy:

- documentation and scripts were LLM-generated and tested on one card;
- the author reports a successful 80-GiB/SM/PCIe sequence but not a universal plan;
- the first incomplete memory/compute set failed GSP until PES/ROP dependencies were added;
- ECC and real NVLink bring-up were not validated in this archive;
- the burn tool and derivation scripts lack the specimen binding, physical bounds, prefix safety,
  controller/electrical model and fail-closed checks required by the runbook; and
- the exact RP2040 burn firmware is absent.

The original is therefore better provenance, not better authorization.

## 7. Certainty ledger

| Proposition | Certainty | Reason |
|---|---:|---|
| Root `CMPGlitch.zip` is the original archive recorded by the publication copy | 100% | Exact size and SHA-256 match the retained note and page. |
| The original and hosted ZIP are byte-identical | 0% | Different whole hashes/sizes and a complete member delta. |
| The hosted copy's changes are fully accounted for | 100% for path/content delta | 340 common, 24 original-only and 3 publication-only paths reconcile both populations. |
| The four changed PNGs have different visible pixels | 0% | Decoded pixel hashes, dimensions and color modes match. |
| A real GPU UUID can be recovered from the original | 0% | It contains only an all-zero placeholder. |
| xPatrik human authorship is cryptographically proven | 0% | No signature or author-bearing archive metadata. |
| The retained publication record attributes it to xPatrik | 100% | Note/page and linked message attribution are explicit. |
| Restored `ga100-fuse-re` is newer than the audited current repository | 0% | It maps to an older commit. |
| Restored `gpcprobe` performs GPU BAR writes | 0% in reviewed source | Its ioctl path calls `readl`, not `writel`; operational mapping risk remains. |
| `gpcprobe` register metadata can be copied as authoritative | 0% | At least five field/address/width errors are directly disproven. |
| The original contains the successful RP2040 glitch/burn firmware | 0% | Its own report explicitly says it is absent. |
| The original closes the safe-permanent-write blockers | 0% | No authoritative bounds, card capture, complete executor/electrical proof or safe plan. |

## 8. Final decision

Preserve both ZIPs and name them precisely:

- root `CMPGlitch.zip`: original xPatrik-attributed bytes, attribution not signed;
- `CMPGlitch-20261115-cmpwiki.zip`: intentionally modified publication copy with a manifest and
  change note.

Use the original to reconstruct provenance and audit omitted source. Do not replace the hosted copy
silently, copy its one-card payloads, or infer that source completeness equals operational safety.
Nothing restored here changes the canonical **NO-GO for permanent programming** on the owner's
card before exact per-card captures, authoritative FF/IFF bounds, topology-safe planning and a
verified programming-enable/executor path exist.
