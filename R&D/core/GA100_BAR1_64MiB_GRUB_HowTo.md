# Set NVIDIA GA100 BAR1 to 64 MiB at boot with GRUB

Use this workaround when Linux detects an A100 80GB PCIe GPU but cannot allocate its large BAR1, often when several GPUs share a host with limited PCIe MMIO space. Typical signs are a kernel message about insufficient space for BAR 1, a disabled or unassigned `Region 1` in `lspci`, or an NVIDIA message reporting BAR1 as 0 MB. GRUB sets the card's requested BAR1 size before Linux allocates PCI resources. BAR1 is the PCIe window into framebuffer memory. Check the window size and onboard memory separately after boot.

The commands below use standard PCIe ECAM and the physical Resizable BAR layout verified on GA100 cards enumerating as `10de:20b5`. Verify the layout and 64 MiB support on each card before writing. Have a local or remote console that can reach the GRUB menu, and keep your normal boot entry available.

## 1. Identify the GPU, ReBAR registers, and ECAM base

Run the following commands from Linux.

```bash
lspci -Dnn -d 10de:20b5
sudo lspci -Dvv -d 10de:20b5
sudo dmesg | grep -Ei 'MMCONFIG|ECAM|MCFG|BAR 1:'
```

Record the following values for each GPU.

| Value | Where to find it |
| --- | --- |
| PCI address | The full `domain:bus:device.function` at the start of the `lspci` line |
| ECAM base | The firmware MCFG base for that PCI segment and bus range. On x86 it is often printed as `(base 0x…)` in the MMCONFIG boot log. If the log is unclear, decode the ACPI MCFG table and use its Base Address field. |
| Physical ReBAR offset | The offset in brackets on the `Physical Resizable BAR` or `Resizable BAR` capability line. Use the physical function's BAR entries. |
| 64 MiB support | The `supported:` list for **BAR 1** must include `64MB`. |

For the verified layout, the capability starts at `0xbb0`, and the BAR0, BAR1, and BAR3 control registers are at `0xbb8`, `0xbc0`, and `0xbc8`. If the capability is at a different offset, its first control register is at capability start + `0x08`, and subsequent controls are spaced `0x08` apart. The first control's bits 7:5 give the number of entries. Find the entry whose low three bits equal `1` and verify that Linux lists 64 MiB support for BAR1. The resized field in the verified layout is bits 12:8. As a Linux-side read-only check, `sudo setpci -s YOUR_BDF bc0.L` reads the control when its confirmed offset is `0xbc0`.

## 2. Calculate the GRUB addresses

With a raw MCFG base, standard ECAM uses `base + (bus << 20) + (device << 15) + (function << 12)`. The firmware base is relative to bus 0, including when the advertised bus range begins later. Use the MCFG entry covering the GPU's segment and bus. The domain selects the MCFG entry.

This Bash example uses a hypothetical `0000:41:02.0` GPU. Replace all input values with the ones you verified.

```bash
mcfg_base=0xd0000000
pci_bus=0x41
pci_device=0x02
pci_function=0x0
rebar_offset=0xbb0
bar1_control=0xbc0

gpu_cfg=$((mcfg_base + (pci_bus << 20) + (pci_device << 15) + (pci_function << 12)))
printf 'PCI ID:     0x%x\nPCI Command: 0x%x\nReBAR header: 0x%x\nBAR1 control: 0x%x\n' \
  "$gpu_cfg" "$((gpu_cfg + 4))" "$((gpu_cfg + rebar_offset))" "$((gpu_cfg + bar1_control))"
```

## 3. Test one boot from the GRUB console

At the GRUB menu, press **c**. Use the addresses you calculated. The commands below use the example addresses. Read the registers first.

```text
insmod memrw
read_dword 0xd4110000
read_word  0xd4110004
read_dword 0xd4110bb0
read_dword 0xd4110bc0
```

The PCI ID must read `0x20b510de` for `10de:20b5`. The ReBAR header's low 16 bits must be `0x0015`, and the BAR1 control's low three bits must be `1`. Compare its value with your Linux read and the layout you verified. If an address or register does not match, stop before writing. If GRUB blocks the memory commands under lockdown, this method requires a boot environment that permits them.

Once those checks pass, clear the PCI Command Memory Space Enable bit and use a masked write to set the BAR1 size field to `6`, the encoding for 64 MiB.

```text
write_word  0xd4110004 0x0000 0x0002
read_word   0xd4110004
write_dword 0xd4110bc0 0x00000600 0x00001f00
read_dword  0xd4110bc0
```

After the first write, check that bit 1 of PCI Command is clear before proceeding. The BAR1 readback should have `value & 0x1f00` equal to `0x0600`, with the other bits matching the original value. For example, `0x1101` became `0x0601` on the verified cards. For several GPUs, repeat the reads and writes per card using its own addresses. Leave allocation and device initialization to Linux.

Press **Esc** to return to the menu and boot your regular entry. If the kernel still reports insufficient bridge resources, try adding `pci=realloc=on` to the kernel line for that boot with **e**, then press **Ctrl+X**. On x86 hosts where the ACPI bridge windows are the problem, `pci=realloc=on,nocrs` is another test. The original HiveOS installation used that combination. `nocrs` ignores ACPI PCI host bridge windows, so treat it as a host-specific workaround.

## 4. Verify after Linux starts

```bash
sudo lspci -Dvv -d 10de:20b5 | grep -E '^[0-9a-f]{4}:|Region 1:'
nvidia-smi --query-gpu=pci.bus_id,memory.total --format=csv
```

Each target GPU should have a real address on its `Region 1` line with `[size=64M]`. Match each device by PCI address in `nvidia-smi` and confirm it still reports the expected onboard memory. The original system reported `81920 MiB` per card. Run your usual workload before making the entry the default, especially if it relies on GPU peer-to-peer access.

## 5. Make it persistent

On Ubuntu and HiveOS installations whose generated `grub.cfg` loads `custom.cfg`, add a separate test entry in `/boot/grub/custom.cfg`. Copy your existing working `menuentry`, give the copy a new title and ID, and retain the original kernel, initrd, root and boot arguments. Put `insmod memrw` and the per-card writes before the kernel-loading command. For an unattended entry, guard each write with the same PCI ID, ReBAR header and BAR1 index checks and check the readback before booting. Recheck addresses after moving cards, changing firmware settings, or making other changes that can renumber PCI devices.

On systems that provide it, run `sudo grub-script-check /boot/grub/custom.cfg` before rebooting. Boot the new entry manually and repeat the Linux checks. If your installation uses `GRUB_DEFAULT=saved`, run `sudo grub-set-default YOUR_NEW_ENTRY_ID` after a successful test. If the test fails, power-cycle and select the original entry. When a kernel update changes the installed paths, refresh any custom entry that names the old kernel explicitly.

The reference boot notes confirm two cards with assigned 64 MiB BAR1 windows and full HBM. A separate three-card boot confirmed detection and full HBM. The example above uses different PCI addresses and has not been run on a second host.

## References

- [GNU GRUB manual — memory read and write commands](https://www.gnu.org/software/grub/manual/grub/grub.html)
- [Linux kernel documentation — ACPI host bridges and ECAM](https://kernel.org/doc/html/v5.12/PCI/acpi-info.html)
- [Linux kernel documentation — PCI boot parameters](https://docs.kernel.org/admin-guide/kernel-parameters.html)
- [NVIDIA System Management Interface — BAR1 memory usage](https://docs.nvidia.com/deploy/nvidia-smi/index.html)
