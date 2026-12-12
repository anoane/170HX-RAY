# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later

ifeq ($(XRAY_ONLY_OTP_CONTRACT),1)
obj-m := 170hx_xray_otp_contract.o
170hx_xray_otp_contract-y := 170hx_xray_otp.o 170hx_xray_otp_policy.o \
	170hx_xray_otp_model.o
else ifeq ($(XRAY_ONLY_OTP_KUNIT),1)
obj-m := 170hx_xray_otp_kunit_suite.o
170hx_xray_otp_kunit_suite-y := 170hx_xray_otp_kunit.o \
	170hx_xray_otp_policy.o 170hx_xray_otp_model.o \
	170hx_xray_otp_journal.o 170hx_xray_otp_durable_model.o
else
obj-m := 170hx_xray.o 170hx_xray_therm.o
endif
KDIR ?= /lib/modules/$(shell uname -r)/build
# The runtime-PM API signature is backported by distributions; inspect the
# headers used for this build instead of guessing from the kernel version.
ccflags-y += $(if $(shell grep -s -A 1 'pm_runtime_get_if_active' \
	$(srctree)/include/linux/pm_runtime.h | grep 'bool'), \
	-DXRAY_PM_ACTIVE_HAS_IGNORE)
HOSTCC ?= cc
UAPI_TEST := .170hx_xray_uapi_abi_test
OTP_UAPI_TEST := .170hx_xray_otp_uapi_abi_test
OTP_CAPSULE_ABI_TEST := .170hx_xray_otp_capsule_abi_probe
OTP_MODEL_TEST := .170hx_xray_otp_model_host_test
OTP_JOURNAL_TEST := .170hx_xray_otp_journal_host_test
OTP_DURABLE_MODEL_TEST := .170hx_xray_otp_durable_model_host_test
XRAY_CIB1_HOST_TEST := .170hx_xray_cib1_host_test
OTP_LIVE_IOCTL_TEST := .170hx_xray_otp_live_ioctl_test

.PHONY: all abi-test otp-abi-test otp-contract otp-kunit \
	otp-kunit-objects otp-kunit-module otp-model-test \
	otp-journal-test otp-journal-object otp-durable-model-test \
	cib1-parser-host cib1-parser-test cib1-parser-object \
	otp-live-ioctl-probe otp-live-ioctl-test clean

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

abi-test:
	$(HOSTCC) $(HOSTCFLAGS) -std=c11 -Wall -Wextra -Werror -I$(CURDIR) \
		170hx_xray_uapi_abi_test.c -o $(UAPI_TEST)
	./$(UAPI_TEST)
	$(RM) $(UAPI_TEST)

otp-abi-test:
	$(HOSTCC) $(HOSTCFLAGS) -std=c11 -Wall -Wextra -Werror -I$(CURDIR) \
		170hx_xray_otp_uapi_abi_test.c -o $(OTP_UAPI_TEST)
	./$(OTP_UAPI_TEST)
	$(HOSTCC) $(HOSTCFLAGS) -std=c11 -Wall -Wextra -Werror -I$(CURDIR) \
		170hx_xray_otp_capsule_abi_probe.c -o $(OTP_CAPSULE_ABI_TEST)
	./$(OTP_CAPSULE_ABI_TEST)
	$(RM) $(OTP_UAPI_TEST) $(OTP_CAPSULE_ABI_TEST)

otp-model-test:
	$(HOSTCC) $(HOSTCFLAGS) -DXRAY_OTP_HOST_TEST -std=c11 \
		-Wall -Wextra -Werror -I$(CURDIR) 170hx_xray_otp_model.c \
		170hx_xray_otp_model_host_test.c -o $(OTP_MODEL_TEST)
	./$(OTP_MODEL_TEST)
	$(RM) $(OTP_MODEL_TEST)

# Hardware-inert record/replay and host fsync/cut-point model. The production
# module does not link a journal sink and still cannot enter preflight/setup.
otp-journal-test:
	$(HOSTCC) $(HOSTCFLAGS) -DXRAY_OTP_HOST_TEST -std=c11 \
		-Wall -Wextra -Werror -pedantic -I$(CURDIR) \
		170hx_xray_otp_journal.c \
		170hx_xray_otp_journal_host_test.c -o $(OTP_JOURNAL_TEST)
	./$(OTP_JOURNAL_TEST)
	$(RM) $(OTP_JOURNAL_TEST)

