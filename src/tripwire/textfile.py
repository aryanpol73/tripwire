"""Read text files that people write by hand (labels, the pre-flight, .env).

On Windows these are often not plain UTF-8: in Windows PowerShell 5.1, `>` saves UTF-16
with a byte-order mark, and `Out-File -Encoding utf8` adds a UTF-8 byte-order mark.
"""

from __future__ import annotations

import codecs
from pathlib import Path

_BOMS = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def read_user_text(path: Path) -> str:
    """The text of `path`: UTF-8, or UTF-8 or UTF-16 with a byte-order mark.

    Raises ValueError, naming the file, for any other encoding.
    """
    data = path.read_bytes()
    for bom, encoding in _BOMS:
        if data.startswith(bom):
            return data.decode(encoding)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as err:
        raise ValueError(f"{path} is not UTF-8 or UTF-16 text; save it as UTF-8") from err
