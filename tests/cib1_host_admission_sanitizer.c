/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
/* Optional standalone ASan/UBSan host harness; never links to device code. */
#include "../kernel/170hx_xray_cib1_host_admission.h"

#include <openssl/evp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct loaded_file {
	unsigned char *data;
	size_t length;
};

struct hash_context {
	EVP_MD_CTX *stream;
};

static int file_read(const char *path, struct loaded_file *out)
{
	FILE *file = fopen(path, "rb");
	long length;

	if (!file || fseek(file, 0, SEEK_END))
		goto bad;
	length = ftell(file);
	if (length < 1 || length > XRAY_CIB1_MAX_BYTES ||
	    fseek(file, 0, SEEK_SET))
		goto bad;
	out->data = malloc((size_t)length);
	if (!out->data ||
	    fread(out->data, 1, (size_t)length, file) != (size_t)length)
		goto bad;
	out->length = (size_t)length;
	fclose(file);
	return 0;
bad:
	if (file)
		fclose(file);
	free(out->data);
	out->data = NULL;
	return -1;
}

static int digest_one(const void *data, size_t length, unsigned char out[32],
		      void *context)
{
	unsigned int size = 0;
	(void)context;
	return EVP_Digest(data, length, out, &size, EVP_sha256(), NULL) == 1 &&
			       size == 32 ?
		       0 :
		       -1;
}

static int digest_two(const void *first, size_t first_len, const void *second,
		      size_t second_len, unsigned char out[32], void *context)
{
	EVP_MD_CTX *hash = EVP_MD_CTX_new();
	unsigned int size = 0;
	int ok;
	(void)context;
	if (!hash)
		return -1;
	ok = EVP_DigestInit_ex(hash, EVP_sha256(), NULL) == 1 &&
	     EVP_DigestUpdate(hash, first, first_len) == 1 &&
	     (!second_len || EVP_DigestUpdate(hash, second, second_len) == 1) &&
	     EVP_DigestFinal_ex(hash, out, &size) == 1 && size == 32;
	EVP_MD_CTX_free(hash);
	return ok ? 0 : -1;
}

static int stream_begin(void *opaque)
{
	struct hash_context *context = opaque;
	if (context->stream)
		EVP_MD_CTX_free(context->stream);
	context->stream = EVP_MD_CTX_new();
	return context->stream && EVP_DigestInit_ex(context->stream,
						    EVP_sha256(), NULL) == 1 ?
		       0 :
		       -1;
}

static int stream_update(void *opaque, const void *data, size_t length)
{
	struct hash_context *context = opaque;
	return context->stream && EVP_DigestUpdate(context->stream, data,
						   length) == 1 ?
		       0 :
		       -1;
}

static int stream_finish(void *opaque, unsigned char out[32])
{
	struct hash_context *context = opaque;
	unsigned int size = 0;
	int ok = context->stream &&
		 EVP_DigestFinal_ex(context->stream, out, &size) == 1 &&
		 size == 32;
	EVP_MD_CTX_free(context->stream);
	context->stream = NULL;
	return ok ? 0 : -1;
}

static int verify_ed25519(const unsigned char *key, size_t key_len,
			  const unsigned char signature[64],
			  const void *preimage, size_t preimage_len,
			  void *context)
{
	EVP_PKEY *public_key;
	EVP_MD_CTX *verify;
	int ok;
	(void)context;
	if (key_len != 32)
		return -1;
	public_key = EVP_PKEY_new_raw_public_key(EVP_PKEY_ED25519, NULL, key,
						 key_len);
	verify = EVP_MD_CTX_new();
	if (!public_key || !verify) {
		EVP_PKEY_free(public_key);
		EVP_MD_CTX_free(verify);
		return -1;
	}
	ok = EVP_DigestVerifyInit(verify, NULL, NULL, NULL, public_key) == 1 &&
	     EVP_DigestVerify(verify, signature, 64, preimage, preimage_len) ==
		     1;
	EVP_MD_CTX_free(verify);
	EVP_PKEY_free(public_key);
	return ok ? 0 : -1;
}

int main(int argc, char **argv)
{
	static const struct xray_cib1_stream_hash_ops stream = {
		.begin = stream_begin,
		.update = stream_update,
		.finish = stream_finish,
	};
	struct loaded_file files[5] = { { 0 } };
	struct xray_cib1_host_admission_inputs input = { 0 };
	struct xray_cib1_host_admission_result result;
	struct xray_cib1_host_continuity_result continuous;
	struct xray_td_snapshot retained_fixture;
	struct hash_context context = { 0 };
	unsigned char root_pin[32];
	unsigned int index, offset;
	int status = 1;

	if (argc != 6)
		return 2;
	for (index = 0; index < 5; ++index)
		if (file_read(argv[index + 1], &files[index]))
			goto done;
	if (digest_one(files[1].data, files[1].length, root_pin, &context))
		goto done;
	input.binary = files[0].data;
	input.binary_bytes = files[0].length;
	input.root = files[1].data;
	input.root_bytes = files[1].length;
	input.keyset = files[2].data;
	input.keyset_bytes = files[2].length;
	input.approval_first = files[3].data;
	input.approval_first_bytes = files[3].length;
	input.approval_second = files[4].data;
	input.approval_second_bytes = files[4].length;
	input.pinned_root_sha256 = root_pin;
	input.now_utc = "2026-12-02T12:02:00+00:00";
	input.previously_seen_epoch = 3;
	if (xray_cib1_host_admit(&input, digest_two, &stream, digest_one,
				 verify_ed25519, &context, &result) ||
	    !result.structural_valid || !result.trust_documents_valid ||
	    !result.policy_document_match ||
	    !result.two_person_approvals_valid || result.execution_authorized)
		goto done;
	/* This same-keyset fixture exercises memory safety only; it is not an
	 * independently provisioned retained trust snapshot. */
	if (xray_td_parse(files[1].data, files[1].length, files[2].data,
			  files[2].length, root_pin, input.now_utc,
			  input.previously_seen_epoch, digest_one, &context,
			  &retained_fixture) ||
	    xray_cib1_host_admit_continuous(
		    &input, &retained_fixture, digest_two, &stream, digest_one,
		    verify_ed25519, &context, &continuous) ||
	    !continuous.rotation.continuity_valid ||
	    !continuous.admission.two_person_approvals_valid ||
	    continuous.rotation.execution_authorized ||
	    continuous.admission.execution_authorized)
		goto done;
	for (index = 0; index < 32; ++index) {
		offset = (unsigned int)((files[0].length - 1) * index / 31);
		files[0].data[offset] ^= 0x01;
		if (!xray_cib1_host_admit(&input, digest_two, &stream,
					  digest_one, verify_ed25519, &context,
					  &result) ||
		    result.execution_authorized ||
		    !xray_cib1_host_admit_continuous(
			    &input, &retained_fixture, digest_two, &stream,
			    digest_one, verify_ed25519, &context, &continuous) ||
		    continuous.admission.execution_authorized ||
		    continuous.rotation.execution_authorized) {
			files[0].data[offset] ^= 0x01;
			goto done;
		}
		files[0].data[offset] ^= 0x01;
	}
	status = 0;
done:
	EVP_MD_CTX_free(context.stream);
	for (index = 0; index < 5; ++index)
		free(files[index].data);
	return status;
}
