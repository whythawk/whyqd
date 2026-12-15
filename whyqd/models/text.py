# SPDX-License-Identifier: BSD-3-Clause
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

from whyqd.config.patterns import JsonSchemaPatterns, PythonPatterns


class TextParser:
    """Text written for people, such as a title or a description: one string, or the same text in several languages,
    each under its language tag, as a [JSON-LD language map](https://www.w3.org/TR/json-ld11/#language-indexing).

    A tag is checked to be well formed by the grammar of
    [RFC 5646, section 2.1](https://www.rfc-editor.org/rfc/rfc5646#section-2.1), and is kept as written; whether the
    language it names is registered is not checked, so a private tag (`x-local`) is accepted. A key that a crosswalk
    names or matches by its value, such as a field's or a category's `name`, is never a text of this kind.

    Examples:
      ```python
      "Business rates"
      {"en": "Business rates", "cy": "Ardrethi busnes"}
      ```
    """

    def read(self, value: str | dict[str, str]) -> str | dict[str, str]:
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
