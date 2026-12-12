// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Host-only OpenSSL digest adapter for the hardware-inert parser. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <openssl/evp.h>

#include "170hx_xray_cib1.h"

struct host_context {
	EVP_MD_CTX *stream;
};

static int host_sha256(const void *a, size_t a_bytes, const void *b,
		       size_t b_bytes, unsigned char out[32], void *context)
{
	EVP_MD_CTX *digest;
	unsigned int actual = 0;
	int ok;

	(void)context;
	if ((a_bytes && !a) || (b_bytes && !b))
		return -EINVAL;
	digest = EVP_MD_CTX_new();
	if (!digest)
		return -ENOMEM;
	ok = EVP_DigestInit_ex(digest, EVP_sha256(), NULL) &&
	     EVP_DigestUpdate(digest, a, a_bytes) &&
	     (!b_bytes || EVP_DigestUpdate(digest, b, b_bytes)) &&
	     EVP_DigestFinal_ex(digest, out, &actual);
	EVP_MD_CTX_free(digest);
	return ok && actual == 32 ? 0 : -EIO;
}

static int host_stream_begin(void *context)
{
	struct host_context *host = context;

	return EVP_DigestInit_ex(host->stream, EVP_sha256(), NULL) ? 0 : -EIO;
}

static int host_stream_update(void *context, const void *bytes, size_t length)
{
	struct host_context *host = context;

	return EVP_DigestUpdate(host->stream, bytes, length) ? 0 : -EIO;
}

static int host_stream_finish(void *context, unsigned char out[32])
{
	struct host_context *host = context;
	unsigned int actual = 0;

	return EVP_DigestFinal_ex(host->stream, out, &actual) && actual == 32 ?
		       0 :
		       -EIO;
}

static int host_parse(const unsigned char *bytes, size_t length,
		      struct xray_cib1_summary *summary)
{
	static const struct xray_cib1_stream_hash_ops stream = {
		.begin = host_stream_begin,
		.update = host_stream_update,
		.finish = host_stream_finish,
	};
	struct host_context host;
	int ret;

	host.stream = EVP_MD_CTX_new();
	if (!host.stream)
		return -ENOMEM;
	ret = xray_cib1_parse_structural(bytes, length, host_sha256, &stream,
					 &host, summary);
	EVP_MD_CTX_free(host.stream);
	return ret;
}

static int load_file(const char *path, unsigned char **bytes, size_t *length)
{
	FILE *stream;
	long size;
	size_t read_bytes;
	int close_status;

	stream = fopen(path, "rb");
	if (!stream)
		return -errno;
	if (fseek(stream, 0, SEEK_END)) {
		fclose(stream);
		return -EINVAL;
	}
	size = ftell(stream);
	if (size < 0 || (unsigned long)size > XRAY_CIB1_MAX_BYTES ||
	    fseek(stream, 0, SEEK_SET)) {
		fclose(stream);
		return -EINVAL;
	}
	*bytes = malloc(size ? (size_t)size : 1);
	if (!*bytes) {
		fclose(stream);
		return -ENOMEM;
	}
	*length = (size_t)size;
	read_bytes = fread(*bytes, 1, *length, stream);
	close_status = fclose(stream);
	if (read_bytes != *length || close_status) {
		free(*bytes);
		return -EIO;
	}
	return 0;
}

int main(int argc, char **argv)
{
	struct xray_cib1_summary summary;
	unsigned char *bytes;
	size_t length, index;
	int ret;

	if (argc != 2 && argc != 3)
		return 2;
	ret = load_file(argv[argc - 1], &bytes, &length);
	if (ret)
		return 2;
	ret = host_parse(bytes, length, &summary);
	if (argc == 3 && !strcmp(argv[1], "--summary-zero")) {
		unsigned char *summary_bytes = (unsigned char *)&summary;

		if (ret) {
			free(bytes);
			return 1;
		}
		memset(&summary, 0xa5, sizeof(summary));
		bytes[0] ^= 1;
		ret = host_parse(bytes, length, &summary);
		bytes[0] ^= 1;
		if (!ret) {
			free(bytes);
			return 1;
		}
		for (index = 0; index < sizeof(summary); ++index)
			if (summary_bytes[index]) {
				free(bytes);
				return 1;
			}
		puts("failed parse cleared summary");
		free(bytes);
		return 0;
	}
	if (argc == 3 && !strcmp(argv[1], "--mutate-all")) {
		if (ret) {
			free(bytes);
			return 1;
		}
		for (index = 0; index < length; ++index) {
			bytes[index] ^= 1;
			ret = host_parse(bytes, length, &summary);
			bytes[index] ^= 1;
			if (!ret) {
				fprintf(stderr,
					"accepted one-bit mutation at %zu\n",
					index);
				free(bytes);
				return 1;
			}
		}
		printf("rejected %zu one-bit mutations\n", length);
		free(bytes);
		return 0;
	}
	if (argc == 3) {
		free(bytes);
		return 2;
	}
	if (ret) {
		fprintf(stderr, "structural reject: %d\n", ret);
		free(bytes);
		return 1;
	}
	printf("structural-only kind=%u epoch=%u bytes=%zu document=%zu storage-result-digest=%u\n",
	       (unsigned int)summary.kind, summary.epoch_index,
	       summary.binary_bytes, summary.document_bytes,
	       (unsigned int)summary.storage_result_digest_verified);
	free(bytes);
	return 0;
}
