<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100DMP/GA100PLN parser adversarial pass — 2026-12-10

This pass tests the read-only parser against independently built synthetic
framed artifacts. It does **not** substitute for the correction author's
original GA100DMP/GA100PLN bytes and public key, which remain unavailable in
the retained corpus. No original-producer compatibility or physical fuse
effect is promoted by these tests.

## Reproduced defects and boundaries

1. `reemit_unmodified_artifact()` formerly parsed a mutable caller buffer and
   copied it only after validation. A caller could change that buffer between
   those steps, invalidating a claimed byte-identical `B0` result. Every
   public parser entry now snapshots bytes-like input before validation; the
   re-emitter returns the same captured bytes. An adversarial test mutates
   the original buffer during validation and verifies unchanged output and
   digest. This protects changes **after** the snapshot, not an external
   writer racing the copy itself.
2. The DMP BDF grammar previously accepted PCI slot `0x20` through `0xff`.
   A PCI device/function number allocates five bits to slot and three to
   function, as expressed in the [Linux PCI_DEVFN/PCI_SLOT definitions](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/pci.h).
   Fully rehashed synthetic DMP cards at slots `0x20` and `0xff` now fail.
3. Masked `COND` conflict checking is now linear in the number of entries at
   each address. The previous pairwise loop became quadratic for many
   same-address conditions. A separate pairwise reference model agrees on
   250 deterministic mixed-address/mask cases; duplicate counts, the original
   order, and expected bits outside each mask remain in the report.
4. A synthetic GA100PLN container with unverified signature bytes, an
   IFF-bit row at 487, and ordered
   additions at rows 500 and 511 replays and hashes without a fixed `487`
   endpoint assumption. Both later steps remain labeled `ff-or-iff`; this is
   **format replay only**, not a claim that either row is allocatable or
   burnable. A fully rehashed row-512 step is refused.
5. Parsed JSON is explicitly a `P` projection. The new
   `summary_projection.omitted_original_payloads` reports raw payloads that
   cannot be rebuilt from it, including DMP's 256-byte `PCIC`, long opaque
   extensions and the PLN's 64-byte signature. Only retained original bytes
   support byte-identical `B0` re-emission.
6. A second review reproduced a silent summary-key collision: unknown DMP
   tags `58 54 52 20` (`XTR `) and `58 54 52 09` (`XTR\t`) both became
   `XTR` after whitespace stripping. The one-byte short-payload case retained
   only the last value, and the long-payload case gave ambiguous omission
   paths. Exact known tags now keep their familiar names; every unknown tag
   uses `tag:<eight hex digits>`. Each unknown section and omitted payload
   also carries the raw tag hex. Fully rehashed synthetic short and long
   variants, including an unknown `BDF\t` beside the real `BDF ` section,
   retain distinct values and byte-identical `B0` output.

The focused command
`python3 -B -m unittest tests.test_ga100_binary_boundaries tests.test_ga100_binary_adversarial tests.test_ga100_artifacts -q`
passed **36 tests**. Ruff's E4/E7/E9/F checks and Pylint errors-only passed.
No GPU was accessed. The original signed artifact/key pair, original-producer
acceptance, unmodeled extensions, target correctness, and all execution
eligibility remain open.
