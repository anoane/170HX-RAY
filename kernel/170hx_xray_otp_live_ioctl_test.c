// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * Live userspace probe for the hardware-inert OTP contract misc device.
 *
 * This program contains no PCI, BAR, MMIO, GPIO, reset or programming
 * primitive.  It proves only that a loaded contract module accepts one valid
 * immutable capsule/signature pair through sealed memfds, retains its digest,
 * and refuses every later authority/execution transition with EOPNOTSUPP.
 */
#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include "170hx_xray_otp_uapi.h"

struct input_bytes {
	unsigned char *data;
	size_t size;
};

static void fail(const char *message)
{
	fprintf(stderr, "otp-live-ioctl-test: %s: %s\n", message,
		errno ? strerror(errno) : "contract mismatch");
	exit(EXIT_FAILURE);
}

static void require(bool condition, const char *message)
{
	if (!condition) {
		errno = 0;
		fail(message);
	}
}

static struct input_bytes read_regular_file(const char *path, size_t maximum)
{
	struct input_bytes result = { 0 };
	struct stat before, after;
	ssize_t count;
	size_t offset = 0;
	int fd;

	fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
	if (fd < 0)
		fail("cannot open input file");
	if (fstat(fd, &before) < 0 || !S_ISREG(before.st_mode) ||
	    before.st_size <= 0 || (uint64_t)before.st_size > maximum) {
		close(fd);
		errno = EINVAL;
		fail("input is not a bounded nonempty regular file");
	}
	result.size = (size_t)before.st_size;
	result.data = calloc(1, result.size);
	if (!result.data) {
		close(fd);
		fail("cannot allocate input buffer");
	}
	while (offset < result.size) {
		count = read(fd, result.data + offset, result.size - offset);
		if (count < 0) {
			if (errno == EINTR)
				continue;
			close(fd);
			fail("cannot read complete input file");
		}
		if (!count) {
			close(fd);
			errno = EIO;
			fail("input file ended early");
		}
		offset += (size_t)count;
	}
	if (fstat(fd, &after) < 0) {
		close(fd);
		fail("cannot restat input file");
	}
	close(fd);
	require(before.st_dev == after.st_dev &&
			before.st_ino == after.st_ino &&
			before.st_mode == after.st_mode &&
			before.st_size == after.st_size &&
			before.st_mtim.tv_sec == after.st_mtim.tv_sec &&
			before.st_mtim.tv_nsec == after.st_mtim.tv_nsec &&
			before.st_ctim.tv_sec == after.st_ctim.tv_sec &&
			before.st_ctim.tv_nsec == after.st_ctim.tv_nsec &&
			S_ISREG(after.st_mode),
		"input file changed while read");
	return result;
}

static int hex_nibble(char value)
{
	if (value >= '0' && value <= '9')
		return value - '0';
	if (value >= 'a' && value <= 'f')
		return value - 'a' + 10;
	return -1;
}

static void parse_sha256(const char *text, struct xray_otp_sha256 *digest)
{
	size_t index;

	require(text && strlen(text) == 64,
		"SHA-256 must have 64 lowercase hex digits");
	for (index = 0; index < sizeof(digest->bytes); ++index) {
		int high = hex_nibble(text[index * 2]);
		int low = hex_nibble(text[index * 2 + 1]);

		require(high >= 0 && low >= 0, "SHA-256 contains invalid hex");
		digest->bytes[index] = (unsigned char)((high << 4) | low);
	}
}

static int sealed_memfd(const char *name, const struct input_bytes *input)
{
	const int seals = F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK |
			  F_SEAL_SEAL;
	ssize_t count;
	size_t offset = 0;
	int fd;

	fd = memfd_create(name, MFD_CLOEXEC | MFD_ALLOW_SEALING);
	if (fd < 0)
		fail("memfd_create failed");
	while (offset < input->size) {
		count = write(fd, input->data + offset, input->size - offset);
		if (count < 0) {
			if (errno == EINTR)
				continue;
			close(fd);
			fail("memfd write failed");
		}
		if (!count) {
			close(fd);
			errno = EIO;
			fail("memfd write made no progress");
		}
		offset += (size_t)count;
	}
	if (lseek(fd, 0, SEEK_SET) != 0 || fcntl(fd, F_ADD_SEALS, seals) < 0) {
		close(fd);
		fail("memfd seal failed");
	}
	require((fcntl(fd, F_GET_SEALS) & seals) == seals,
		"memfd is missing a required seal");
	return fd;
}

static void expect_ioctl_errno(int fd, unsigned long request, void *argument,
			       int expected, const char *message)
{
	errno = 0;
	require(ioctl(fd, request, argument) == -1 && errno == expected,
		message);
}

