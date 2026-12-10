// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Hardware-inert XRAYCIB1 structural and bounded image-replay parser.
 *
 * This is deliberately not linked to any XRAY ioctl, PCI owner, or OTP path.
 * It does not verify approvals, a trust root, complete typed-result replay,
 * or physical facts.
 */
#ifdef XRAY_CIB1_HOST_TEST
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#else
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#endif

#include "170hx_xray_cib1.h"

#define CIB1_CORE_HEADER 48U
#define CIB1_IMAGE_OFFSET 448U
#define CIB1_MAIN_BYTES 2048U
#define CIB1_RIR_BYTES 32U
#define CIB1_MAX_COLD_CAPTURE_BYTES (1ULL << 30)
#define CIB1_DOCUMENT_MAX_STRING 4096U
#define CIB1_DOCUMENT_MAX_ARRAY 2048U
#define CIB1_DOCUMENT_MAX_MAP 64U
#define CIB1_DOCUMENT_MAX_KEY 64U

struct cib1_cursor {
	const unsigned char *data;
	size_t length;
	size_t position;
	unsigned int nodes;
};

struct cib1_span {
	const unsigned char *data;
	size_t length;
};

static unsigned int cib1_le16(const unsigned char *data)
{
	return (unsigned int)data[0] | ((unsigned int)data[1] << 8);
}

static unsigned int cib1_le32(const unsigned char *data)
{
	return (unsigned int)data[0] | ((unsigned int)data[1] << 8) |
	       ((unsigned int)data[2] << 16) | ((unsigned int)data[3] << 24);
}

static unsigned long long cib1_le64(const unsigned char *data)
{
	unsigned long long value = 0;
	unsigned int index;

	for (index = 0; index < 8; ++index)
		value |= (unsigned long long)data[index] << (8 * index);
	return value;
}

static bool cib1_nonzero(const unsigned char *data, size_t length)
{
	size_t index;

	for (index = 0; index < length; ++index)
		if (data[index])
			return true;
	return false;
}

static bool cib1_continuation(unsigned char value)
{
	return value >= 0x80 && value <= 0xbf;
}

/* Reject overlong sequences, surrogates, above-U+10FFFF, and embedded NUL.
 * The implementation has no locale, allocator, or platform UTF-8 dependency. */
static bool cib1_utf8(const unsigned char *data, size_t length)
{
	size_t index = 0;
	unsigned char first, second;
	unsigned int remaining, tail;

	while (index < length) {
		first = data[index++];
		if (!first)
			return false;
		if (first <= 0x7f)
			continue;
		if (first >= 0xc2 && first <= 0xdf)
			remaining = 1;
		else if (first >= 0xe0 && first <= 0xef)
			remaining = 2;
		else if (first >= 0xf0 && first <= 0xf4)
			remaining = 3;
		else
			return false;
		if (remaining > length - index)
			return false;
		second = data[index];
		if (!cib1_continuation(second) ||
		    (first == 0xe0 && second < 0xa0) ||
		    (first == 0xed && second > 0x9f) ||
		    (first == 0xf0 && second < 0x90) ||
		    (first == 0xf4 && second > 0x8f))
			return false;
		for (tail = 0; tail < remaining; ++tail)
			if (!cib1_continuation(data[index++]))
				return false;
	}
	return true;
}

static int cib1_take(struct cib1_cursor *cursor, size_t length,
		     const unsigned char **output)
{
	if (cursor->position > cursor->length ||
	    length > cursor->length - cursor->position)
		return -EBADMSG;
	*output = cursor->data + cursor->position;
	cursor->position += length;
	return 0;
}

static bool cib1_key_after(const unsigned char *current, size_t current_len,
			   const unsigned char *previous, size_t previous_len)
{
	size_t common = current_len < previous_len ? current_len : previous_len;
	int order;

	if (!previous)
		return true;
	order = memcmp(current, previous, common);
	return order > 0 || (!order && current_len > previous_len);
}

static int cib1_scan_value(struct cib1_cursor *cursor, unsigned int depth)
{
	const unsigned char *item, *key, *previous = NULL;
	unsigned int count, index, length, byte, previous_len = 0;
	int ret;

	if (depth > XRAY_CIB1_MAX_DEPTH ||
	    ++cursor->nodes > XRAY_CIB1_MAX_NODES)
		return -E2BIG;
	ret = cib1_take(cursor, 1, &item);
	if (ret)
		return ret;
	switch (*item) {
	case 0: /* null */
	case 1: /* false */
	case 2: /* true */
		return 0;
	case 3: /* unsigned, bounded at 2^63 - 1 */
		ret = cib1_take(cursor, 8, &item);
		return ret ? ret : (item[7] & 0x80 ? -EBADMSG : 0);
	case 4: /* UTF-8 string */
		ret = cib1_take(cursor, 4, &item);
		if (ret)
			return ret;
		length = cib1_le32(item);
		if (length > CIB1_DOCUMENT_MAX_STRING)
			return -E2BIG;
		ret = cib1_take(cursor, length, &item);
		return ret ? ret : (cib1_utf8(item, length) ? 0 : -EBADMSG);
	case 5: /* array */
		ret = cib1_take(cursor, 2, &item);
		if (ret)
			return ret;
		count = cib1_le16(item);
		if (count > CIB1_DOCUMENT_MAX_ARRAY)
			return -E2BIG;
		for (index = 0; index < count; ++index) {
			ret = cib1_scan_value(cursor, depth + 1);
			if (ret)
				return ret;
		}
		return 0;
	case 6: /* sorted ASCII map */
		ret = cib1_take(cursor, 2, &item);
		if (ret)
			return ret;
		count = cib1_le16(item);
		if (count > CIB1_DOCUMENT_MAX_MAP)
			return -E2BIG;
		for (index = 0; index < count; ++index) {
			ret = cib1_take(cursor, 1, &item);
			if (ret)
				return ret;
			length = *item;
			if (!length || length > CIB1_DOCUMENT_MAX_KEY)
				return -EBADMSG;
			ret = cib1_take(cursor, length, &key);
			if (ret)
				return ret;
			if (!cib1_key_after(key, length, previous,
					    previous_len))
				return -EBADMSG;
			for (byte = 0; byte < length; ++byte)
				if (!key[byte] || key[byte] > 0x7f)
					return -EBADMSG;
			previous = key;
			previous_len = length;
			ret = cib1_scan_value(cursor, depth + 1);
			if (ret)
				return ret;
		}
		return 0;
	default:
		return -EBADMSG;
	}
}

static int cib1_emit(const struct xray_cib1_stream_hash_ops *stream,
		     void *context, const void *bytes, size_t length)
{
	return stream->update(context, bytes, length);
}

static int cib1_emit_codepoint(const struct xray_cib1_stream_hash_ops *stream,
			       void *context, unsigned int point)
{
	static const char digits[] = "0123456789abcdef";
	char escaped[12];
	unsigned int high, low, index;

	if (point <= 0xffff) {
		escaped[0] = '\\';
		escaped[1] = 'u';
		for (index = 0; index < 4; ++index)
			escaped[2 + index] = digits[(point >> (12 - index * 4)) & 15];
		return cib1_emit(stream, context, escaped, 6);
	}
	point -= 0x10000;
	high = 0xd800 + (point >> 10);
	low = 0xdc00 + (point & 0x3ff);
	escaped[0] = '\\';
	escaped[1] = 'u';
	escaped[6] = '\\';
	escaped[7] = 'u';
	for (index = 0; index < 4; ++index) {
		escaped[2 + index] = digits[(high >> (12 - index * 4)) & 15];
		escaped[8 + index] = digits[(low >> (12 - index * 4)) & 15];
	}
	return cib1_emit(stream, context, escaped, 12);
}

/* Python's ensure_ascii=True JSON string encoding, including control escapes
 * and lowercase \uXXXX/surrogate pairs. Input UTF-8 was already validated. */
static int cib1_emit_string(const struct xray_cib1_stream_hash_ops *stream,
			    void *context, const unsigned char *data,
			    size_t length)
{
	static const char digits[] = "0123456789abcdef";
	size_t index = 0;
	unsigned char first;
	unsigned int point;
	char escaped[6];
	int ret;

	ret = cib1_emit(stream, context, "\"", 1);
	if (ret)
		return ret;
	while (index < length) {
		first = data[index++];
		if (first == '"' || first == '\\') {
			escaped[0] = '\\';
			escaped[1] = (char)first;
			ret = cib1_emit(stream, context, escaped, 2);
		} else if (first < 0x20) {
			escaped[0] = '\\';
			switch (first) {
			case 8: escaped[1] = 'b'; break;
			case 9: escaped[1] = 't'; break;
			case 10: escaped[1] = 'n'; break;
			case 12: escaped[1] = 'f'; break;
			case 13: escaped[1] = 'r'; break;
			default:
				escaped[1] = 'u';
				escaped[2] = '0';
				escaped[3] = '0';
				escaped[4] = digits[first >> 4];
				escaped[5] = digits[first & 15];
				ret = cib1_emit(stream, context, escaped, 6);
				if (ret)
					return ret;
				continue;
			}
			ret = cib1_emit(stream, context, escaped, 2);
		} else if (first == 0x7f) {
			ret = cib1_emit_codepoint(stream, context, first);
		} else if (first < 0x80) {
			ret = cib1_emit(stream, context, &first, 1);
		} else {
			if (first < 0xe0) {
				point = ((unsigned int)(first & 0x1f) << 6) |
					(data[index++] & 0x3f);
			} else if (first < 0xf0) {
				point = ((unsigned int)(first & 0x0f) << 12) |
					((unsigned int)(data[index++] & 0x3f) << 6);
				point |= data[index++] & 0x3f;
			} else {
				point = ((unsigned int)(first & 0x07) << 18) |
					((unsigned int)(data[index++] & 0x3f) << 12);
				point |= (unsigned int)(data[index++] & 0x3f) << 6;
				point |= data[index++] & 0x3f;
			}
			ret = cib1_emit_codepoint(stream, context, point);
		}
		if (ret)
			return ret;
	}
	return cib1_emit(stream, context, "\"", 1);
}

