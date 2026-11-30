from __future__ import annotations


class CategorizerError(Exception):
    """Base class for every error the library raises on bad input.

    Front ends (CLI, GUI) only need to catch this one type.
    """
