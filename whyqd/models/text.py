# SPDX-License-Identifier: BSD-3-Clause
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

from whyqd.config.patterns import JsonSchemaPatterns, PythonPatterns


class TextParser:
    """Validate a title or a description, which may be in one language or several.

    In several languages, it is a [JSON-LD language map](https://www.w3.org/TR/json-ld11/#language-indexing), with the
    text for each language tag. A tag must be well formed
    ([RFC 5646, section 2.1](https://www.rfc-editor.org/rfc/rfc5646#section-2.1)), but need not be registered, so a
    private tag such as `x-local` is valid.

    A `name` that a crosswalk refers to, such as a field's or a category's, is never in several languages.

    Examples:
      ```python
      "Business rates"
      {"en": "Business rates", "cy": "Ardrethi busnes"}
      ```

    """

    def read(self, value: str | dict[str, str]) -> str | dict[str, str]:
        """Return the text, or raise an error for a language map that is empty or has an invalid tag."""
        if isinstance(value, str):
            return value
        if not value:
            raise ValueError(
                "A text in several languages specifies none. Specify at least one, such as `en`. [whyqd:language-tag]"
            )
        for tag in value:
            if not PythonPatterns.LANGUAGE_TAG.fullmatch(tag):
                raise ValueError(
                    f"`{tag}` is not a well-formed language tag. Write one such as `en`, `cy`, or `de-CH`. "
                    "[whyqd:language-tag]"
                )
        return value


Text = Annotated[
    str | dict[str, str],
    AfterValidator(TextParser().read),
    WithJsonSchema(
        {
            "anyOf": [
                {"type": "string"},
                {
                    "type": "object",
                    "minProperties": 1,
                    "patternProperties": {JsonSchemaPatterns.LANGUAGE_TAG: {"type": "string"}},
                    "additionalProperties": False,
                },
            ]
        }
    ),
]