static int cib1_emit_number(const struct xray_cib1_stream_hash_ops *stream,
			    void *context, unsigned long long value)
{
	char decimal[20] = { 0 };
	unsigned int digits = 0, index;
	char reverse[20];

	do {
		reverse[digits++] = '0' + value % 10;
		value /= 10;
	} while (value);
	for (index = 0; index < digits; ++index)
		decimal[index] = reverse[digits - 1 - index];
	return cib1_emit(stream, context, decimal, digits);
}

static int cib1_emit_json_value(struct cib1_cursor *cursor,
				const struct xray_cib1_stream_hash_ops *stream,
				void *context, unsigned int depth)
{
	const unsigned char *item, *key;
	unsigned int count, index, length;
	int ret;

	if (depth > XRAY_CIB1_MAX_DEPTH ||
	    ++cursor->nodes > XRAY_CIB1_MAX_NODES)
		return -E2BIG;
	ret = cib1_take(cursor, 1, &item);
	if (ret)
		return ret;
	switch (*item) {
	case 0:
		return cib1_emit(stream, context, "null", 4);
	case 1:
		return cib1_emit(stream, context, "false", 5);
	case 2:
		return cib1_emit(stream, context, "true", 4);
	case 3:
		ret = cib1_take(cursor, 8, &item);
		return ret ? ret : cib1_emit_number(stream, context, cib1_le64(item));
	case 4:
		ret = cib1_take(cursor, 4, &item);
		if (ret)
			return ret;
		length = cib1_le32(item);
		ret = cib1_take(cursor, length, &item);
		return ret ? ret : cib1_emit_string(stream, context, item, length);
	case 5:
	case 6: {
		bool map = *item == 6;

		ret = cib1_take(cursor, 2, &item);
		if (ret)
			return ret;
		count = cib1_le16(item);
		ret = cib1_emit(stream, context, map ? "{" : "[", 1);
		if (ret)
			return ret;
		for (index = 0; index < count; ++index) {
			if (index) {
				ret = cib1_emit(stream, context, ",", 1);
				if (ret)
					return ret;
			}
			if (map) {
				ret = cib1_take(cursor, 1, &item);
				if (ret)
					return ret;
				length = *item;
				ret = cib1_take(cursor, length, &key);
				if (ret)
					return ret;
				ret = cib1_emit_string(stream, context, key,
						       length);
				if (ret)
					return ret;
				ret = cib1_emit(stream, context, ":", 1);
				if (ret)
					return ret;
			}
			ret = cib1_emit_json_value(cursor, stream, context,
						   depth + 1);
			if (ret)
				return ret;
		}
		return cib1_emit(stream, context, map ? "}" : "]", 1);
	}
	default:
		return -EBADMSG;
	}
}

static int cib1_check_source_json(const unsigned char *document,
				  size_t length,
				  const unsigned char expected[32],
				  const struct xray_cib1_stream_hash_ops *stream,
				  void *context)
{
	struct cib1_cursor cursor = { document, length, 0, 0 };
	unsigned char actual[32];
	int ret;

	ret = stream->begin(context);
	if (ret)
		return ret;
	ret = cib1_emit_json_value(&cursor, stream, context, 0);
	if (ret)
		return ret;
	if (cursor.position != length)
		return -EBADMSG;
	ret = stream->finish(context, actual);
	if (ret)
		return ret;
	return memcmp(actual, expected, 32) ? -EBADMSG : 0;
}

static int cib1_hash_matches(xray_cib1_sha256_fn sha256, void *context,
			     const void *a, size_t a_bytes,
			     const void *b, size_t b_bytes,
			     const unsigned char expected[32])
{
	unsigned char actual[32];
	int ret;

	ret = sha256(a, a_bytes, b, b_bytes, actual, context);
	if (ret)
		return ret;
	return memcmp(actual, expected, 32) ? -EBADMSG : 0;
}

static int cib1_check_core(const unsigned char *core,
			   xray_cib1_sha256_fn sha256, void *context)
{
	static const unsigned char idv2_domain[] = "GA100-OTP-state-v2";
	const unsigned char *images = core + CIB1_IMAGE_OFFSET;
	unsigned int index;
	int ret;

	if (memcmp(core, "XRAYCIF0", 8) || cib1_le16(core + 8) != 0 ||
	    cib1_le16(core + 10) != 0 ||
	    cib1_le32(core + 12) != XRAY_CIB1_CORE_BYTES)
		return -EBADMSG;
	ret = cib1_hash_matches(sha256, context, core + CIB1_CORE_HEADER,
				XRAY_CIB1_CORE_BYTES - CIB1_CORE_HEADER,
				NULL, 0, core + 16);
	if (ret)
		return ret;
	if (!cib1_nonzero(core + 48, 32) || !cib1_nonzero(core + 80, 32) ||
	    !cib1_le64(core + 112) ||
	    cib1_le64(core + 112) > CIB1_MAX_COLD_CAPTURE_BYTES ||
	    core[127] > 31 || core[128] > 7 ||
	    cib1_le16(core + 130) != 0x10de ||
	    cib1_le16(core + 132) != 0x20c2 ||
	    cib1_le16(core + 138) != 0x2080 ||
	    cib1_le32(core + 140) > 0xffffff ||
	    cib1_le64(core + 144) >= cib1_le64(core + 152))
		return -EBADMSG;
	for (index = 0; index < 9; ++index)
		if (!cib1_nonzero(core + 160 + index * 32, 32))
			return -EBADMSG;
	for (index = 0; index < 4; ++index) {
		size_t offset = index < 2 ? index * CIB1_MAIN_BYTES :
			2 * CIB1_MAIN_BYTES + (index - 2) * CIB1_RIR_BYTES;
		size_t length = index < 2 ? CIB1_MAIN_BYTES : CIB1_RIR_BYTES;

		ret = cib1_hash_matches(sha256, context, images + offset, length,
					NULL, 0, core + 160 + index * 32);
		if (ret)
			return ret;
	}
	for (index = 0; index < 2; ++index) {
		ret = cib1_hash_matches(sha256, context,
				idv2_domain, sizeof(idv2_domain),
				images + index * CIB1_MAIN_BYTES,
				CIB1_MAIN_BYTES, core + 288 + index * 32);
		if (ret)
			return ret;
	}
	if (memcmp(images + 2 * CIB1_MAIN_BYTES + CIB1_RIR_BYTES,
		   images + 2 * CIB1_MAIN_BYTES, CIB1_RIR_BYTES))
		return -EBADMSG;
	for (index = 0; index < 512; ++index) {
		unsigned int before = cib1_le32(images + index * 4);
		unsigned int after = cib1_le32(images + CIB1_MAIN_BYTES + index * 4);

		if (before & ~after)
			return -EBADMSG;
	}
	return 0;
}

/* Path lookup is over a tree already scanned for canonical grammar. Every
 * lookup still uses the same bounded scanner; no NUL-terminated input is
 * trusted, and no document tree is allocated. */
static int cib1_find_path(struct cib1_span input, const char *const *path,
			  unsigned int path_count, struct cib1_span *found)
{
	struct cib1_cursor cursor = { input.data, input.length, 0, 0 };
	const unsigned char *item, *key;
	unsigned int count, index, length;
	size_t start, key_length;
	int ret;

	if (!path_count) {
		*found = input;
		return 0;
	}
	ret = cib1_take(&cursor, 1, &item);
	if (ret || *item != 6)
		return -EBADMSG;
	ret = cib1_take(&cursor, 2, &item);
	if (ret)
		return ret;
	count = cib1_le16(item);
	key_length = strlen(path[0]);
	for (index = 0; index < count; ++index) {
		ret = cib1_take(&cursor, 1, &item);
		if (ret)
			return ret;
		length = *item;
		ret = cib1_take(&cursor, length, &key);
		if (ret)
			return ret;
		start = cursor.position;
		ret = cib1_scan_value(&cursor, 0);
		if (ret)
			return ret;
		if (length == key_length && !memcmp(key, path[0], length)) {
			struct cib1_span sub = {
				input.data + start, cursor.position - start
			};

			return cib1_find_path(sub, path + 1, path_count - 1,
					      found);
		}
	}
	return -EBADMSG;
}

static int cib1_field(struct cib1_span document, const char *const *path,
		      unsigned int count, struct cib1_span *found)
{
	return cib1_find_path(document, path, count, found);
}

#define CIB1_FIELD(doc, found, ...) \
	cib1_field((doc), (const char *const[]){ __VA_ARGS__ }, \
		   sizeof((const char *const[]){ __VA_ARGS__ }) / \
		   sizeof(const char *), (found))

static int cib1_string_equals(struct cib1_span field, const char *expected)
{
	size_t length = strlen(expected);

	if (field.length != length + 5 || field.data[0] != 4 ||
	    cib1_le32(field.data + 1) != length ||
	    memcmp(field.data + 5, expected, length))
		return -EBADMSG;
	return 0;
}

static int cib1_field_u64(struct cib1_span field,
			  unsigned long long expected)
{
	if (field.length != 9 || field.data[0] != 3 ||
	    cib1_le64(field.data + 1) != expected)
		return -EBADMSG;
	return 0;
}

static int cib1_decimal(const unsigned char *data, size_t length,
			size_t position, unsigned int digits,
			unsigned int *value)
{
	unsigned int index, result = 0;

	if (position > length || digits > length - position)
		return -EBADMSG;
	for (index = 0; index < digits; ++index) {
		unsigned char byte = data[position + index];

		if (byte < '0' || byte > '9')
			return -EBADMSG;
		result = result * 10 + byte - '0';
	}
	*value = result;
	return 0;
}

