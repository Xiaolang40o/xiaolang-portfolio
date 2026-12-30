#!/usr/bin/env python3
"""JSON Schema validator (2020-12 subset) - stdlib only.

Supports: type (incl. list, 1.0 counts as integer), enum/const (deep JSON
equality, bool distinct from int), required, properties, patternProperties,
additionalProperties (bool or schema, pattern-aware), propertyNames,
dependentRequired, dependentSchemas, items (2020-12 semantics; legacy tuple
list also accepted), prefixItems, contains + minContains/maxContains,
minItems/maxItems, uniqueItems (deep equality), minimum/maximum,
exclusiveMinimum/exclusiveMaximum, multipleOf (Decimal-exact),
minLength/maxLength, pattern, minProperties/maxProperties,
allOf/anyOf/oneOf/not, if/then/else,
$ref with base-URI scoping (nested $id, $anchor, JSON Pointer, legacy
id), $dynamicRef/$dynamicAnchor, external-schema registry, ECMA-262
pattern semantics (ASCII \d/\w, \p{...}),
format as ASSERTION with strict checks: date, time, date-time, duration,
email, idn-email, hostname, idn-hostname, ipv4, ipv6, uri, uri-reference,
iri, iri-reference, uuid, regex, json-pointer, relative-json-pointer,
uri-template. Unknown format values are reported (unsupported-format),
never silently ignored. Unknown keywords
are reported as unsupported-keyword rather than silently skipped --
deliberate deviation from the spec's ignore-unknown rule, so callers can
tell "validated" from "not checked". Annotation keywords
(title/description/default/examples/$schema/$id/$comment/$anchor/$vocabulary)
are ignored. Errors carry JSON-pointer-like paths.
"""
import ipaddress, json, re, sys, unicodedata
from fractions import Fraction
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit, urljoin, unquote

@dataclass
class ValidationError:
    path: str
    message: str
    rule: str = ""
    def __str__(self):
        return f"{self.path or '$'}: {self.message}" + (f" [{self.rule}]" if self.rule else "")

def _type_of(v):
    if v is None: return "null"
    if isinstance(v, bool): return "boolean"
    if isinstance(v, bool): return "boolean"
    if isinstance(v, int): return "integer"
    if isinstance(v, Decimal):
        return "integer" if v == v.to_integral_value() else "number"
    if isinstance(v, float): return "integer" if v.is_integer() else "number"
    if isinstance(v, str): return "string"
    if isinstance(v, list): return "array"
    if isinstance(v, dict): return "object"
    return "unknown"

def _type_ok(v, t):
    actual = _type_of(v)
    if t == "number" and actual == "integer": return True
    return actual == t

