"""Errors the user can fix. The CLI prints them as one clear line, without a traceback."""


class UserError(Exception):
    """Something in the input, the config or the environment that the user can fix."""