static bool cib1_leap_year(unsigned int year)
{
	return year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
}

/* A bounded, whole-second ISO-8601 subset. The Python producer accepts more
 * spellings; unsupported spellings fail closed here rather than silently
 * leaving the fixed-core validity seconds unbound. */
static int cib1_utc_seconds_equals(struct cib1_span field,
				  unsigned long long expected)
{
	static const unsigned int month_days[] = {
		31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31
	};
	const unsigned char *data;
	size_t length, position;
	unsigned int year, month, day, hour, minute = 0, second = 0;
	unsigned int zone_hour = 0, zone_minute = 0, zone_second = 0;
	unsigned int index, limit;
	long long days, instant, offset = 0;
	int direction = 0;

	if (field.length < 5 || field.data[0] != 4)
		return -EBADMSG;
	length = cib1_le32(field.data + 1);
	if (field.length != length + 5 || length < 14)
		return -EBADMSG;
	data = field.data + 5;
	if (data[4] != '-' || data[7] != '-' ||
	    (data[10] != 'T' && data[10] != ' '))
		return -EBADMSG;
	if (cib1_decimal(data, length, 0, 4, &year) ||
	    cib1_decimal(data, length, 5, 2, &month) ||
	    cib1_decimal(data, length, 8, 2, &day) ||
	    cib1_decimal(data, length, 11, 2, &hour))
		return -EBADMSG;
	if (!year || month < 1 || month > 12 || hour > 23)
		return -EBADMSG;
	limit = month_days[month - 1];
	if (month == 2 && cib1_leap_year(year))
		++limit;
	if (!day || day > limit)
		return -EBADMSG;
	position = 13;
	if (position < length && data[position] == ':') {
		if (cib1_decimal(data, length, ++position, 2, &minute))
			return -EBADMSG;
		position += 2;
		if (position < length && data[position] == ':') {
			if (cib1_decimal(data, length, ++position, 2, &second))
				return -EBADMSG;
			position += 2;
		}
	}
	if (minute > 59 || second > 59)
		return -EBADMSG;
	if (position < length && (data[position] == '.' ||
				  data[position] == ',')) {
		unsigned int fraction_digits = 0;

		++position;
		while (position < length && data[position] >= '0' &&
		       data[position] <= '9') {
			if (fraction_digits < 6 && data[position] != '0')
				return -EBADMSG;
			++fraction_digits;
			++position;
		}
		if (!fraction_digits)
			return -EBADMSG;
	}
	if (position < length && data[position] == 'Z') {
		++position;
	} else if (position < length &&
		   (data[position] == '+' || data[position] == '-')) {
		direction = data[position++] == '+' ? 1 : -1;
		if (cib1_decimal(data, length, position, 2, &zone_hour))
			return -EBADMSG;
		position += 2;
		if (position < length && data[position] == ':') {
			++position;
			if (position >= length)
				return -EBADMSG;
		}
		if (position < length && data[position] >= '0' &&
		    data[position] <= '9') {
			if (cib1_decimal(data, length, position, 2,
					 &zone_minute))
				return -EBADMSG;
			position += 2;
			if (position < length && data[position] == ':') {
				if (cib1_decimal(data, length, ++position, 2,
						 &zone_second))
					return -EBADMSG;
				position += 2;
			}
		}
		if (zone_hour > 23 || zone_minute > 59 || zone_second > 59)
			return -EBADMSG;
		offset = (long long)direction *
			 ((long long)zone_hour * 3600 + zone_minute * 60 +
			  zone_second);
	} else {
		return -EBADMSG;
	}
	if (position != length)
		return -EBADMSG;
	/* Gregorian days from year one, then subtract 1970-01-01. */
	days = (long long)(year - 1) * 365 + (year - 1) / 4 -
		(year - 1) / 100 + (year - 1) / 400;
	for (index = 1; index < month; ++index) {
		days += month_days[index - 1];
		if (index == 2 && cib1_leap_year(year))
			++days;
	}
	days += day - 1;
	days -= 719162; /* Days before 1970-01-01. */
	instant = days * 86400 + hour * 3600 + minute * 60 + second -
		offset;
	return instant >= 0 && (unsigned long long)instant == expected ?
		0 : -EBADMSG;
}

static int cib1_hex(unsigned char character)
{
	if (character >= '0' && character <= '9')
		return character - '0';
	if (character >= 'a' && character <= 'f')
		return character - 'a' + 10;
	return -1;
}

static int cib1_hex_number_equals(struct cib1_span field,
				  unsigned int expected, unsigned int digits)
{
	static const char hex[] = "0123456789abcdef";
	unsigned int index;

	if (field.length != digits + 7 || field.data[0] != 4 ||
	    cib1_le32(field.data + 1) != digits + 2 ||
	    field.data[5] != '0' || field.data[6] != 'x')
		return -EBADMSG;
	for (index = 0; index < digits; ++index)
		if (field.data[7 + index] !=
		    hex[(expected >> (4 * (digits - index - 1))) & 15])
			return -EBADMSG;
	return 0;
}

static int cib1_pci_equals(struct cib1_span document,
			   const unsigned char *core, bool held)
{
	static const char hex[] = "0123456789abcdef";
	static const struct {
		const char *name;
		unsigned int offset;
		unsigned int digits;
	} fields[] = {
		{ "revision", 129, 2 },
		{ "vendor", 130, 4 },
		{ "device", 132, 4 },
		{ "subsystem_vendor", 134, 4 },
		{ "subsystem_device", 136, 4 },
		{ "pci_class", 140, 6 },
	};
	const char *path[3] = { held ? "runtime_requirements" : "target",
				held ? "expected_held_pci" : "pci", NULL };
	struct cib1_span field;
	char bdf[13];
	unsigned int domain = cib1_le16(core + 124), index, value;

	bdf[0] = hex[(domain >> 12) & 15];
	bdf[1] = hex[(domain >> 8) & 15];
	bdf[2] = hex[(domain >> 4) & 15];
	bdf[3] = hex[domain & 15];
	bdf[4] = ':';
	bdf[5] = hex[core[126] >> 4];
	bdf[6] = hex[core[126] & 15];
	bdf[7] = ':';
	bdf[8] = hex[core[127] >> 4];
	bdf[9] = hex[core[127] & 15];
	bdf[10] = '.';
	bdf[11] = '0' + core[128];
	bdf[12] = '\0';
	path[2] = "domain_bdf";
	if (cib1_field(document, path, 3, &field) ||
	    cib1_string_equals(field, bdf))
		return -EBADMSG;
	for (index = 0; index < sizeof(fields) / sizeof(fields[0]); ++index) {
		path[2] = fields[index].name;
		if (cib1_field(document, path, 3, &field))
			return -EBADMSG;
		if (fields[index].digits == 2)
			value = core[fields[index].offset];
		else if (fields[index].digits == 6)
			value = cib1_le32(core + fields[index].offset);
		else
			value = cib1_le16(core + (held && index == 2 ?
						   138 : fields[index].offset));
		if (cib1_hex_number_equals(field, value,
					   fields[index].digits))
			return -EBADMSG;
	}
	return 0;
}

static int cib1_digest_equals(struct cib1_span field,
			      const unsigned char expected[32])
{
	unsigned int index;
	int high, low;

	if (field.length != 69 || field.data[0] != 4 ||
	    cib1_le32(field.data + 1) != 64)
		return -EBADMSG;
	for (index = 0; index < 32; ++index) {
		high = cib1_hex(field.data[5 + 2 * index]);
		low = cib1_hex(field.data[6 + 2 * index]);
		if (high < 0 || low < 0 || (high * 16 + low) != expected[index])
			return -EBADMSG;
	}
	return 0;
}

static int cib1_digest_format(struct cib1_span field)
{
	unsigned int index;

	if (field.length != 69 || field.data[0] != 4 ||
	    cib1_le32(field.data + 1) != 64)
		return -EBADMSG;
	for (index = 0; index < 64; ++index)
		if (cib1_hex(field.data[5 + index]) < 0)
			return -EBADMSG;
	return 0;
}

static int cib1_words_equal(struct cib1_span field,
			    const unsigned char *packed, unsigned int count)
{
	unsigned int index, nibble;
	size_t position = 3;
	unsigned int word;
	int hex;

	if (field.length != 3 + (size_t)count * 15 || field.data[0] != 5 ||
	    cib1_le16(field.data + 1) != count)
		return -EBADMSG;
	for (index = 0; index < count; ++index) {
		if (field.data[position] != 4 ||
		    cib1_le32(field.data + position + 1) != 10 ||
		    field.data[position + 5] != '0' ||
		    field.data[position + 6] != 'x')
			return -EBADMSG;
		word = 0;
		for (nibble = 0; nibble < 8; ++nibble) {
			hex = cib1_hex(field.data[position + 7 + nibble]);
			if (hex < 0)
				return -EBADMSG;
			word = (word << 4) | (unsigned int)hex;
		}
		if (word != cib1_le32(packed + index * 4))
			return -EBADMSG;
		position += 15;
	}
	return 0;
}

/* Bounded typed-map accessors. The envelope scanner has already checked
 * canonical map order, UTF-8, node counts and lengths. These helpers still
 * reject a wrong leaf tag or a truncated array rather than coercing it. */
static int cib1_map_exact(struct cib1_span map, const char *const *keys,
			  unsigned int expected)
{
	struct cib1_cursor cursor = { map.data, map.length, 0, 0 };
	const unsigned char *item, *key;
	unsigned int count, index, length;
	int ret;

	ret = cib1_take(&cursor, 1, &item);
	if (ret || *item != 6)
		return -EBADMSG;
	ret = cib1_take(&cursor, 2, &item);
	if (ret)
		return ret;
	count = cib1_le16(item);
	if (count != expected)
		return -EBADMSG;
	for (index = 0; index < count; ++index) {
		ret = cib1_take(&cursor, 1, &item);
		if (ret)
			return ret;
		length = *item;
		ret = cib1_take(&cursor, length, &key);
		if (ret || length != strlen(keys[index]) ||
		    memcmp(key, keys[index], length))
			return -EBADMSG;
		ret = cib1_scan_value(&cursor, 0);
		if (ret)
			return ret;
	}
	return cursor.position == cursor.length ? 0 : -EBADMSG;
}

