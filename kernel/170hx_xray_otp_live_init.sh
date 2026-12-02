#!/bin/sh
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
# Minimal initramfs harness for the hardware-inert live ioctl probe.

set -eu

export PATH=/bin:/sbin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev

finish()
{
	status="$1"
	sync
	if [ "$status" -eq 0 ]; then
		echo XRAY_OTP_LIVE_IOCTL_PASS
	else
		echo "XRAY_OTP_LIVE_IOCTL_FAIL status=$status"
	fi
	poweroff -f
	exit "$status"
}

trap 'finish 1' HUP INT TERM

if ! insmod /lib/modules/xray/170hx_xray_otp_contract.ko; then
	dmesg
	finish 1
fi
attempt=0
while [ ! -c /dev/170hx_xray_otp_contract ]; do
	attempt=$((attempt + 1))
	if [ "$attempt" -gt 50 ]; then
		echo "contract misc device did not appear"
		finish 1
	fi
	sleep 0.1
done

capsule_sha256="$(sed -n '1p' /artifacts/capsule.sha256)"
signatures_sha256="$(sed -n '1p' /artifacts/signatures.sha256)"
if /bin/170hx_xray_otp_live_ioctl_test \
	/dev/170hx_xray_otp_contract \
	/artifacts/capsule.xrayotp "$capsule_sha256" \
	/artifacts/signatures.opaque "$signatures_sha256"; then
	if rmmod 170hx_xray_otp_contract; then
		finish 0
	fi
	echo "contract module could not be unloaded"
fi

dmesg
finish 1
