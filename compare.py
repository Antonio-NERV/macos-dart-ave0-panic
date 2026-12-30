"""Compare one local Apple panic report with the published fault signature.

Reads stdin only. Output consists of fixed labels. No raw fields are printed.
"""

import json
import re
import sys


def panic_line(text):
    # Apple reports may contain a one-line JSON header, then a JSON body.
    text = text.strip()
    if text.startswith("{"):
        obj, end = json.JSONDecoder().raw_decode(text)
        if text[end:].strip():
            obj = json.loads(text[end:])
        if not isinstance(obj, dict):
            return ""
        text = obj.get("panicString", "")
    if not isinstance(text, str):
        return ""
    first = text.strip().partition("\n")[0]
    return first if first.startswith("panic(") else ""


def compare(line):
    if not line:
        return "unrecognized input", 2
    device = re.search(r"\bdart-ave(\d*)\b", line)
    fault = re.search(r"DART\(CPUDART\) error: SID (\d+) PTE invalid exception on (read|write)\b", line)
    if device and fault:
        if device[1] == "0" and fault.groups() == ("0", "write"):
            return "same core signature", 0
        return "related AVE fault, different signature", 1
    return "different panic signature", 1


def main():
    try:
        line = panic_line(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (UnicodeError, ValueError, RecursionError, OSError):
        line = ""
    label, status = compare(line)
    print(label)
    return status


if __name__ == "__main__":
    sys.exit(main())