#define CIB1_EXACT(map, ...) \
	cib1_map_exact((map), (const char *const[]){ __VA_ARGS__ }, \
		       sizeof((const char *const[]){ __VA_ARGS__ }) / \
		       sizeof(const char *))

static int cib1_map_get(struct cib1_span map, const char *key,
			struct cib1_span *found)
{
	const char *path[] = { key };

	return cib1_field(map, path, 1, found);
}

static int cib1_true_field(struct cib1_span map, const char *key)
{
	struct cib1_span field;
	int ret = cib1_map_get(map, key, &field);

	return ret || field.length != 1 || field.data[0] != 2 ?
		-EBADMSG : 0;
}

static int cib1_get_u64(struct cib1_span map, const char *key,
			unsigned long long *value)
{
	struct cib1_span field;
	int ret = cib1_map_get(map, key, &field);

	if (ret || field.length != 9 || field.data[0] != 3)
		return -EBADMSG;
	*value = cib1_le64(field.data + 1);
	return 0;
}

static int cib1_get_bool(struct cib1_span map, const char *key,
			bool *value)
{
	struct cib1_span field;
	int ret = cib1_map_get(map, key, &field);

	if (ret || field.length != 1 ||
	    (field.data[0] != 1 && field.data[0] != 2))
		return -EBADMSG;
	*value = field.data[0] == 2;
	return 0;
}

static int cib1_get_text(struct cib1_span map, const char *key,
			 struct cib1_span *text)
{
	struct cib1_span field;
	unsigned int length, code, first, tail, count, index;
	int ret = cib1_map_get(map, key, &field);

	if (ret || field.length < 5 || field.data[0] != 4)
		return -EBADMSG;
	length = cib1_le32(field.data + 1);
	if (!length || field.length != (size_t)length + 5)
		return -EBADMSG;
	text->data = field.data + 5;
	text->length = length;
	/* The Python storage-plane grammar uses str.strip() for every typed
	 * text field. Decode the already validated UTF-8 rather than treating
	 * a multibyte whitespace-only ID as nonblank. This is Python's Unicode
	 * whitespace set (including C0 U+001C..U+001F). */
	for (index = 0; index < length;) {
		first = text->data[index++];
		if (first < 0x80) {
			code = first;
			count = 0;
		} else if (first < 0xe0) {
			code = first & 0x1f;
			count = 1;
		} else if (first < 0xf0) {
			code = first & 0x0f;
			count = 2;
		} else {
			code = first & 0x07;
			count = 3;
		}
		if (count > length - index)
			return -EBADMSG;
		for (tail = 0; tail < count; ++tail)
			code = (code << 6) | (text->data[index++] & 0x3f);
		if ((code >= 9 && code <= 13) ||
		    (code >= 0x1c && code <= 0x20) ||
		    code == 0x85 || code == 0xa0 || code == 0x1680 ||
		    (code >= 0x2000 && code <= 0x200a) ||
		    code == 0x2028 || code == 0x2029 || code == 0x202f ||
		    code == 0x205f || code == 0x3000)
			continue;
		return 0;
	}
	return -EBADMSG;
}

static bool cib1_text_equals(struct cib1_span text, const char *expected)
{
	size_t length = strlen(expected);

	return text.length == length && !memcmp(text.data, expected, length);
}

static bool cib1_spans_equal(struct cib1_span a, struct cib1_span b)
{
	return a.length == b.length && !memcmp(a.data, b.data, a.length);
}

static int cib1_get_hex32(struct cib1_span map, const char *key,
			  unsigned int *value)
{
	struct cib1_span field;
	unsigned int index, result = 0;
	int digit, ret = cib1_map_get(map, key, &field);

	if (ret || field.length != 15 || field.data[0] != 4 ||
	    cib1_le32(field.data + 1) != 10 || field.data[5] != '0' ||
	    field.data[6] != 'x')
		return -EBADMSG;
	for (index = 0; index < 8; ++index) {
		digit = cib1_hex(field.data[7 + index]);
		if (digit < 0)
			return -EBADMSG;
		result = (result << 4) | (unsigned int)digit;
	}
	*value = result;
	return 0;
}

static int cib1_array_count(struct cib1_span array, unsigned int *count)
{
	if (array.length < 3 || array.data[0] != 5)
		return -EBADMSG;
	*count = cib1_le16(array.data + 1);
	return *count <= CIB1_DOCUMENT_MAX_ARRAY ? 0 : -E2BIG;
}

static int cib1_array_item(struct cib1_span array, unsigned int sought,
			   struct cib1_span *item)
{
	struct cib1_cursor cursor = { array.data, array.length, 3, 0 };
	unsigned int count, index;
	size_t start;
	int ret = cib1_array_count(array, &count);

	if (ret || sought >= count)
		return -EBADMSG;
	for (index = 0; index <= sought; ++index) {
		start = cursor.position;
		ret = cib1_scan_value(&cursor, 0);
		if (ret)
			return ret;
		if (index == sought) {
			item->data = array.data + start;
			item->length = cursor.position - start;
			return 0;
		}
	}
	return -EBADMSG;
}

static int cib1_get_array(struct cib1_span map, const char *key,
			  struct cib1_span *array, unsigned int *count)
{
	int ret = cib1_map_get(map, key, array);

	return ret ? ret : cib1_array_count(*array, count);
}

static int cib1_digest_field_equals(struct cib1_span map, const char *key,
				     const unsigned char digest[32])
{
	struct cib1_span field;
	int ret = cib1_map_get(map, key, &field);

	return ret ? ret : cib1_digest_equals(field, digest);
}

static int cib1_ff_intent(struct cib1_span array, unsigned int index,
			  unsigned int *chain, unsigned int *block,
			  unsigned int *data)
{
	struct cib1_span item, id;
	unsigned long long value;
	int ret = cib1_array_item(array, index, &item);

	if (ret || CIB1_EXACT(item, "block", "chain", "data", "intent_id") ||
	    cib1_get_text(item, "intent_id", &id))
		return -EBADMSG;
	ret = cib1_get_u64(item, "chain", &value);
	if (ret || (value != 1 && value != 2 && value != 4 &&
	    value != 8 && value != 16))
		return -EBADMSG;
	*chain = (unsigned int)value;
	ret = cib1_get_u64(item, "block", &value);
	if (ret || value > 0x3ff)
		return -EBADMSG;
	*block = (unsigned int)value;
	ret = cib1_get_u64(item, "data", &value);
	if (ret || value > 0xffff)
		return -EBADMSG;
	*data = (unsigned int)value;
	return 0;
}

/* Independent physical-image replay of the bounded FF append grammar. This
 * does not yet reproduce Python's rich typed-result digest or authorization. */
static int cib1_check_ff(struct cib1_span transaction,
			 const unsigned char *core)
{
	const unsigned char *pre = core + CIB1_IMAGE_OFFSET;
	const unsigned char *post = pre + CIB1_MAIN_BYTES;
	struct cib1_span descriptor, reserve_policy, intents, source;
	unsigned int index, row, count, observed, frontier;
	unsigned int seen[5][32] = { { 0 } }, chain_slot, bit;
	unsigned int chain, block, data, word;
	unsigned long long start, end, iff_start, value, reserve = 0;
	static const char *const reserve_keys[] = {
		"boot_buffer_rows", "correction_rows", "recovery_rows",
		"revert_tail_rows", "sm_redisable_rows"
	};
	bool inert_then_arm;
	int ret;

	if (CIB1_EXACT(transaction, "descriptor", "grammar", "inert_then_arm",
		       "intents", "kind", "reserve_policy") ||
	    cib1_map_get(transaction, "descriptor", &descriptor) ||
	    cib1_map_get(transaction, "reserve_policy", &reserve_policy) ||
	    cib1_get_array(transaction, "intents", &intents, &count) ||
	    cib1_get_bool(transaction, "inert_then_arm", &inert_then_arm))
		return -EBADMSG;
	if (CIB1_EXACT(descriptor, "fuseless_end", "fuseless_start",
		       "iff_start", "image_sha256", "source") ||
	    CIB1_EXACT(reserve_policy, "boot_buffer_rows", "correction_rows",
		       "recovery_rows", "revert_tail_rows", "sm_redisable_rows") ||
	    cib1_get_u64(descriptor, "fuseless_start", &start) ||
	    cib1_get_u64(descriptor, "fuseless_end", &end) ||
	    cib1_get_u64(descriptor, "iff_start", &iff_start) ||
	    cib1_digest_field_equals(descriptor, "image_sha256", core + 160) ||
	    cib1_get_text(descriptor, "source", &source))
		return -EBADMSG;
	if (start > end || end >= 512 || iff_start < start ||
	    iff_start > end + 1 || !count || count > 512)
		return -EBADMSG;
	for (index = 0; index < 5; ++index) {
		ret = cib1_get_u64(reserve_policy, reserve_keys[index], &value);
		if (ret || value > 512)
			return -EBADMSG;
		reserve += value;
	}
	observed = (unsigned int)end + 1;
	frontier = (unsigned int)start;
	for (row = (unsigned int)start; row <= end; ++row) {
		word = cib1_le32(pre + row * 4);
		if (word != 0xffffffffU && (word & 0x20U)) {
			observed = row;
			break;
		}
	}
	if (observed != iff_start)
		return -EBADMSG;
	for (row = (unsigned int)start; row < iff_start; ++row) {
		word = cib1_le32(pre + row * 4);
		if (word)
			frontier = row + 1;
		if (word == 0 || word == 0xffffffffU)
			continue;
		chain = word & 0x1fU;
		if ((word & 0x20U) ||
		    (chain != 0 && chain != 1 && chain != 2 &&
		     chain != 4 && chain != 8 && chain != 16 && chain != 31))
			return -EBADMSG;
	}
	if ((unsigned long long)frontier + count + reserve > iff_start)
		return -EBADMSG;
	for (row = 0; row < 512; ++row)
		if ((row < frontier || row >= frontier + count) &&
		    cib1_le32(pre + row * 4) != cib1_le32(post + row * 4))
			return -EBADMSG;
	for (index = 0; index < count; ++index) {
		ret = cib1_ff_intent(intents, index, &chain, &block, &data);
		if (ret)
			return ret;
		chain_slot = 0;
		for (bit = chain; bit > 1; bit >>= 1)
			++chain_slot;
		bit = 1U << (block & 31);
		if (seen[chain_slot][block >> 5] & bit)
			return -EBADMSG;
		seen[chain_slot][block >> 5] |= bit;
		for (row = (unsigned int)iff_start; row > start;) {
			row--;
			word = cib1_le32(pre + row * 4);
			if (word == 0 || word == 0xffffffffU ||
			    (word & 0x1fU) != chain ||
			    ((word >> 6) & 0x3ffU) != block)
				continue;
			if ((word >> 16) == data)
				return -EBADMSG;
			break;
		}
		word = (data << 16) | (block << 6) | chain;
		if (inert_then_arm && !(word & ~0x1fU))
			return -EBADMSG;
		row = frontier + index;
		if (cib1_le32(pre + row * 4) != 0 ||
		    cib1_le32(post + row * 4) != word)
			return -EBADMSG;
	}
	return 0;
}

