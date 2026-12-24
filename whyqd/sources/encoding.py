# SPDX-License-Identifier: BSD-3-Clause
import codecs
import warnings
from collections import Counter
from typing import ClassVar

from whyqd.config.settings import settings
from whyqd.dtypes import EncodingMethod
from whyqd.sources.grid import ReadWarning


class EncodingParser:
    """A file's bytes as text, decoded as the WHATWG Encoding Standard decodes them, which CSV on the Web names its
    encodings by ([Encoding Standard](https://encoding.spec.whatwg.org/)).

    Nothing is guessed. The ladder: a byte-order mark, over any declaration; otherwise the declared encoding; otherwise
    strict UTF-8; otherwise `windows-1252`, which decodes every byte and loses none. A file in another encoding then
    loads with every byte kept, and reads as its text once the wrangler declares its encoding.
    """

    BOMS: ClassVar[tuple[tuple[bytes, str], ...]] = (
        (b"\xef\xbb\xbf", "utf-8"),
        (b"\xfe\xff", "utf-16be"),
        (b"\xff\xfe", "utf-16le"),
    )
    # Python's `cp1252` leaves five bytes undefined, which the standard decodes to the code point of their value
    WINDOWS_1252: ClassVar[str] = "".join(
        chr(b) if b in (0x81, 0x8D, 0x8F, 0x90, 0x9D) else bytes([b]).decode("cp1252") for b in range(256)
    )
    REPLACED_CODE: ClassVar[str] = "encoding-replaced"
    # What a message calls a file whose name it is not given
    UNNAMED: ClassVar[str] = "The file"

    def name(self, *, label: str) -> str:
        """The standard's name, in lower case, for an encoding's label.

        Raises:
          ValueError: For a label of an encoding whyqd does not decode, naming those it does.

        Examples:
          ```python
          EncodingParser().name(label="Latin1")   # "windows-1252"
          ```
        """
        label = label.strip().lower()
        for name, encoding in settings.ENCODINGS.items():
            if label in encoding.labels:
                return name
        raise ValueError(
            (
                f"The dialect's `encoding` `{label}` is not one whyqd decodes. Specify one of "
                f"{', '.join(settings.ENCODINGS)}, or none. [whyqd:encoding-unknown]"
            )
        )

    def decode(
        self, *, data: bytes, declared: str | None = None, source: str = UNNAMED
    ) -> tuple[str, str, EncodingMethod]:
        """A file's text, the encoding that decoded it, and the method that determined it.

        A declared encoding that cannot decode some bytes still loads: each such byte reads as U+FFFD, as the standard's
        replacement mode reads it, and one warning says how many, and what to declare instead.

        Parameters:
          data: The file.
          declared: The encoding the wrangler declared, by any of its labels.
          source: The file's name, for the warning.

        Returns:
          The text, the encoding's name, and the method.
        """
        for mark, name in self.BOMS:
            if data.startswith(mark):
                return self.read(data=data[len(mark) :], name=name, source=source), name, EncodingMethod.BOM
        if declared is not None:
            name = self.name(label=declared)
            return self.read(data=data, name=name, source=source), name, EncodingMethod.DECLARED
        default, fallback = settings.ENCODING_DEFAULT, settings.ENCODING_FALLBACK
        try:
            return data.decode(default), default, EncodingMethod.UTF8
        except UnicodeDecodeError:
            return self.read(data=data, name=fallback), fallback, EncodingMethod.WINDOWS_1252

    def detect(self, *, data: bytes) -> tuple[str, str] | None:
        """The encoding a file's bytes most likely are, among those whyqd shortlists, and the evidence. A guess, so only
        ever a proposal, and it never runs in a load. Read through charset-normalizer, the `diagnose` extra.

        Returns:
          The encoding's name and the evidence, or `None` where none of the shortlist decodes the bytes.

        Raises:
          ImportError: Without the `diagnose` extra.
        """
        try:
            import charset_normalizer
        except ImportError as e:
            raise ImportError(
                "Proposing an encoding needs the extra: pip install whyqd[diagnose] [whyqd:diagnose-extra]"
            ) from e
        names = {codecs.lookup(settings.ENCODINGS[n].codec).name: n for n in settings.ENCODING_SHORTLIST}
        best = charset_normalizer.from_bytes(data, cp_isolation=list(names)).best()
        if best is None:
            return None
        return names[codecs.lookup(best.encoding).name], (
            f"Of {', '.join(settings.ENCODING_SHORTLIST)}, this is the most likely for its bytes, by "
            f"charset-normalizer: {best.chaos:.1%} of its text looks wrong. Check the accented letters and symbols in the "
            "preview."
        )

    def read(self, *, data: bytes, name: str, source: str = UNNAMED) -> str:
        """The bytes decoded as the named encoding, each byte it cannot decode read as U+FFFD, with one warning."""
        if name == settings.ENCODING_FALLBACK:
            return codecs.charmap_decode(data, "strict", self.WINDOWS_1252)[0]
        codec = settings.ENCODINGS[name].codec
        text, replaced, start, view = [], [], 0, memoryview(data)
        while True:
            try:
                text.append(codecs.decode(view[start:], codec))
                break
            except UnicodeDecodeError as e:
                text.append(codecs.decode(view[start : start + e.start], codec))
                replaced.append((start + e.start, bytes(view[start + e.start : start + e.end])))
                text.append("�")
                start += e.end
        if replaced:
            self.warn(data=data, name=name, replaced=replaced, source=source)
        return "".join(text)

    def warn(self, *, data: bytes, name: str, replaced: list[tuple[int, bytes]], source: str) -> None:
        """Warn that some bytes were replaced: how many, the commonest three with the line each is first on, and the
        encoding to declare instead."""
        line = {}
        for position, value in replaced:
            if value not in line:
                line[value] = data.count(b"\n", 0, position) + 1
        commonest = ", ".join(
            f"{value.hex(' ').upper()} ({count}, first on line {line[value]})"
            for value, count in Counter(v for _, v in replaced).most_common(3)
        )
        warnings.warn(
            ReadWarning(
                (
                    f"{source} is specified as `{name}`, but {len(replaced)} of its bytes are not, and were replaced by � "
                    f"(most common: {commonest}). Specify its own encoding, most often `windows-1252`. [whyqd:"
                    f"{self.REPLACED_CODE}]"
                ),
                setting="encoding",
            ),
            stacklevel=2,
        )
