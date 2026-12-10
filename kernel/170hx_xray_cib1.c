// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Hardware-inert XRAYCIB1 structural and integrity parser.
 *
 * This is deliberately not linked to any XRAY ioctl, PCI owner, or OTP path.
 * It does not verify approvals, a trust root, typed replay, or physical facts.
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
	struct cib1_span field, transaction_kind, transaction_grammar;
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