struct cib1_fpf_policy {
	const char *name;
	unsigned int row_a;
	unsigned int row_b;
	unsigned int primary_bit;
	unsigned int adjacent_bit;
};

static const struct cib1_fpf_policy cib1_fpf_policies[] = {
	{ "OPT_SM_TTU_EN", 2, 3, 20, 21 },
	{ "OPT_SM_SPEED_SELECT_DP", 6, 7, 26, 27 },
	{ "OPT_ECC_EN", 6, 7, 28, 29 },
	{ "OPT_ROW_REMAPPER_EN", 48, 49, 5, 32 },
	{ "OPT_OPENGL_EN", 6, 7, 18, 19 },
	{ "OPT_VGX_EN", 22, 23, 19, 20 },
};

static const unsigned int cib1_fpf_rows[] = { 2, 3, 6, 7, 22, 23, 48, 49 };

static int cib1_column_add(unsigned int columns[24], unsigned int *count,
			   unsigned int column)
{
	unsigned int index, place;

	for (index = 0; index < *count; ++index)
		if (columns[index] == column)
			return 0;
	if (*count >= 24)
		return -E2BIG;
	place = (*count)++;
	while (place && columns[place - 1] > column) {
		columns[place] = columns[place - 1];
		--place;
	}
	columns[place] = column;
	return 0;
}

static bool cib1_column_has(const unsigned int columns[24],
			    unsigned int count, unsigned int target)
{
	unsigned int index;

	for (index = 0; index < count; ++index)
		if (columns[index] == target)
			return true;
	return false;
}

/* FPF data and neighboring control/undo columns are distinct. The RCHK
 * closure and RIR collision checks are structural, not a feature claim. */
static int cib1_check_fpf(struct cib1_span transaction,
			  const unsigned char *core)
{
	const unsigned char *pre = core + CIB1_IMAGE_OFFSET;
	const unsigned char *post = pre + CIB1_MAIN_BYTES;
	const unsigned char *rir = pre + 2 * CIB1_MAIN_BYTES;
	struct cib1_span actions, rchk, item, field_id, action, intent_id;
	struct cib1_span prior_item, prior_id;
	unsigned int masks[8] = { 0 }, columns[24], column_count = 0;
	unsigned int count, rchk_count, index, prior, policy_index, row;
	unsigned int bit, value_a, value_b, column, rir_word, half, slot;
	unsigned long long claimed;
	bool selected[6][2] = { { false } }, changed = false;
	bool adjacent;
	int ret;

	if (CIB1_EXACT(transaction, "actions", "grammar", "kind",
		       "rchk_columns") ||
	    cib1_get_array(transaction, "actions", &actions, &count) ||
	    cib1_get_array(transaction, "rchk_columns", &rchk, &rchk_count))
		return -EBADMSG;
	if (!count || count > 12 || rchk_count > 24)
		return -EBADMSG;
	for (index = 0; index < count; ++index) {
		const struct cib1_fpf_policy *policy = NULL;
		unsigned int rows[2];

		ret = cib1_array_item(actions, index, &item);
		if (ret || CIB1_EXACT(item, "action", "field_id", "intent_id") ||
		    cib1_get_text(item, "field_id", &field_id) ||
		    cib1_get_text(item, "action", &action) ||
		    cib1_get_text(item, "intent_id", &intent_id))
			return -EBADMSG;
		for (prior = 0; prior < index; ++prior) {
			ret = cib1_array_item(actions, prior, &prior_item);
			if (ret || cib1_get_text(prior_item, "intent_id", &prior_id) ||
			    cib1_spans_equal(prior_id, intent_id))
				return -EBADMSG;
		}
		for (policy_index = 0;
		     policy_index < sizeof(cib1_fpf_policies) /
				    sizeof(cib1_fpf_policies[0]);
		     ++policy_index) {
			if (cib1_text_equals(field_id,
					     cib1_fpf_policies[policy_index].name)) {
				policy = &cib1_fpf_policies[policy_index];
				break;
			}
		}
		if (!policy)
			return -EBADMSG;
		if (cib1_text_equals(action, "assert-primary"))
			adjacent = false;
		else if (cib1_text_equals(action, "assert-adjacent"))
			adjacent = true;
		else
			return -EBADMSG;
		if ((adjacent && policy->adjacent_bit == 32) ||
		    selected[policy_index][adjacent])
			return -EBADMSG;
		selected[policy_index][adjacent] = true;
		rows[0] = policy->row_a;
		rows[1] = policy->row_b;
		for (prior = 0; prior < 2; ++prior) {
			ret = cib1_column_add(columns, &column_count,
					      rows[prior] * 32 +
					      policy->primary_bit);
			if (ret)
				return ret;
			if (policy->adjacent_bit < 32) {
				ret = cib1_column_add(columns, &column_count,
						      rows[prior] * 32 +
						      policy->adjacent_bit);
				if (ret)
					return ret;
			}
		}
		bit = adjacent ? policy->adjacent_bit : policy->primary_bit;
		value_a = (cib1_le32(pre + rows[0] * 4) >> bit) & 1;
		value_b = (cib1_le32(pre + rows[1] * 4) >> bit) & 1;
		if (value_a != value_b)
			return -EBADMSG;
		if (!value_a)
			changed = true;
		for (prior = 0; prior < 2; ++prior) {
			for (slot = 0; slot < sizeof(cib1_fpf_rows) /
				     sizeof(cib1_fpf_rows[0]); ++slot)
				if (cib1_fpf_rows[slot] == rows[prior]) {
					masks[slot] |= 1U << bit;
					break;
				}
			if (slot == sizeof(cib1_fpf_rows) /
					    sizeof(cib1_fpf_rows[0]))
				return -EBADMSG;
		}
	}
	if (!changed || rchk_count != column_count)
		return -EBADMSG;
	for (index = 0; index < rchk_count; ++index) {
		ret = cib1_array_item(rchk, index, &item);
		if (ret || item.length != 9 || item.data[0] != 3)
			return -EBADMSG;
		claimed = cib1_le64(item.data + 1);
		if (claimed != columns[index])
			return -EBADMSG;
	}
	for (row = 0; row < 8; ++row) {
		rir_word = cib1_le32(rir + row * 4);
		for (half = 0; half < 2; ++half) {
			unsigned int value = (rir_word >> (16 * half)) & 0xffffU;

			if (!(value & 1))
				continue;
			column = value >> 2;
			if (cib1_column_has(columns, column_count, column))
				return -EBADMSG;
		}
	}
	for (row = 0; row < 512; ++row) {
		unsigned int expected = cib1_le32(pre + row * 4);

		for (slot = 0; slot < sizeof(cib1_fpf_rows) /
			     sizeof(cib1_fpf_rows[0]); ++slot)
			if (cib1_fpf_rows[slot] == row) {
				expected |= masks[slot];
				break;
			}
		if (expected != cib1_le32(post + row * 4))
			return -EBADMSG;
	}
	return 0;
}

struct cib1_iff_descriptor {
	unsigned int start;
	unsigned int end;
	unsigned int active_start;
	unsigned int active_last;
	unsigned int live_start;
	unsigned int live_last;
};

static int cib1_get_nullable_u64(struct cib1_span map, const char *key,
				 unsigned long long fallback,
				 unsigned long long *value)
{
	struct cib1_span field;
	int ret = cib1_map_get(map, key, &field);

	if (ret)
		return ret;
	if (field.length == 1 && field.data[0] == 0) {
		*value = fallback;
		return 0;
	}
	if (field.length != 9 || field.data[0] != 3)
		return -EBADMSG;
	*value = cib1_le64(field.data + 1);
	return 0;
}

static int cib1_iff_descriptor(struct cib1_span transaction,
			       const unsigned char *core,
			       xray_cib1_sha256_fn sha256, void *hash_context,
			       struct cib1_iff_descriptor *result)
{
	const unsigned char *pre = core + CIB1_IMAGE_OFFSET;
	struct cib1_span descriptor, source;
	unsigned char digest[32];
	unsigned long long start, end, active_start, active_last;
	unsigned long long live_start, live_last;
	unsigned int row, observed;
	bool sw_override, sw_fusing;
	int ret;