int main(int argc, char **argv)
{
	const __u32 expected_caps = XRAY_OTP_CAP_CONTRACT_ONLY |
				    XRAY_OTP_CAP_SEALED_MEMFD |
				    XRAY_OTP_CAP_TYPED_PLANES;
	struct input_bytes capsule, signatures;
	struct xray_otp_load_capsule load = { 0 }, invalid;
	struct xray_otp_preflight preflight = { 0 };
	struct xray_otp_exec_group group = { 0 };
	struct xray_otp_attestation attestation = { 0 };
	struct xray_otp_query query = { 0 };
	struct xray_otp_caps caps = { 0 };
	int capsule_fd, signatures_fd, device_fd;
	size_t index;

	if (argc != 6) {
		fprintf(stderr,
			"usage: %s DEVICE CAPSULE CAPSULE_SHA256 SIGNATURES SIGNATURES_SHA256\n",
			argv[0]);
		return EXIT_FAILURE;
	}
	capsule = read_regular_file(argv[2], XRAY_OTP_MAX_CAPSULE_BYTES);
	signatures = read_regular_file(argv[4], XRAY_OTP_MAX_SIGNATURE_BYTES);
	capsule_fd = sealed_memfd("xray-capsule", &capsule);
	signatures_fd = sealed_memfd("xray-signatures", &signatures);
	free(capsule.data);
	free(signatures.data);

	device_fd = open(argv[1], O_RDWR | O_CLOEXEC | O_NOFOLLOW);
	if (device_fd < 0)
		fail("cannot open contract misc device");
	if (ioctl(device_fd, XRAY_OTP_IOC_GET_CAPS, &caps) < 0)
		fail("GET_CAPS failed");
	require(caps.abi_version == XRAY_OTP_ABI_VERSION &&
			caps.struct_size == sizeof(caps) &&
			caps.capabilities == expected_caps &&
			!caps.real_hardware_supported && !caps.reserved0 &&
			caps.max_capsule_bytes == XRAY_OTP_MAX_CAPSULE_BYTES &&
			caps.max_signature_bytes ==
				XRAY_OTP_MAX_SIGNATURE_BYTES,
		"GET_CAPS advertised unexpected authority");
	require(!(caps.capabilities &
		  (XRAY_OTP_CAP_PERSISTENT_JOURNAL |
		   XRAY_OTP_CAP_KERNEL_ED25519 | XRAY_OTP_CAP_EXECUTION)),
		"GET_CAPS advertised an unavailable capability");
	for (index = 0;
	     index < sizeof(caps.plane_maximum_supported_stage) /
			     sizeof(caps.plane_maximum_supported_stage[0]);
	     ++index)
		require(!(caps.plane_maximum_supported_stage[index] &
			  (XRAY_OTP_EVIDENCE_EXECUTION_ELIGIBLE |
			   XRAY_OTP_EVIDENCE_PHYSICALLY_VALIDATED)),
			"a plane advertised execution or physical authority");

	query.abi_version = XRAY_OTP_ABI_VERSION + 1;
	query.struct_size = sizeof(query);
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_QUERY, &query, EPROTO,
			   "QUERY accepted a mismatched ABI");
	memset(&query, 0, sizeof(query));
	query.abi_version = XRAY_OTP_ABI_VERSION;
	query.struct_size = sizeof(query);
	query.reserved0 = 1;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_QUERY, &query, EINVAL,
			   "QUERY accepted nonzero reserved data");
	memset(&query, 0, sizeof(query));
	query.abi_version = XRAY_OTP_ABI_VERSION;
	query.struct_size = sizeof(query);
	if (ioctl(device_fd, XRAY_OTP_IOC_QUERY, &query) < 0)
		fail("initial QUERY failed");
	require(query.state == XRAY_OTP_STATE_EMPTY && !query.verdict_bits &&
			!query.poisoned && !query.attempt_consumed,
		"initial session state is not empty and authority-free");

	load.abi_version = XRAY_OTP_ABI_VERSION;
	load.struct_size = sizeof(load);
	load.capsule_fd = capsule_fd;
	load.signatures_fd = signatures_fd;
	load.required_seals = XRAY_OTP_LOAD_F_REQUIRED_SEALS;
	load.capsule_size = capsule.size;
	load.signatures_size = signatures.size;
	parse_sha256(argv[3], &load.capsule_sha256);
	parse_sha256(argv[5], &load.signatures_sha256);
	for (index = 0; index < sizeof(load.session_nonce); ++index)
		load.session_nonce[index] = (unsigned char)(index + 1);

	invalid = load;
	invalid.capsule_sha256.bytes[0] ^= 1;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_LOAD_CAPSULE, &invalid,
			   EBADMSG, "bad caller digest was not rejected");
	require(invalid.status == -EBADMSG &&
			invalid.state == XRAY_OTP_STATE_EMPTY,
		"failed load changed session state");

	if (ioctl(device_fd, XRAY_OTP_IOC_LOAD_CAPSULE, &load) < 0)
		fail("valid LOAD_CAPSULE failed");
	require(!load.status && load.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"valid load did not stop at CAPSULE_LOADED");
	memset(&query, 0, sizeof(query));
	query.abi_version = XRAY_OTP_ABI_VERSION;
	query.struct_size = sizeof(query);
	if (ioctl(device_fd, XRAY_OTP_IOC_QUERY, &query) < 0)
		fail("post-load QUERY failed");
	require(query.state == XRAY_OTP_STATE_CAPSULE_LOADED &&
			!query.verdict_bits && !query.poisoned &&
			!query.attempt_consumed &&
			!memcmp(&query.capsule_sha256, &load.capsule_sha256,
				sizeof(query.capsule_sha256)),
		"post-load state or digest is wrong");

	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_LOAD_CAPSULE, &load,
			   EALREADY, "capsule rebind was not rejected");
	preflight.abi_version = XRAY_OTP_ABI_VERSION;
	preflight.struct_size = sizeof(preflight);
	preflight.reserved0 = 1;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_PREFLIGHT, &preflight,
			   EINVAL, "PREFLIGHT accepted nonzero reserved data");
	require(preflight.status == -EINVAL &&
			preflight.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"invalid PREFLIGHT changed state");
	preflight.reserved0 = 0;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_PREFLIGHT, &preflight,
			   EOPNOTSUPP, "PREFLIGHT did not fail closed");
	require(preflight.status == -EOPNOTSUPP && !preflight.verdict_bits &&
			preflight.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"PREFLIGHT changed authority or state");
	group.abi_version = XRAY_OTP_ABI_VERSION;
	group.struct_size = sizeof(group);
	group.reserved0 = 1;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_EXEC_GROUP, &group, EINVAL,
			   "EXEC_GROUP accepted nonzero reserved data");
	require(group.status == -EINVAL &&
			group.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"invalid EXEC_GROUP changed state");
	group.reserved0 = 0;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_EXEC_GROUP, &group,
			   EOPNOTSUPP, "EXEC_GROUP did not fail closed");
	require(group.status == -EOPNOTSUPP &&
			group.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"EXEC_GROUP changed state");
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_LOAD_RECOVERY_CAPSULE, &load,
			   EOPNOTSUPP, "recovery load did not fail closed");
	attestation.abi_version = XRAY_OTP_ABI_VERSION;
	attestation.struct_size = sizeof(attestation);
	attestation.reserved0 = 1;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_EXPORT_ATTESTATION,
			   &attestation, EINVAL,
			   "attestation accepted nonzero reserved data");
	require(attestation.status == -EINVAL &&
			attestation.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"invalid attestation changed state");
	attestation.reserved0 = 0;
	expect_ioctl_errno(device_fd, XRAY_OTP_IOC_EXPORT_ATTESTATION,
			   &attestation, EOPNOTSUPP,
			   "attestation did not fail closed");
	require(attestation.status == -EOPNOTSUPP &&
			attestation.state == XRAY_OTP_STATE_CAPSULE_LOADED,
		"attestation refusal changed state");
	memset(&query, 0, sizeof(query));
	query.abi_version = XRAY_OTP_ABI_VERSION;
	query.struct_size = sizeof(query);
	if (ioctl(device_fd, XRAY_OTP_IOC_QUERY, &query) < 0)
		fail("final QUERY failed");
	require(query.state == XRAY_OTP_STATE_CAPSULE_LOADED &&
			!query.verdict_bits && !query.poisoned &&
			!query.attempt_consumed &&
			query.last_status == -EOPNOTSUPP &&
			!memcmp(&query.capsule_sha256, &load.capsule_sha256,
				sizeof(query.capsule_sha256)),
		"refused transitions changed state or authority");

	close(device_fd);
	close(signatures_fd);
	close(capsule_fd);
	printf("{\"schema\":\"170hx-xray-otp-live-ioctl-test-v1\","
	       "\"capsule_loaded\":true,\"verdict_bits\":0,"
	       "\"preflight_supported\":false,\"recovery_supported\":false,"
	       "\"attestation_supported\":false,\"execution_supported\":false,"
	       "\"hardware_access_performed\":false}\n");
	return EXIT_SUCCESS;
}