# Paired journal/anchor callback model with injected write/readback cuts.
# No callback issues a device command and no production module links it.
otp-durable-model-test:
	$(HOSTCC) $(HOSTCFLAGS) -DXRAY_OTP_HOST_TEST -std=c11 \
		-Wall -Wextra -Werror -pedantic -I$(CURDIR) \
		170hx_xray_otp_journal.c 170hx_xray_otp_durable_model.c \
		170hx_xray_otp_durable_model_host_test.c \
		-o $(OTP_DURABLE_MODEL_TEST)
	./$(OTP_DURABLE_MODEL_TEST)
	$(RM) $(OTP_DURABLE_MODEL_TEST)

otp-journal-object:
	$(MAKE) -C $(KDIR) M=$(CURDIR) 170hx_xray_otp_journal.o

# XRAYCIB1 remains an unlinked, hardware-inert parser with five-kind independent
# storage-result digest parity. This build cannot touch PCI, load an OTP capsule,
# verify authorizations, or advance state.
cib1-parser-host:
	$(HOSTCC) $(HOSTCFLAGS) -DXRAY_CIB1_HOST_TEST -std=c11 \
		-Wall -Wextra -Werror -pedantic -I$(CURDIR) \
		$(shell pkg-config --cflags openssl) \
		170hx_xray_cib1.c 170hx_xray_cib1_host_test.c \
		-o $(XRAY_CIB1_HOST_TEST) $(shell pkg-config --libs openssl)

cib1-parser-test: cib1-parser-host
	cd .. && XRAY_CIB1_CHECKER=$(CURDIR)/$(XRAY_CIB1_HOST_TEST) \
		python3 -m unittest tests.test_cib1_c_parser -v
	$(RM) $(XRAY_CIB1_HOST_TEST)

cib1-parser-object:
	$(MAKE) -C $(KDIR) M=$(CURDIR) 170hx_xray_cib1.o

# Builds the userspace side of the live, hardware-inert misc-device probe.
otp-live-ioctl-probe:
	$(HOSTCC) $(HOSTCFLAGS) -std=c11 -Wall -Wextra -Werror -I$(CURDIR) \
		170hx_xray_otp_live_ioctl_test.c -o $(OTP_LIVE_IOCTL_TEST)

# Running this requires a separately loaded otp-contract module plus an
# already compiled valid capsule and opaque signature bundle.  It cannot
# access PCI or advance beyond CAPSULE_LOADED.
otp-live-ioctl-test: otp-live-ioctl-probe
	test -n "$(OTP_LIVE_DEVICE)" -a -n "$(OTP_LIVE_CAPSULE)" \
		-a -n "$(OTP_LIVE_CAPSULE_SHA256)" \
		-a -n "$(OTP_LIVE_SIGNATURES)" \
		-a -n "$(OTP_LIVE_SIGNATURES_SHA256)"
	./$(OTP_LIVE_IOCTL_TEST) "$(OTP_LIVE_DEVICE)" "$(OTP_LIVE_CAPSULE)" \
		"$(OTP_LIVE_CAPSULE_SHA256)" "$(OTP_LIVE_SIGNATURES)" \
		"$(OTP_LIVE_SIGNATURES_SHA256)"
	$(RM) $(OTP_LIVE_IOCTL_TEST)

# Optional, hardware-inert builds.  These targets contain no PCI ID table,
# BAR mapping, MMIO address or programming callback.  The contract module
# can admit and retain a structurally valid capsule plus opaque signature
# bundle from sealed memfds.  Preflight, recovery, attestation and execution
# remain -EOPNOTSUPP; malformed or ABI-invalid requests retain typed errors.
otp-contract:
	$(MAKE) -C $(KDIR) M=$(CURDIR) XRAY_ONLY_OTP_CONTRACT=1 modules

otp-kunit: otp-kunit-objects

otp-kunit-objects:
	$(MAKE) -C $(KDIR) M=$(CURDIR) 170hx_xray_otp_kunit.o \
		170hx_xray_otp_policy.o 170hx_xray_otp_model.o \
		170hx_xray_otp_journal.o 170hx_xray_otp_durable_model.o

# Requires a kernel configured with loadable KUnit support.  The ordinary
# object target above is the portable compile gate for distribution headers.
otp-kunit-module:
	$(MAKE) -C $(KDIR) M=$(CURDIR) XRAY_ONLY_OTP_KUNIT=1 modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
	$(RM) $(UAPI_TEST) $(OTP_UAPI_TEST) $(OTP_CAPSULE_ABI_TEST) \
		$(OTP_MODEL_TEST) $(OTP_JOURNAL_TEST) \
		$(OTP_DURABLE_MODEL_TEST) $(XRAY_CIB1_HOST_TEST) \
		$(OTP_LIVE_IOCTL_TEST)