	ret = cib1_map_get(transaction, "descriptor", &descriptor);
	if (ret || CIB1_EXACT(descriptor, "active_last", "active_start",
		"fuseless_end", "fuseless_start", "image_sha256", "live_last",
		"live_start", "source", "suffix_sha256", "sw_fusing_active",
		"sw_override_active") ||
	    cib1_get_u64(descriptor, "fuseless_start", &start) ||
	    cib1_get_u64(descriptor, "fuseless_end", &end) ||
	    cib1_get_u64(descriptor, "active_start", &active_start) ||
	    cib1_get_u64(descriptor, "active_last", &active_last) ||
	    cib1_get_nullable_u64(descriptor, "live_start", active_start,
				  &live_start) ||
	    cib1_get_nullable_u64(descriptor, "live_last", active_last,
				  &live_last) ||
	    cib1_get_bool(descriptor, "sw_override_active", &sw_override) ||
	    cib1_get_bool(descriptor, "sw_fusing_active", &sw_fusing) ||
	    cib1_get_text(descriptor, "source", &source) ||
	    cib1_digest_field_equals(descriptor, "image_sha256", core + 160))
		return -EBADMSG;
	if (start > end || end >= 512 || active_start < start ||
	    active_start > end + 1 || active_last > end || sw_override ||
	    sw_fusing)
		return -EBADMSG;
	if (active_start == end + 1) {
		if (active_last != end || live_start != end + 1 ||
		    live_last != end)
			return -EBADMSG;
	} else if (active_last < active_start ||
		   live_start < active_start || live_start > active_last ||
		   live_last < live_start || live_last > end) {
		return -EBADMSG;
	}
	ret = sha256(pre + active_start * 4,
		     (end + 1 - active_start) * 4, NULL, 0,
		     digest, hash_context);
	if (ret || cib1_digest_field_equals(descriptor, "suffix_sha256", digest))
		return -EBADMSG;
	observed = (unsigned int)end + 1;
	for (row = (unsigned int)start; row <= end; ++row) {
		unsigned int word = cib1_le32(pre + row * 4);

		if (word != 0xffffffffU && (word & 0x20U)) {
			observed = row;
			break;
		}
	}
	if (observed != active_start)
		return -EBADMSG;
	result->start = (unsigned int)start;
	result->end = (unsigned int)end;
	result->active_start = (unsigned int)active_start;
	result->active_last = (unsigned int)active_last;
	result->live_start = (unsigned int)live_start;
	result->live_last = (unsigned int)live_last;
	return 0;
}

static int cib1_iff_record_length(unsigned int first)
{
	unsigned int opcode;

	if (first == 0xffffffffU || first == 0 || first == 0x20U)
		return 1;
	if (!(first & 0x20U))
		return -EBADMSG;
	opcode = first & 0x1fU;
	if (opcode == 0)
		return 1;
	if (opcode == 0x1b || opcode == 0x1c)
		return 3;
	if (opcode == 0x1d)
		return 2;
	if (opcode == 0x1e)
		return 1;
	return -EBADMSG;
}

static bool cib1_iff_active(unsigned int first)
{
	return first != 0xffffffffU && first != 0 &&
		(first & 0x20U) && (first & 0x1fU);
}

static int cib1_iff_validate_stream(const unsigned char *image,
				     const struct cib1_iff_descriptor *descriptor)
{
	unsigned int row = descriptor->active_start, last_active = descriptor->end;
	bool saw_active = false, saw_live_start = false, saw_live_last = false;
	int length;

	while (row <= descriptor->end) {
		unsigned int first = cib1_le32(image + row * 4);

		length = cib1_iff_record_length(first);
		if (length < 0 || (unsigned int)length >
		    descriptor->end + 1 - row)
			return -EBADMSG;
		if (cib1_iff_active(first)) {
			saw_active = true;
			last_active = row + (unsigned int)length - 1;
			if (row == descriptor->live_start)
				saw_live_start = true;
			if (last_active > descriptor->live_last)
				return -EBADMSG;
		}
		if (row + (unsigned int)length - 1 == descriptor->live_last)
			saw_live_last = true;
		row += (unsigned int)length;
	}
	if (descriptor->active_last != last_active)
		return -EBADMSG;
	if (descriptor->active_start <= descriptor->end &&
	    ((saw_active && !saw_live_start) || !saw_live_last ||
	     descriptor->active_start != descriptor->live_start))
		return -EBADMSG;
	return 0;
}

static int cib1_iff_effective(const unsigned char *image,
			      unsigned int first_row, unsigned int last_row,
			      unsigned int address, unsigned int *known,
			      unsigned int *value)
{
	unsigned int row = first_row, word, opcode, record_address;
	int length;

	*known = 0;
	*value = 0;
	while (row <= last_row) {
		word = cib1_le32(image + row * 4);
		length = cib1_iff_record_length(word);
		if (length < 0 || (unsigned int)length > last_row + 1 - row)
			return -EBADMSG;
		opcode = word & 0x1fU;
		if (cib1_iff_active(word) &&
		    (opcode == 0x1b || opcode == 0x1c || opcode == 0x1d)) {
			record_address = ((word >> 6) & 0x3fffffU) << 2;
			if (record_address == address && opcode == 0x1d) {
				*known = 0xffffffffU;
				*value = cib1_le32(image + (row + 1) * 4);
			} else if (record_address == address && opcode == 0x1c) {
				unsigned int and_mask = cib1_le32(image + (row + 1) * 4);
				unsigned int or_mask = cib1_le32(image + (row + 2) * 4);

				*known = (*known & and_mask) |
					 (~and_mask) | or_mask;
				*value = (*value & and_mask) | or_mask;
			}
		}
		row += (unsigned int)length;
	}
	return 0;
}

static int cib1_iff_intent(struct cib1_span intents, unsigned int index,
			   unsigned int *command, unsigned int *address,
			   unsigned int *value, struct cib1_span *intent_id)
{
	struct cib1_span item, operation, target;
	int ret = cib1_array_item(intents, index, &item);

	if (ret || CIB1_EXACT(item, "intent_id", "operation", "target_id",
			      "value") ||
	    cib1_get_text(item, "operation", &operation) ||
	    !cib1_text_equals(operation, "write-dword") ||
	    cib1_get_text(item, "target_id", &target) ||
	    cib1_get_text(item, "intent_id", intent_id) ||
	    cib1_get_hex32(item, "value", value))
		return -EBADMSG;
	if (cib1_text_equals(target, "FEAT_OVR_SM_SPD")) {
		*address = 0x0082381cU;
		if (*value != 0x88888888U)
			return -EBADMSG;
	} else if (cib1_text_equals(target, "FEAT_OVR_SM_SPD_1")) {
		*address = 0x00823820U;
		if (*value != 8)
			return -EBADMSG;
	} else {
		return -EBADMSG;
	}
	*command = ((*address >> 2) << 6) | 0x3dU;
	return 0;
}

static int cib1_iff_reserve(struct cib1_span transaction,
			    unsigned int *reserve)
{
	struct cib1_span policy;
	static const char *const keys[] = {
		"correction_rows", "ff_future_rows", "recovery_rows"
	};
	unsigned int index;
	unsigned long long value, total = 0;
	int ret = cib1_map_get(transaction, "reserve_policy", &policy);

	if (ret || CIB1_EXACT(policy, "correction_rows", "ff_future_rows",
			      "recovery_rows"))
		return -EBADMSG;
	for (index = 0; index < 3; ++index) {
		ret = cib1_get_u64(policy, keys[index], &value);
		if (ret || value > 512)
			return -EBADMSG;
		total += value;
	}
	*reserve = (unsigned int)total;
	return 0;
}

/* Retain offsets instead of 16-byte spans so a caller with a complete MAIN
 * image does not put another 4 KiB on a kernel task stack. Each offset came
 * from cib1_get_text within the already checked immutable typed array. */
static int cib1_iff_check_unique_ids(struct cib1_span intents,
				     const unsigned int seen[256],
				     unsigned int index,
				     struct cib1_span intent_id)
{
	unsigned int prior;

	for (prior = 0; prior < index; ++prior) {
		const unsigned char *text;
		unsigned int length;

		if (seen[prior] < 5 || seen[prior] >= intents.length)
			return -EBADMSG;
		text = intents.data + seen[prior];
		length = cib1_le32(text - 4);
		if (length > intents.length - seen[prior])
			return -EBADMSG;
		if (length == intent_id.length &&
		    !memcmp(text, intent_id.data, length))
			return -EBADMSG;
	}
	return 0;
}

static int cib1_check_iff_prefix(struct cib1_span intents,
				 unsigned int count, unsigned int reserve,
				 const struct cib1_iff_descriptor *descriptor,
				 const unsigned char *pre,
				 const unsigned char *post)
{
	struct cib1_span id;
	unsigned int seen_ids[256];
	unsigned int row, index, command, address, value, known, effective;
	unsigned int final_start, frontier;
	int ret;

	if (count > (descriptor->active_start - descriptor->start) / 2)
		return -EBADMSG;
	final_start = descriptor->active_start - count * 2;
	frontier = descriptor->start;
	for (row = descriptor->start; row < final_start; ++row)
		if (cib1_le32(pre + row * 4))
			frontier = row + 1;
	if (final_start - frontier < reserve)
		return -EBADMSG;
	for (row = final_start; row < descriptor->active_start; ++row)
		if (cib1_le32(pre + row * 4))
			return -EBADMSG;
	for (row = 0; row < 512; ++row)
		if ((row < final_start || row >= descriptor->active_start) &&
		    cib1_le32(pre + row * 4) != cib1_le32(post + row * 4))
			return -EBADMSG;
	for (index = 0; index < count; ++index) {
		ret = cib1_iff_intent(intents, index, &command, &address,
					&value, &id);
		if (ret || cib1_iff_check_unique_ids(intents, seen_ids, index, id))
			return -EBADMSG;
		seen_ids[index] = (unsigned int)(id.data - intents.data);
		ret = cib1_iff_effective(pre, descriptor->live_start,
					 descriptor->live_last, address, &known,
					 &effective);
		if (ret || (known == 0xffffffffU && effective == value))
			return -EBADMSG;
		if (cib1_le32(post + (final_start + 2 * index) * 4) != command ||
		    cib1_le32(post + (final_start + 2 * index + 1) * 4) != value)
			return -EBADMSG;
	}
	for (index = 0; index < count; ++index) {
		ret = cib1_iff_intent(intents, index, &command, &address,
					&value, &id);
		if (ret)
			return ret;
		ret = cib1_iff_effective(post, final_start,
					 descriptor->live_last, address, &known,
					 &effective);
		if (ret || known != 0xffffffffU || effective != value)
			return -EBADMSG;
	}
	return 0;
}