def _json_equal(a, b):
    """JSON equality: 1 == 1.0, but true != 1; deep for arrays/objects."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        return Decimal(str(a)) == Decimal(str(b)) if not isinstance(a, Decimal) \
            and not isinstance(b, Decimal) else a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_json_equal(a[k], b[k]) for k in a)
    return a == b


# ---------------- ECMA-262 regex -> Python re ----------------
_PROP_CATEGORIES = {
    "letter": "L", "l": "L", "digit": "Nd", "nd": "Nd", "number": "N",
    "n": "N", "mark": "M", "m": "M", "punctuation": "P", "p": "P",
    "symbol": "S", "s": "S", "separator": "Z", "z": "Z", "other": "C",
    "c": "C", "alphabetic": "L", "alpha": "L",
}
_prop_class_cache = {}
def _unicode_prop_class(name):
    key = name.strip().lower().replace("_", "").replace(" ", "")
    cat = _PROP_CATEGORIES.get(key)
    if cat is None and len(key) == 2 and key[0].isalpha():
        cat = key[0].upper() + key[1].lower()
    if cat is None:
        raise re.error(f"unsupported unicode property {name!r}")
    if cat not in _prop_class_cache:
        ranges, start, prev = [], None, None
        for cp in range(0x110000):
            match = unicodedata.category(chr(cp)).startswith(cat)
            if match and start is None:
                start = prev = cp
            elif match:
                prev = cp
            elif start is not None:
                ranges.append((start, prev)); start = None
        if start is not None:
            ranges.append((start, prev))
        body = "".join(
            f"\\U{a:08x}" if a == b else f"\\U{a:08x}-\\U{b:08x}"
            for a, b in ranges)
        _prop_class_cache[cat] = body
    return _prop_class_cache[cat]

_ECMA_WS = r"\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
def _ecma_to_python(pat):
    """Translate ECMA-262 (unicode mode) regex syntax to Python re.

    ASCII-only \\d\\w, ECMA \\s set, . excludes all line terminators,
    $ is end-of-input only, \\cX control escapes, \\p{...} properties,
    (?<name>...) / \\k<name>, empty classes [] and [^].
    Raises re.error for Python-only or invalid constructs.
    """
    if not isinstance(pat, str):
        raise re.error("pattern is not a string")
    out, i, n, in_class = [], 0, len(pat), False
    while i < n:
        c = pat[i]
        if c == "\\" and i + 1 < n:
            e = pat[i + 1]
            if e in "pP" and i + 2 < n and pat[i + 2] == "{":
                j = pat.find("}", i + 3)
                if j < 0: raise re.error("unterminated \\p{")
                body = _unicode_prop_class(pat[i + 3:j])
                if in_class:
                    if e == "P": raise re.error("\\P inside class unsupported")
                    out.append(body)
                else:
                    out.append("[" + ("^" if e == "P" else "") + body + "]")
                i = j + 1; continue
            if e == "c" and i + 2 < n and pat[i + 2].isalpha() and pat[i + 2].isascii():
                out.append(re.escape(chr(ord(pat[i + 2].upper()) % 32)))
                i += 3; continue
            if e == "k" and i + 2 < n and pat[i + 2] == "<":
                j = pat.find(">", i + 3)
                if j < 0: raise re.error("unterminated \\k<")
                out.append(f"(?P={pat[i + 3:j]})"); i = j + 1; continue
            simple = {"d": "[0-9]", "D": "[^0-9]", "w": "[A-Za-z0-9_]",
                      "W": "[^A-Za-z0-9_]", "s": f"[{_ECMA_WS}]",
                      "S": f"[^{_ECMA_WS}]"}
            if e in simple and not in_class:
                out.append(simple[e]); i += 2; continue
            if in_class and e in "dws":
                out.append({"d": "0-9", "w": "A-Za-z0-9_",
                            "s": _ECMA_WS}[e]); i += 2; continue
            if e == "a":
                raise re.error("\\a is not a valid ECMA-262 escape")
            out.append(pat[i:i + 2]); i += 2; continue
        if not in_class and c == "[":
            if pat.startswith("[]", i):
                out.append(r"[^\s\S]"); i += 2; continue
            if pat.startswith("[^]", i):
                out.append(r"[\s\S]"); i += 3; continue
            in_class = True; out.append(c); i += 1; continue
        if in_class and c == "]":
            in_class = False; out.append(c); i += 1; continue
        if not in_class and c == ".":
            out.append(r"[^\n\r\u2028\u2029]"); i += 1; continue
        if not in_class and c == "$":
            out.append(r"\Z"); i += 1; continue
        if not in_class and pat.startswith("(?<", i) and \
                not pat.startswith(("(?<=", "(?<!"), i):
            j = pat.find(">", i + 3)
            if j < 0: raise re.error("unterminated group name")
            out.append(f"(?P<{pat[i + 3:j]}>"); i = j + 1; continue
        if not in_class and (pat.startswith(("(?P<", "(?P=", "(?#"), i)
                             or re.match(r"\(\?[aiLmsux]+[):]", pat[i:])):
            raise re.error("Python-specific regex syntax is not ECMA-262")
        out.append(c); i += 1
    return "".join(out)

_compile_cache = {}
def _compile_ecma(pat):
    if pat not in _compile_cache:
        _compile_cache[pat] = re.compile(_ecma_to_python(pat))
    return _compile_cache[pat]

# ---------------- strict format checks ----------------
def _valid_date(s):
    m = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", s)
    if not m: return False
    try:
        date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return True
    except ValueError:
        return False

def _valid_time(s):
    m = re.fullmatch(r"([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})", s)
    if not m: return False
    h, mi, sec = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if h > 23 or mi > 59 or sec > 60:  # 60 = leap second
        return False
    off = m.group(5)
    offset_min = 0
    if off not in ("Z", "z"):
        oh, om = int(off[1:3]), int(off[4:6])
        if oh > 23 or om > 59: return False
        offset_min = (oh * 60 + om) * (1 if off[0] == "+" else -1)
    if sec == 60:
        # leap second only at 23:59:60 UTC
        if (h * 60 + mi - offset_min) % 1440 != 23 * 60 + 59:
            return False
    return True

def _valid_datetime(s):
    m = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})[Tt]([0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:[Zz]|[+-][0-9]{2}:[0-9]{2}))", s)
    return bool(m) and _valid_date(m.group(1)) and _valid_time(m.group(2))

def _valid_duration(s):
    # RFC 3339 appendix A duration grammar (no fractional parts)
    m = re.fullmatch(
        r"P(?:([0-9]+)Y)?(?:([0-9]+)M)?(?:([0-9]+)D)?"
        r"(?:T(?:([0-9]+)H)?(?:([0-9]+)M)?(?:([0-9]+)S)?)?"
        r"|P([0-9]+)W", s)
    if not m:
        return False
    y, mo, d, h, mi, sec, w = m.groups()
    if w is not None:
        return True
    if not any((y, mo, d, h, mi, sec)):
        return False
    if s.endswith("T"):
        return False
    if y and d and not mo:
        return False
    if h and sec and not mi:
        return False
    return True

_EMAIL_LOCAL = r"[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]+(?:\.[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]+)*"
# RFC 5892 CONTEXTJ / exceptions (subset, stdlib-only)
_IDN_PVALID_EXCEPTIONS = set("ßς་〇۽۾")
_IDN_DISALLOWED_EXCEPTIONS = set("ـ〮")
def _idn_label_ok(label):
    """Validate one U-label (already NFC, separators split)."""
    if not label or label[0] == "-" or label[-1] == "-":
        return False
    if label[2:4] == "--":
        return False
    if unicodedata.category(label[0]).startswith("M"):
        return False
    if unicodedata.bidirectional(label[0]) == "AN":
        return False
    if any(c in _IDN_DISALLOWED_EXCEPTIONS for c in label):
        return False
    # Arabic-Indic and Extended Arabic-Indic digits must not mix
    if any("\u0660" <= c <= "\u0669" for c in label) and \
       any("\u06f0" <= c <= "\u06f9" for c in label):
        return False
    for i, c in enumerate(label):
        prev = label[i - 1] if i else ""
        nxt = label[i + 1] if i + 1 < len(label) else ""
        if c == "\u00b7":  # MIDDLE DOT: only between l's
            if prev != "l" or nxt != "l": return False
        elif c == "\u0375":  # Greek KERAIA: followed by Greek
            if not nxt or not ("Ͱ" <= nxt <= "Ͽ" or "ἀ" <= nxt <= "῿"):
                return False
        elif c in ("׳", "״"):  # Hebrew GERESH/GERSHAYIM: preceded by Hebrew
            if not ("א" <= prev <= "ת"): return False
        elif c == "・":  # KATAKANA MIDDLE DOT: needs Hiragana/Katakana/Han
            if not any(("ぁ" <= x <= "ゟ") or ("ァ" <= x <= "ヿ")
                       or ("一" <= x <= "鿿") for x in label if x != c):
                return False
        elif c in ("‍", "‌"):  # ZWJ/ZWNJ: after Virama, or ZWNJ joining context
            if prev and unicodedata.name(prev, "").endswith("VIRAMA"):
                pass
            elif c == "‌" and prev and nxt and \
                    any(0x600 <= ord(x) <= 0x6FF or 0x750 <= ord(x) <= 0x77F
                        for x in (prev, nxt)):
                pass
            else:
                return False
        elif c in _IDN_PVALID_EXCEPTIONS or c == "-":
            pass
        elif unicodedata.category(c)[0] == "M":
            pass  # combining marks (incl. virama) after first char
        elif not (c.isalnum() and unicodedata.category(c)[0] in "LN"):
            return False
    # basic bidi: RTL letters must not mix with LTR letters; digit-first
    # label containing RTL is invalid
    has_rtl = any(unicodedata.bidirectional(c) in ("R", "AL") for c in label)
    has_ltr = any(unicodedata.bidirectional(c) == "L" for c in label)
    if has_rtl and has_ltr:
        return False
    if has_rtl and label[0].isdigit():
        return False
    if has_rtl and any(unicodedata.bidirectional(c) == "EN" for c in label) \
            and any(unicodedata.bidirectional(c) == "AN" for c in label):
        return False
    return True

def _a_label_ok(label):
    """Validate an xn-- A-label by decoding to its U-label."""
    body = label[4:]
    if not body:
        return False
    try:
        u = body.encode("ascii").decode("punycode")
    except (UnicodeError, ValueError):
        return False
    if not any(ord(c) > 127 for c in u):
        return False
    # round-trip: re-encoding must reproduce the A-label (case-insensitive)
    try:
        if u.encode("punycode").decode("ascii").lower() != body.lower():
            return False
    except (UnicodeError, ValueError):
        return False
    return _idn_label_ok(unicodedata.normalize("NFC", u))

def _valid_hostname(s, idn=False):
    if idn:
        # UTS-46-ish mapping: label separators, fullwidth, ZWSP, NFC
        for sep in ("。", "．", "｡"):
            s = s.replace(sep, ".")
        s = unicodedata.normalize("NFKC", s.replace("​", ""))
        s = unicodedata.normalize("NFC", s)
    if not s or len(s) > 253 or s.endswith(".") or s.startswith("."):
        return False
    for label in s.split("."):
        if not (1 <= len(label) <= 63):
            return False
        if label.lower().startswith("xn--"):
            if not _a_label_ok(label):
                return False
        elif idn:
            if len(label.encode("utf-8")) > 63 and \
               len(("xn--" + label.encode("punycode").decode("ascii"))) > 63:
                return False
            if not _idn_label_ok(label):
                return False
        else:
            if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?", label):
                return False
    if not idn and re.fullmatch(r"[0-9]+", s.split(".")[-1]):
        return False
    if idn:
        labels = s.split(".")
        # bidi domain: if any label is RTL, every label must start with
        # a letter (L/R/AL), not a digit
        def _is_rtl(lab):
            return any(unicodedata.bidirectional(c) in ("R", "AL")
                       for c in lab)
        if any(_is_rtl(l) for l in labels):
            for lab in labels:
                if lab and unicodedata.bidirectional(lab[0]) not in ("L", "R", "AL"):
                    return False
    return True

def _valid_email(s, idn=False):
    # split at the last @ outside a quoted local part
    if s.startswith('"'):
        i, closed = 1, False
        while i < len(s):
            if s[i] == "\\":
                if i + 1 >= len(s) or not (0x20 <= ord(s[i + 1]) <= 0x7e):
                    return False
                i += 2; continue
            if s[i] == '"':
                closed = True; break
            if ord(s[i]) < 0x20 or ord(s[i]) == 0x7f:
                return False
            i += 1
        if not closed or i + 1 >= len(s) or s[i + 1] != "@":
            return False
        local, domain = s[:i + 1], s[i + 2:]
        if len(local) > 64:
            return False
    else:
        if s.count("@") != 1:
            return False
        local, domain = s.split("@")
        if not (1 <= len(local) <= 64):
            return False
        if idn:
            if not re.fullmatch(r"[^\s@.,()<>[\]:;\\\"]+(?:\.[^\s@.,()<>[\]:;\\\"]+)*", local.replace("\x85", "a")):
                return False
        elif not re.fullmatch(_EMAIL_LOCAL, local):
            return False
    if len(s) > 254 or not domain:
        return False
    if domain.startswith("[") and domain.endswith("]"):
        inner = domain[1:-1]
        if inner.lower().startswith("ipv6:"):
            inner = inner[5:]
        try:
            ipaddress.ip_address(inner); return True
        except ValueError:
            return False
    # a domain that looks like an IPv4 address is a valid mail domain
    try:
        ipaddress.IPv4Address(domain); return True
    except ValueError:
        pass
    return _valid_hostname(domain, idn=idn)

def _valid_uri(s, iri=False, reference=False):
    if not s and not reference: return False
    if any(ord(c) <= 0x20 or ord(c) == 0x7F for c in s): return False
    if not iri and any(ord(c) > 0x7E for c in s): return False
    if re.search(r'[<>"{}|\\^`]', s): return False
    # square brackets only inside the authority (IP literal)
    auth = re.search(r"//([^/?#]*)", s)
    outside = s if not auth else s[:auth.start(1)] + s[auth.end(1):]
    if "[" in outside or "]" in outside: return False
    if auth and auth.group(1).count("@") > 1: return False
    if iri:
        # private-use chars allowed only in the query (iprivate)
        before_q = s.split("?", 1)[0]
        if any(0xE000 <= ord(c) <= 0xF8FF or 0xF0000 <= ord(c) <= 0xFFFFD
               or 0x100000 <= ord(c) <= 0x10FFFD for c in before_q):
            return False
    # percent-encoding must be well-formed
    if re.search(r"%(?![0-9A-Fa-f]{2})", s): return False
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):(.*)$", s, re.DOTALL)
    if not m:
        if not reference:
            return False
        if s.startswith("//"):
            authority = re.split(r"[/?#]", s[2:], 1)[0]
            return authority == "" or _valid_authority(authority)
        # colon in first segment of a relative-path reference
        first_seg = re.split(r"[/?#]", s, 1)[0]
        return ":" not in first_seg
    scheme, rest = m.group(1), m.group(2)
    if not rest: return False
    if rest.startswith("//"):
        authority = re.split(r"[/?#]", rest[2:], 1)[0]
        return _valid_authority(authority)
    return True

def _valid_authority(authority):
    if not authority: return False
    if "@" in authority and ("[" in authority.rsplit("@", 1)[0]
                             or "]" in authority.rsplit("@", 1)[0]):
        return False
    hostport = authority.rsplit("@", 1)[-1]
    if hostport.startswith("["):
        end = hostport.find("]")
        if end < 0: return False
        host, tail = hostport[1:end], hostport[end + 1:]
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            return False
    else:
        host, _, port = hostport.partition(":")
        tail = ":" + port if port else ""
        if host and not _valid_hostname(host, idn=True):
            # dotted-numeric reg-name (e.g. 999.999.999.999) is still a
            # structurally valid URI authority
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", host):
                return False
    if tail:
        if not re.fullmatch(r":\d*", tail): return False
        if tail[1:] and int(tail[1:]) > 65535: return False
    return True

def _valid_uuid(s):
    return bool(re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", s))

def _valid_regex(s):
    try:
        _compile_ecma(s); return True
    except re.error:
        pass
    # ECMA allows variable-width lookbehind; Python re does not.
    # Retry with lookbehind bodies neutralised for validity only.
    try:
        relaxed = re.sub(r"\(\?<[=!](?:[^()\\]|\\.|\([^()]*\))*\)",
                         "(?:)", s)
        if relaxed != s:
            _compile_ecma(relaxed); return True
    except re.error:
        pass
    return False

def _valid_json_pointer(s):
    return s == "" or bool(re.fullmatch(r"(?:/(?:[^~/]|~[01])*)+", s))

def _valid_rel_json_pointer(s):
    return bool(re.fullmatch(r"(?:0|[1-9]\d*)(?:#|(?:/(?:[^~/]|~[01])*)*)", s))

def _valid_uri_template(s):
    i = 0
    while i < len(s):
        c = s[i]
        if c == "{":
            j = s.find("}", i)
            if j < 0: return False
            expr = s[i + 1:j]
            varchar = r"(?:[A-Za-z0-9_]|%[0-9A-Fa-f]{2})"
            varname = varchar + r"+(?:\." + varchar + r"+)*"
            if not re.fullmatch(
                    r"[+#./;?&]?" + varname +
                    r"(?::[1-9]\d{0,3}|\*)?"
                    r"(?:," + varname + r"(?::[1-9]\d{0,3}|\*)?)*", expr):
                return False
            i = j + 1
        elif c == "}":
            return False
        else:
            # literal: no controls/space or " < > \ ^ ` { | } ; % must
            # start a percent-encoded triplet
            if ord(c) <= 0x20 or ord(c) == 0x7f or c in '"<>\\^`{|}':
                return False
            if c == "%" and not re.match(r"%[0-9A-Fa-f]{2}", s[i:]):
                return False
            i += 1
    return True

_FORMAT_CHECKS = {
    "date": _valid_date,
    "time": _valid_time,
    "date-time": _valid_datetime,
    "duration": _valid_duration,
    "email": lambda s: _valid_email(s),
    "idn-email": lambda s: _valid_email(s, idn=True),
    "hostname": lambda s: _valid_hostname(s),
    "idn-hostname": lambda s: _valid_hostname(s, idn=True),
    "ipv4": lambda s: _ip_ok(s, 4),
    "ipv6": lambda s: "%" not in s and _ip_ok(s, 6),
    "uri": lambda s: _valid_uri(s),
    "uri-reference": lambda s: _valid_uri(s, reference=True),
    "iri": lambda s: _valid_uri(s, iri=True),
    "iri-reference": lambda s: _valid_uri(s, iri=True, reference=True),
    "uuid": _valid_uuid,
    "regex": _valid_regex,
    "json-pointer": _valid_json_pointer,
    "relative-json-pointer": _valid_rel_json_pointer,
    "uri-template": _valid_uri_template,
}

def _ip_ok(s, version):
    try:
        ip = ipaddress.ip_address(s)
        return ip.version == version
    except ValueError:
        return False

_KNOWN = {"type","enum","const","required","properties","patternProperties",
          "additionalProperties","propertyNames","dependentRequired",
          "dependentSchemas","items","prefixItems","contains","minContains",
          "maxContains","minItems","maxItems","uniqueItems","minimum","maximum",
          "exclusiveMinimum","exclusiveMaximum","multipleOf","minLength",
          "maxLength","pattern","format","minProperties","maxProperties",
          "allOf","anyOf","oneOf","not","if","then","else","$ref","$defs",
          "definitions","additionalItems","dependencies","title","description","default","examples","$schema",
          "$id","$comment","$anchor","$vocabulary","readOnly","writeOnly",
          "deprecated","id","$dynamicRef","$dynamicAnchor","$recursiveRef","$recursiveAnchor","unevaluatedProperties","unevaluatedItems","contentEncoding","contentMediaType","contentSchema"}
# content* are annotation-only unless content vocab asserted; treated as
# known annotations here. unevaluated*/$dynamicRef stay unsupported (flagged).

class Validator:
    def __init__(self, root_schema, external_schemas=None):
        self.root = root_schema
        self.errors = []
        self.resources = {}        # absolute URI (no fragment) -> schema node
        self.anchors = {}          # (resource URI, anchor) -> node
        self.dynamic_anchors = {}  # (resource URI, anchor) -> node
        self._node_base = {}       # id(node) -> base URI in effect at node
        self._node_resource = {}   # id(node) -> resource URI node belongs to
        self._ctx = []             # stack of (base URI, dynamic scope tuple)
        self._ref_stack = []       # (id(target), id(data)) active ref hops
        self.resources[""] = root_schema
        self._index(root_schema, "", "")
        for uri, schema in (external_schemas or {}).items():
            # retrieval URI registers the resource even if its $id differs
            self.resources.setdefault(uri, schema)
            self._index(schema, uri, uri)

    def _index(self, node, base, resource):
        if isinstance(node, dict):
            idv = node.get("$id", node.get("id"))
            if isinstance(idv, str) and idv:
                absolute = urljoin(base, idv) if base else idv
                res, _, frag = absolute.partition("#")
                if frag:
                    # legacy location-independent id: anchor in its resource;
                    # a bare "#foo" does not change the base URI
                    self.anchors[(resource if idv.startswith("#") else res, frag)] = node
                    if not idv.startswith("#"):
                        base, resource = res, res
                        self.resources.setdefault(res, node)
                else:
                    base, resource = res, res
                    self.resources[res] = node
            self._node_base[id(node)] = base
            self._node_resource[id(node)] = resource
            if isinstance(node.get("$anchor"), str):
                self.anchors[(resource, node["$anchor"])] = node
            if isinstance(node.get("$dynamicAnchor"), str):
                self.dynamic_anchors[(resource, node["$dynamicAnchor"])] = node
                self.anchors[(resource, node["$dynamicAnchor"])] = node
            if node.get("$recursiveAnchor") is True:
                self.dynamic_anchors[(resource, "")] = node
            for kw, v in node.items():
                if kw in ("properties", "patternProperties", "$defs",
                          "definitions", "dependentSchemas", "dependencies"):
                    if isinstance(v, dict):
                        for sub in v.values():
                            self._index(sub, base, resource)
                elif kw in ("items", "prefixItems", "allOf", "anyOf", "oneOf"):
                    if isinstance(v, list):
                        for sub in v:
                            self._index(sub, base, resource)
                    else:
                        self._index(v, base, resource)
                elif kw in ("additionalProperties", "additionalItems",
                            "propertyNames", "contains", "not", "if", "then",
                            "else", "unevaluatedProperties",
                            "unevaluatedItems", "contentSchema"):
                    self._index(v, base, resource)
                # enum/const/default/examples/unknown keywords hold data,
                # not schemas: $id/$anchor inside them are not identifiers
        elif isinstance(node, list):
            for v in node:
                self._index(v, base, resource)

    def _resolve_ref(self, ref, base):
        """Resolve ref against base -> (node, resource URI). Raises ValueError."""
        if not isinstance(ref, str):
            raise ValueError(f"invalid $ref: {ref!r}")
        if ref.startswith("#"):
            absolute = base + ref
        elif base:
            absolute = urljoin(base, ref)
        else:
            absolute = ref
        res, _, frag = absolute.partition("#")
        if not frag:
            node = self.resources.get(res)
            if node is None and res == base:
                node = self.resources.get(base, self.root)
            if node is None:
                raise ValueError(f"unresolvable $ref: {ref}")
            return node, res
        if frag.startswith("/"):
            node = self.resources.get(res)
            if node is None:
                raise ValueError(f"unresolvable $ref: {ref}")
            for part in frag[1:].split("/"):
                key = unquote(part).replace("~1", "/").replace("~0", "~")
                if isinstance(node, list) and key.isdigit():
                    node = node[int(key)]
                elif isinstance(node, dict) and key in node:
                    node = node[key]
                else:
                    raise ValueError(f"unresolvable $ref: {ref}")
            return node, res
        node = self.anchors.get((res, frag))
        if node is None:
            raise ValueError(f"unresolvable $ref: {ref}")
        return node, res

    def validate(self, data):
        self.errors = []
        self._check(data, self.root, "$")
        return self.errors

    def _check(self, data, schema, path, _depth=0, _collect=None, _ctx=None):
        parent_base, parent_dyn = _ctx if _ctx is not None else \
            (self._ctx[-1] if self._ctx else ("", ()))
        base, dyn = parent_base, parent_dyn
        if isinstance(schema, dict):
            base = self._node_base.get(id(schema), parent_base)
            res = self._node_resource.get(id(schema))
            if res is not None and self.resources.get(res) is schema \
                    and (not dyn or dyn[-1] != res):
                dyn = dyn + (res,)
        self._ctx.append((base, dyn))
        try:
            self._check_inner(data, schema, path, _depth, _collect)
        finally:
            self._ctx.pop()

    def _follow_ref(self, data, ref, path, depth, collect, dynamic=False):
        base, dyn = self._ctx[-1]
        target, res = self._resolve_ref(ref, base)
        if dynamic:
            frag = ref.partition("#")[2]
            # only if the initial target carries a matching $dynamicAnchor
            # (or $recursiveAnchor for the empty fragment) does dynamic
            # scope resolution kick in; then the outermost scope wins
            if (res, frag) in self.dynamic_anchors and \
                    self.dynamic_anchors[(res, frag)] is target:
                for scope_res in dyn:
                    cand = self.dynamic_anchors.get((scope_res, frag))
                    if cand is not None:
                        target, res = cand, scope_res
                        break
        key = (id(target), id(data))
        if key in self._ref_stack:
            raise ValueError(f"circular $ref: {ref}")
        # A pointer ref into a nested resource root skips the containing
        # resource (it never enters the dynamic scope); a pointer ref to
        # a plain subschema registers its containing resource.
        target_is_root = isinstance(target, dict) and \
            self.resources.get(self._node_resource.get(id(target))) is target
        if (dyn and dyn[-1] == res) or \
                (ref.partition("#")[2].startswith("/") and target_is_root
                 and self._node_resource.get(id(target)) != res):
            target_dyn = dyn
        else:
            target_dyn = dyn + (res,)
        self._ref_stack.append(key)
        try:
            self._check(data, target, path, depth + 1, collect,
                        _ctx=(self._node_base.get(id(target), res), target_dyn))
        finally:
            self._ref_stack.pop()

    def _err(self, path, msg, rule=""):
        self.errors.append(ValidationError(path, msg, rule))

    def _resolve(self, schema):
        seen_refs = set()
        while isinstance(schema, dict) and "$ref" in schema:
            ref = schema["$ref"]
            if ref in seen_refs:
                raise ValueError(f"circular $ref: {ref}")
            seen_refs.add(ref)
            if not isinstance(ref, str):
                raise ValueError(f"invalid $ref: {ref!r}")
            if ref == "#":
                node = self.root
            elif ref.startswith("#/"):
                node = self.root
                for part in ref[2:].split("/"):
                    key = part.replace("~1", "/").replace("~0", "~")
                    # JSON Pointer URI-fragment decoding
                    key = re.sub(r"%([0-9A-Fa-f]{2})",
                                 lambda m: chr(int(m.group(1), 16)), key)
                    if isinstance(node, list) and key.isdigit():
                        node = node[int(key)]
                    elif isinstance(node, dict) and key in node:
                        node = node[key]
                    else:
                        raise ValueError(f"unresolvable $ref: {ref}")
            elif ref.startswith("#") and ref[1:] in self._anchors:
                node = self._anchors[ref[1:]]
            elif ref in self._ids:
                node = self._ids[ref]
            elif "#" in ref and ref.split("#", 1)[1] in self._anchors and \
                    ref.split("#", 1)[0] in self._ids:
                node = self._anchors[ref.split("#", 1)[1]]
            else:
                raise ValueError(f"only local $ref supported: {ref}")
            if isinstance(node, bool):
                return node
            merged = dict(node)
            merged.update({k: v for k, v in schema.items() if k != "$ref"})
            schema = merged
        return schema

    def _check_inner(self, data, schema, path, _depth=0, _collect=None):
        if _depth > 200:
            self._err(path, "nesting too deep (possible circular schema/data)", "max-depth")
            return
        if isinstance(schema, bool):
            if not schema:
                self._err(path, "value not allowed (schema is false)", "false-schema")
            return
        if not isinstance(schema, dict):
            self._err(path, f"invalid schema (not an object/boolean): {schema!r}", "invalid-schema")
            return
        if _collect is None:
            _collect = {"props": set(), "items": set()}
        if "$ref" in schema or "$dynamicRef" in schema or "$recursiveRef" in schema:
            if "$ref" in schema:
                self._follow_ref(data, schema["$ref"], path, _depth, _collect)
            if "$dynamicRef" in schema:
                self._follow_ref(data, schema["$dynamicRef"], path, _depth,
                                 _collect, dynamic=True)
            if "$recursiveRef" in schema:
                self._follow_ref(data, schema["$recursiveRef"], path, _depth,
                                 _collect, dynamic=True)
            siblings = {k: v for k, v in schema.items()
                        if k not in ("$ref", "$dynamicRef", "$recursiveRef")}
            if siblings:
                self._check(data, siblings, path, _depth + 1, _collect)
            return
        for kw in schema:
            if kw not in _KNOWN:
                self._err(path, f"unsupported keyword {kw!r} (not validated)", "unsupported-keyword")

        if "const" in schema and not _json_equal(data, schema["const"]):
            self._err(path, f"must equal {schema['const']!r}, got {data!r}", "const")
        if "enum" in schema and not any(_json_equal(data, e) for e in schema["enum"]):
            self._err(path, f"must be one of {schema['enum']!r}, got {data!r}", "enum")

        for sub in schema.get("allOf", []):
            branch = {"props": set(), "items": set()}
            self._check(data, sub, path, _depth + 1, branch)
            self._merge(_collect, branch)
        if "anyOf" in schema:
            results = [self._sub_collect(data, s, path) for s in schema["anyOf"]]
            if not any(ok for ok, _ in results):
                self._err(path, "does not match any schema in anyOf", "anyOf")
            elif _collect is not None:
                for ok, c in results:
                    if ok: self._merge(_collect, c)
        if "oneOf" in schema:
            results = [self._sub_collect(data, s, path) for s in schema["oneOf"]]
            n = sum(1 for ok, _ in results if ok)
            if n != 1:
                self._err(path, f"must match exactly one schema in oneOf, matched {n}", "oneOf")
            elif _collect is not None:
                for ok, c in results:
                    if ok: self._merge(_collect, c)
        if "not" in schema and self._sub_ok(data, schema["not"], path):
            self._err(path, "must not match schema in 'not'", "not")
        if "if" in schema:
            if_ok, if_c = self._sub_collect(data, schema["if"], path)
            if if_ok:
                if _collect is not None: self._merge(_collect, if_c)
                if "then" in schema:
                    branch = {"props": set(), "items": set()}
                    self._check(data, schema["then"], path, _depth + 1, branch)
                    self._merge(_collect, branch)
            elif "else" in schema:
                branch = {"props": set(), "items": set()}
                self._check(data, schema["else"], path, _depth + 1, branch)
                self._merge(_collect, branch)

        if "type" in schema:
            types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(isinstance(t, str) and _type_ok(data, t) for t in types):
                self._err(path, f"expected type {'|'.join(map(str, types))}, got {_type_of(data)}", "type")
                return  # further checks would be noise

        if isinstance(data, (int, float, Decimal)) and not isinstance(data, bool):
            if "minimum" in schema and data < schema["minimum"]:
                self._err(path, f"{data} < minimum {schema['minimum']}", "minimum")
            if "maximum" in schema and data > schema["maximum"]:
                self._err(path, f"{data} > maximum {schema['maximum']}", "maximum")
            if schema.get("exclusiveMinimum") is True and "minimum" in schema and data <= schema["minimum"]:
                self._err(path, f"{data} <= minimum {schema['minimum']} (exclusive)", "exclusiveMinimum")
            if schema.get("exclusiveMaximum") is True and "maximum" in schema and data >= schema["maximum"]:
                self._err(path, f"{data} >= maximum {schema['maximum']} (exclusive)", "exclusiveMaximum")
            if "exclusiveMinimum" in schema:
                em = schema["exclusiveMinimum"]
                if isinstance(em, (int, float, Decimal)) and not isinstance(em, bool) and data <= em:
                    self._err(path, f"{data} <= exclusiveMinimum {em}", "exclusiveMinimum")
            if "exclusiveMaximum" in schema:
                em = schema["exclusiveMaximum"]
                if isinstance(em, (int, float, Decimal)) and not isinstance(em, bool) and data >= em:
                    self._err(path, f"{data} >= exclusiveMaximum {em}", "exclusiveMaximum")
            if "multipleOf" in schema:
                m = schema["multipleOf"]
                if not isinstance(m, (int, float, Decimal)) or isinstance(m, bool) or m == 0:
                    self._err(path, f"invalid multipleOf {m!r} in schema", "multipleOf")
                else:
                    try:
                        # exact rational arithmetic: no float overflow,
                        # no rounding of huge quotients to integers
                        q = Fraction(Decimal(str(data))) / Fraction(Decimal(str(m)))
                        ok = q.denominator == 1
                    except (InvalidOperation, OverflowError, ValueError, ZeroDivisionError):
                        ok = False
                    if not ok:
                        self._err(path, f"{data} is not a multiple of {m}", "multipleOf")

        if isinstance(data, str):
            if "minLength" in schema and len(data) < schema["minLength"]:
                self._err(path, f"length {len(data)} < minLength {schema['minLength']}", "minLength")
            if "maxLength" in schema and len(data) > schema["maxLength"]:
                self._err(path, f"length {len(data)} > maxLength {schema['maxLength']}", "maxLength")
            if "pattern" in schema:
                try:
                    matched = _compile_ecma(schema["pattern"]).search(data)
                except (re.error, TypeError):
                    self._err(path, f"invalid pattern in schema: {schema['pattern']!r}", "pattern")
                else:
                    if not matched:
                        self._err(path, f"{data!r} does not match pattern {schema['pattern']!r}", "pattern")
            fmt = schema.get("format")
            if fmt is not None:
                check = _FORMAT_CHECKS.get(fmt)
                if check is None:
                    self._err(path, f"unknown format {fmt!r} (not validated)", "unsupported-format")
                elif not check(data):
                    self._err(path, f"{data!r} is not a valid {fmt}", "format")

        if isinstance(data, list):
            if "minItems" in schema and len(data) < schema["minItems"]:
                self._err(path, f"{len(data)} items < minItems {schema['minItems']}", "minItems")
            if "maxItems" in schema and len(data) > schema["maxItems"]:
                self._err(path, f"{len(data)} items > maxItems {schema['maxItems']}", "maxItems")
            if schema.get("uniqueItems"):
                for i, item in enumerate(data):
                    if any(_json_equal(item, prev) for prev in data[:i]):
                        self._err(f"{path}[{i}]", "duplicate item (uniqueItems)", "uniqueItems")
            prefix = schema.get("prefixItems", [])
            if isinstance(prefix, list):
                for i, sub in enumerate(prefix):
                    if i < len(data):
                        if _collect is not None: _collect["items"].add(i)
                        self._check(data[i], sub, f"{path}[{i}]", _depth + 1)
            if "items" in schema:
                items = schema["items"]
                if isinstance(items, list):  # legacy tuple form
                    for i, sub in enumerate(items):
                        if i < len(data):
                            self._check(data[i], sub, f"{path}[{i}]", _depth + 1)
                    if schema.get("additionalItems") is False and len(data) > len(items):
                        self._err(path, "additional items not allowed", "additionalItems")
                    elif isinstance(schema.get("additionalItems"), (dict, bool)):
                        for i in range(len(items), len(data)):
                            self._check(data[i], schema["additionalItems"],
                                        f"{path}[{i}]", _depth + 1)
                else:
                    start = len(prefix) if isinstance(prefix, list) else 0
                    for i in range(start, len(data)):
                        if _collect is not None: _collect["items"].add(i)
                        self._check(data[i], items, f"{path}[{i}]", _depth + 1)
            if "contains" in schema:
                matched_idx = [i for i, item in enumerate(data)
                               if self._sub_ok(item, schema["contains"], path)]
                n = len(matched_idx)
                if _collect is not None: _collect["items"].update(matched_idx)
                min_c = schema.get("minContains", 1)
                if n < min_c:
                    self._err(path, f"only {n} item(s) match 'contains', need >= {min_c}", "contains")
                if "maxContains" in schema and n > schema["maxContains"]:
                    self._err(path, f"{n} items match 'contains', need <= {schema['maxContains']}",
                              "maxContains")

        if isinstance(data, dict):
            for req in schema.get("required", []):
                if req not in data:
                    self._err(path, f"missing required property {req!r}", "required")
            if "minProperties" in schema and len(data) < schema["minProperties"]:
                self._err(path, f"{len(data)} properties < minProperties {schema['minProperties']}", "minProperties")
            if "maxProperties" in schema and len(data) > schema["maxProperties"]:
                self._err(path, f"{len(data)} properties > maxProperties {schema['maxProperties']}", "maxProperties")
            for trigger, deps in schema.get("dependencies", {}).items():
                if trigger in data:
                    if isinstance(deps, list):
                        for dep in deps:
                            if dep not in data:
                                self._err(path, f"property {trigger!r} requires {dep!r}",
                                          "dependencies")
                    elif isinstance(deps, (dict, bool)):
                        self._check(data, deps, path, _depth + 1, _collect)
            for trigger, deps in schema.get("dependentRequired", {}).items():
                if trigger in data:
                    for dep in deps:
                        if dep not in data:
                            self._err(path, f"property {trigger!r} requires {dep!r}",
                                      "dependentRequired")
            for trigger, sub in schema.get("dependentSchemas", {}).items():
                if trigger in data:
                    self._check(data, sub, path, _depth + 1, _collect)
            if "propertyNames" in schema:
                for key in data:
                    if not self._sub_ok(key, schema["propertyNames"], path):
                        self._err(path, f"property name {key!r} does not match propertyNames",
                                  "propertyNames")
            props = schema.get("properties", {})
            patterns = []
            for pat, sub in schema.get("patternProperties", {}).items():
                try:
                    patterns.append((_compile_ecma(pat), sub))
                except re.error:
                    self._err(path, f"invalid patternProperties pattern {pat!r}",
                              "patternProperties")
            addl = schema.get("additionalProperties", True)
            for key, value in data.items():
                child = f"{path}.{key}" if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key) else f"{path}[{key!r}]"
                matched = False
                if key in props:
                    matched = True
                    self._check(value, props[key], child, _depth + 1)
                for rx, sub in patterns:
                    if rx.search(key):
                        matched = True
                        self._check(value, sub, child, _depth + 1)
                if matched and _collect is not None:
                    _collect["props"].add(key)
                if not matched:
                    if _collect is not None and "additionalProperties" in schema and addl is not False:
                        _collect["props"].add(key)
                    if addl is False:
                        self._err(child, f"additional property {key!r} not allowed",
                                  "additionalProperties")
                    elif isinstance(addl, (dict, bool)):
                        self._check(value, addl, child, _depth + 1)

        # unevaluated* need this level's evaluated set; run a collecting
        # pass is avoided by using _collect when provided, else local set
        # filled by re-dispatch is too costly -- callers that care pass it.
        if ("unevaluatedProperties" in schema and isinstance(data, dict)) or \
           ("unevaluatedItems" in schema and isinstance(data, list)):
            # _collect here only has combinator-merged entries when this
            # _check was itself called without a collector; the public
            # entry and combinators always pass one (see validate/_sub_collect
            # and the wrapper below), so this is complete in practice.
            coll = _collect if _collect is not None else {"props": set(), "items": set()}
            if "unevaluatedProperties" in schema and isinstance(data, dict):
                for key, value in data.items():
                    if key not in coll["props"]:
                        coll["props"].add(key)
                        self._check(value, schema["unevaluatedProperties"],
                                    f"{path}.{key}", _depth + 1)
            if "unevaluatedItems" in schema and isinstance(data, list):
                for i, item in enumerate(data):
                    if i not in coll["items"]:
                        coll["items"].add(i)
                        self._check(item, schema["unevaluatedItems"],
                                    f"{path}[{i}]", _depth + 1)

    @staticmethod
    def _merge(dst, src):
        dst["props"] |= src["props"]
        dst["items"] |= src["items"]

    def _sub_collect(self, data, schema, path):
        saved = self.errors
        self.errors = []
        coll = {"props": set(), "items": set()}
        try:
            self._check(data, schema, path, 0, coll)
        except ValueError:
            self.errors = saved
            raise
        ok = not self.errors
        self.errors = saved
        return ok, coll

    def _sub_ok(self, data, schema, path):
        saved = self.errors
        self.errors = []
        try:
            self._check(data, schema, path, 0)
        except ValueError:
            self.errors = saved
            raise
        ok = not self.errors
        self.errors = saved
        return ok

def validate(data, schema, external_schemas=None):
    """Return list of ValidationError; empty means valid.

    external_schemas: optional {absolute URI: schema} registry for
    $refs to resources not embedded in the root schema.
    """
    return Validator(schema, external_schemas).validate(data)

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 2:
        print("usage: schema_validator.py <schema.json> <data.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            schema = json.load(f, parse_float=Decimal)
        with open(argv[1], encoding="utf-8") as f:
            data = json.load(f, parse_float=Decimal)
        errors = validate(data, schema)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if errors:
        print(f"INVALID: {len(errors)} error(s)")
        for e in errors:
            print(f"  {e}")
        return 1
    print("VALID")
    return 0

if __name__ == "__main__":
    sys.exit(main())