static int cib1_check_iff_empty(struct cib1_span intents,
				unsigned int count, unsigned int reserve,
				const struct cib1_iff_descriptor *descriptor,
				const unsigned char *pre,
				const unsigned char *post)
{
	struct cib1_span id;
	unsigned int seen_ids[256];
	struct cib1_iff_descriptor final_descriptor = *descriptor;
	unsigned int row, index, command, address, value, old, expected;
	unsigned int last_active = 0;
	unsigned int immutable_frontier, final_frontier;
	int cursor, start, minimum, final_start;
	int ret;

	if (count > (descriptor->end + 1 - descriptor->start) / 2)
		return -EBADMSG;
	/* The empty grammar may still have physical null/invalidated markers.
	 * Reject any active command and reproduce the Python allocator's reverse
	 * two-word placement and monotonic invalidation, one row at a time. */
	for (row = descriptor->active_start; row <= descriptor->end;) {
		int length;

			old = cib1_le32(pre + row * 4);
			length = cib1_iff_record_length(old);
			if (length < 0 || cib1_iff_active(old))
				return -EBADMSG;
			row += (unsigned int)length;
	}
	immutable_frontier = descriptor->start;
	for (row = descriptor->start; row < descriptor->active_start; ++row)
		if (cib1_le32(pre + row * 4))
			immutable_frontier = row + 1;
	minimum = (int)(immutable_frontier + reserve);
	for (index = 0; index < count; ++index) {
		ret = cib1_iff_intent(intents, index, &command, &address,
					&value, &id);
		if (ret || cib1_iff_check_unique_ids(intents, seen_ids, index, id))
			return -EBADMSG;
		seen_ids[index] = (unsigned int)(id.data - intents.data);
	}
	cursor = (int)descriptor->end;
	for (index = count; index > 0; --index) {
		ret = cib1_iff_intent(intents, index - 1, &command, &address,
					&value, &id);
		if (ret)
			return ret;
		for (;;) {
			start = cursor - 1;
			if (start < minimum)
				return -EBADMSG;
			if (!(cib1_le32(pre + start * 4) & ~command) &&
			    !(cib1_le32(pre + cursor * 4) & ~value)) {
				if (cib1_le32(post + start * 4) != command ||
				    cib1_le32(post + cursor * 4) != value)
					return -EBADMSG;
				if (index == count)
					last_active = (unsigned int)cursor;
				cursor = start - 1;
				break;
			}
			old = cib1_le32(pre + cursor * 4);
			expected = old && old != 0xffffffffU ?
					   0xffffffffU : old;
			if (cib1_le32(post + cursor * 4) != expected)
				return -EBADMSG;
			--cursor;
		}
	}
	final_start = cursor + 1;
	for (row = 0; row < (unsigned int)final_start; ++row) {
		old = cib1_le32(pre + row * 4);
		expected = row >= descriptor->active_start && old &&
			   old != 0xffffffffU ? 0xffffffffU : old;
		if (cib1_le32(post + row * 4) != expected)
			return -EBADMSG;
	}
	for (row = descriptor->end + 1; row < 512; ++row)
		if (cib1_le32(post + row * 4) != cib1_le32(pre + row * 4))
			return -EBADMSG;
	final_frontier = descriptor->start;
	for (row = descriptor->start; row < (unsigned int)final_start; ++row)
		if (cib1_le32(post + row * 4))
			final_frontier = row + 1;
	if ((unsigned int)final_start - final_frontier < reserve)
		return -EBADMSG;
	final_descriptor.active_start = (unsigned int)final_start;
	final_descriptor.active_last = last_active;
	final_descriptor.live_start = (unsigned int)final_start;
	final_descriptor.live_last = last_active;
	if (cib1_iff_validate_stream(post, &final_descriptor))
		return -EBADMSG;
	return 0;
}

static int cib1_check_iff_retarget(struct cib1_span intents,
				   unsigned int count,
				   const struct cib1_iff_descriptor *descriptor,
				   const unsigned char *pre,
				   const unsigned char *post)
{
	const unsigned int source_addr = 0x00122634U;
	const unsigned int target_addr = 0x0013affcU;
	const unsigned int source_command = (source_addr >> 2 << 6) | 0x3dU;
	const unsigned int target_command = (target_addr >> 2 << 6) | 0x3dU;
	struct cib1_span item, policy, id;
	unsigned int row, source_row = 512, matches = 0, target_matches = 0;
	unsigned int known, effective, address, word;
	int length, ret;

	if (count != 1 || cib1_array_item(intents, 0, &item) ||
	    CIB1_EXACT(item, "intent_id", "policy_id") ||
	    cib1_get_text(item, "policy_id", &policy) ||
	    !cib1_text_equals(policy, "P2P_PRIV_FROM_FACTORY_TRAP13") ||
	    cib1_get_text(item, "intent_id", &id))
		return -EBADMSG;
	for (row = descriptor->active_start; row <= descriptor->end;) {
		word = cib1_le32(pre + row * 4);
		length = cib1_iff_record_length(word);
		if (length < 0 || (unsigned int)length >
		    descriptor->end + 1 - row)
			return -EBADMSG;
		if (cib1_iff_active(word) && (word & 0x1fU) == 0x1dU) {
			address = ((word >> 6) & 0x3fffffU) << 2;
			if (address == source_addr && word == source_command &&
			    cib1_le32(pre + (row + 1) * 4) == 8) {
				++matches;
				source_row = row;
			}
			if (address == target_addr)
				++target_matches;
		}
		row += (unsigned int)length;
	}
	if (matches != 1 || target_matches ||
	    source_row < descriptor->live_start ||
	    source_row + 1 > descriptor->live_last ||
	    (source_command & ~target_command) || (8U & ~0xffffffffU))
		return -EBADMSG;
	for (row = 0; row < 512; ++row) {
		unsigned int expected = cib1_le32(pre + row * 4);

		if (row == source_row)
			expected = target_command;
		else if (row == source_row + 1)
			expected = 0xffffffffU;
		if (expected != cib1_le32(post + row * 4))
			return -EBADMSG;
	}
	ret = cib1_iff_effective(post, descriptor->live_start,
				 descriptor->live_last, target_addr, &known,
				 &effective);
	if (ret || known != 0xffffffffU || effective != 0xffffffffU)
		return -EBADMSG;
	return 0;
}

/* Current typed policies are two exact write-dword values and one named
 * monotonic retarget. This verifies image effects and observed boundaries,
 * but not Python's complete typed-result JSON digest. */
static int cib1_check_iff(struct cib1_span transaction,
			  const unsigned char *core, enum xray_cib1_kind kind,
			  xray_cib1_sha256_fn sha256, void *hash_context)
{
	const unsigned char *pre = core + CIB1_IMAGE_OFFSET;
	const unsigned char *post = pre + CIB1_MAIN_BYTES;
	struct cib1_iff_descriptor descriptor;
	struct cib1_span intents;
	unsigned int count, reserve = 0;
	int ret;

	if (kind == XRAY_CIB1_KIND_IFF_RETARGET) {
		if (CIB1_EXACT(transaction, "descriptor", "grammar", "intents",
			       "kind"))
			return -EBADMSG;
	} else if (CIB1_EXACT(transaction, "descriptor", "grammar", "intents",
				 "kind", "reserve_policy")) {
		return -EBADMSG;
	}
	ret = cib1_iff_descriptor(transaction, core, sha256,
				  hash_context, &descriptor);
	if (ret || cib1_get_array(transaction, "intents", &intents, &count) ||
	    !count || count > 256)
		return -EBADMSG;
	if (kind != XRAY_CIB1_KIND_IFF_RETARGET &&
	    cib1_iff_reserve(transaction, &reserve))
		return -EBADMSG;
	ret = cib1_iff_validate_stream(pre, &descriptor);
	if (ret)
		return ret;
	if (kind == XRAY_CIB1_KIND_IFF_PREFIX)
		ret = cib1_check_iff_prefix(intents, count, reserve,
					    &descriptor, pre, post);
	else if (kind == XRAY_CIB1_KIND_IFF_EMPTY)
		ret = cib1_check_iff_empty(intents, count, reserve,
					   &descriptor, pre, post);
	else if (kind == XRAY_CIB1_KIND_IFF_RETARGET)
		ret = cib1_check_iff_retarget(intents, count, &descriptor,
					      pre, post);
	else
		return -EBADMSG;
	return ret;
}

static int cib1_check_document_fields(struct cib1_span document,
				       const unsigned char *core,
				       enum xray_cib1_kind *kind)
{
	static const struct {
		const char *kind;
		const char *grammar;
		enum xray_cib1_kind enum_kind;
	} grammars[] = {
		{ "ff-append", "xray-blank-row-ff-append-v1", XRAY_CIB1_KIND_FF },
		{ "fpf-columns", "xray-typed-fpf-columns-v1", XRAY_CIB1_KIND_FPF },
		{ "iff-prefix", "xray-typed-iff-prefix-v1", XRAY_CIB1_KIND_IFF_PREFIX },
		{ "iff-retarget", "xray-typed-iff-retarget-v1", XRAY_CIB1_KIND_IFF_RETARGET },
		{ "iff-empty-initialize", "xray-typed-iff-replacement-v1", XRAY_CIB1_KIND_IFF_EMPTY },
	};
	struct cib1_span field, proofs, post_state;
	struct cib1_span transaction_kind, transaction_grammar;
	unsigned int index;
	int ret;

	ret = CIB1_FIELD(document, &field, "schema");
	if (ret || cib1_string_equals(field, "170hx-xray-cold-intent-v3"))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "canonicalization");
	if (ret || cib1_string_equals(field, "xray-ascii-integer-json-v1"))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "execution_authorized");
	if (ret || field.length != 1 || field.data[0] != 1)
		return -EBADMSG;
	ret = CIB1_FIELD(document, &transaction_kind, "transaction", "kind");
	if (ret)
		return ret;
	ret = CIB1_FIELD(document, &transaction_grammar, "transaction", "grammar");
	if (ret)
		return ret;
	for (index = 0; index < sizeof(grammars) / sizeof(grammars[0]); ++index)
		if (!cib1_string_equals(transaction_kind, grammars[index].kind) &&
		    !cib1_string_equals(transaction_grammar, grammars[index].grammar))
			break;
	if (index == sizeof(grammars) / sizeof(grammars[0]))
		return -EBADMSG;
	*kind = grammars[index].enum_kind;
	ret = CIB1_FIELD(document, &field, "intent", "transaction_kind");
	if (ret || cib1_string_equals(field, grammars[index].kind))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "intent", "operation_grammar");
	if (ret || cib1_string_equals(field, grammars[index].grammar))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "campaign", "epoch_index");
	if (ret || cib1_field_u64(field, cib1_le32(core + 120)))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "cold_capture_binding", "size_bytes");
	if (ret || cib1_field_u64(field, cib1_le64(core + 112)))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "cold_capture_binding", "sha256");
	if (ret || cib1_digest_equals(field, core + 80))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "target", "state", "capture_sha256");
	if (ret || cib1_digest_equals(field, core + 80))
		return -EBADMSG;
	if (cib1_pci_equals(document, core, false) ||
	    cib1_pci_equals(document, core, true))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "validity", "not_before_utc");
	if (ret || cib1_utc_seconds_equals(field, cib1_le64(core + 144)))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "validity", "expires_utc");
	if (ret || cib1_utc_seconds_equals(field, cib1_le64(core + 152)))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "authorization_policy", "policy_sha256");
	if (ret || cib1_digest_equals(field, core + 352))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "glitch_constraints", "waveform_profile_sha256");
	if (ret || cib1_digest_equals(field, core + 384))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "glitch_constraints", "adapter_type");
	if (ret || (cib1_string_equals(field, "pico2") &&
	    cib1_string_equals(field, "pico") &&
	    cib1_string_equals(field, "esp32") &&
	    cib1_string_equals(field, "pmbus")))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "programming_binding", "profile_sha256");
	if (ret || cib1_digest_equals(field, core + 416))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "pre_words");
	if (ret || cib1_words_equal(field, core + CIB1_IMAGE_OFFSET, 512))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "post_words");
	if (ret || cib1_words_equal(field, core + CIB1_IMAGE_OFFSET + CIB1_MAIN_BYTES, 512))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "rir", "pre_words");
	if (ret || cib1_words_equal(field, core + CIB1_IMAGE_OFFSET + 2 * CIB1_MAIN_BYTES, 8))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "rir", "post_words");
	if (ret || cib1_words_equal(field, core + CIB1_IMAGE_OFFSET + 2 * CIB1_MAIN_BYTES + CIB1_RIR_BYTES, 8))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "pre_sha256");
	if (ret || cib1_digest_equals(field, core + 160))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "post_sha256");
	if (ret || cib1_digest_equals(field, core + 192))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "rir", "pre_sha256");
	if (ret || cib1_digest_equals(field, core + 224))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "rir", "post_sha256");
	if (ret || cib1_digest_equals(field, core + 256))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "pre_idv2");
	if (ret || cib1_digest_equals(field, core + 288))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "main", "post_idv2");
	if (ret || cib1_digest_equals(field, core + 320))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "target", "state", "main_sha256");
	if (ret || cib1_digest_equals(field, core + 160))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "target", "state", "main_idv2");
	if (ret || cib1_digest_equals(field, core + 288))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "target", "state", "rir_sha256");
	if (ret || cib1_digest_equals(field, core + 224))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "expected_post_state", "main_sha256");
	if (ret || cib1_digest_equals(field, core + 192))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "expected_post_state", "rir_sha256");
	if (ret || cib1_digest_equals(field, core + 256))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "expected_post_state", "main_idv2");
	if (ret || cib1_digest_equals(field, core + 320))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "runtime_requirements", "required_dsov");
	if (ret || cib1_field_u64(field, 0))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "runtime_requirements", "required_crc_status");
	if (ret || cib1_field_u64(field, 0x55))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &field, "planes", "rir", "required_unchanged");
	if (ret || field.length != 1 || field.data[0] != 2)
		return -EBADMSG;
	ret = CIB1_FIELD(document, &proofs, "proofs");
	if (ret || CIB1_EXACT(proofs, "complete_image_replay",
		       "cross_plane_isolation", "semantic_validator_sha256",
		       "storage_policy_sha256", "transaction_result_sha256") ||
	    cib1_true_field(proofs, "complete_image_replay") ||
	    cib1_true_field(proofs, "cross_plane_isolation") ||
	    cib1_map_get(proofs, "transaction_result_sha256", &field) ||
	    cib1_digest_format(field))
		return -EBADMSG;
	ret = CIB1_FIELD(document, &post_state, "expected_post_state");
	if (ret || cib1_true_field(post_state, "functional_validation_pending") ||
	    cib1_true_field(post_state, "cold_rebase_required"))
		return -EBADMSG;
	return 0;
}

int xray_cib1_parse_structural(const void *data, size_t length,
			       xray_cib1_sha256_fn sha256,
			       const struct xray_cib1_stream_hash_ops *stream,
			       void *hash_context,
			       struct xray_cib1_summary *summary)
{
	const unsigned char *bytes = data;
	const unsigned char *core, *document;
	struct cib1_cursor cursor;
	struct cib1_span span;
	struct xray_cib1_summary result;
	int ret;

	if (summary)
		memset(summary, 0, sizeof(*summary));
	if (!data || !sha256 || !stream || !stream->begin ||
	    !stream->update || !stream->finish || !summary ||
	    length < XRAY_CIB1_HEADER_BYTES + XRAY_CIB1_CORE_BYTES + 1 ||
	    length > XRAY_CIB1_MAX_BYTES)
		return -EINVAL;
	if (memcmp(bytes, "XRAYCIB1", 8) || cib1_le16(bytes + 8) != 1 ||
	    cib1_le16(bytes + 10) != 0 || cib1_le32(bytes + 12) != length ||
	    cib1_le32(bytes + 16) != XRAY_CIB1_CORE_BYTES ||
	    cib1_le32(bytes + 20) !=
		length - XRAY_CIB1_HEADER_BYTES - XRAY_CIB1_CORE_BYTES)
		return -EBADMSG;
	ret = cib1_hash_matches(sha256, hash_context,
				bytes + XRAY_CIB1_HEADER_BYTES,
				length - XRAY_CIB1_HEADER_BYTES,
				NULL, 0, bytes + 24);
	if (ret)
		return ret;
	core = bytes + XRAY_CIB1_HEADER_BYTES;
	ret = cib1_check_core(core, sha256, hash_context);
	if (ret)
		return ret;
	document = core + XRAY_CIB1_CORE_BYTES;
	cursor.data = document;
	cursor.length = length - XRAY_CIB1_HEADER_BYTES - XRAY_CIB1_CORE_BYTES;
	cursor.position = 0;
	cursor.nodes = 0;
	if (document[0] != 6)
		return -EBADMSG;
	ret = cib1_scan_value(&cursor, 0);
	if (ret)
		return ret;
	if (cursor.position != cursor.length)
		return -EBADMSG;
	ret = cib1_check_source_json(document, cursor.length, core + 48,
				     stream, hash_context);
	if (ret)
		return ret;
	span.data = document;
	span.length = cursor.length;
	memset(&result, 0, sizeof(result));
	ret = cib1_check_document_fields(span, core, &result.kind);
	if (ret)
		return ret;
	if (result.kind == XRAY_CIB1_KIND_FF ||
	    result.kind == XRAY_CIB1_KIND_FPF ||
	    result.kind == XRAY_CIB1_KIND_IFF_PREFIX ||
	    result.kind == XRAY_CIB1_KIND_IFF_RETARGET ||
	    result.kind == XRAY_CIB1_KIND_IFF_EMPTY) {
		struct cib1_span transaction;

		ret = CIB1_FIELD(span, &transaction, "transaction");
		if (ret)
			return ret;
		if (result.kind == XRAY_CIB1_KIND_FF)
			ret = cib1_check_ff(transaction, core);
		else if (result.kind == XRAY_CIB1_KIND_FPF)
			ret = cib1_check_fpf(transaction, core);
		else
			ret = cib1_check_iff(transaction, core, result.kind,
					     sha256, hash_context);
		if (ret)
			return ret;
	}
	result.epoch_index = cib1_le32(core + 120);
	result.binary_bytes = length;
	result.document_bytes = cursor.length;
	memcpy(result.source_json_sha256, core + 48, 32);
	memcpy(result.main_pre_sha256, core + 160, 32);
	memcpy(result.main_post_sha256, core + 192, 32);
	memcpy(result.rir_sha256, core + 224, 32);
	*summary = result;
	return 0;
}
