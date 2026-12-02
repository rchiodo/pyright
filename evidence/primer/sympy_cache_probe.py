from sympy.core.cache import _getenv

with_string_default = _getenv("PYRIGHT_CACHE_TEST", "yes")
reveal_type(with_string_default)
with_string_default.lower()
int(_getenv("PYRIGHT_CACHE_TEST", "1000"))

with_none_default = _getenv("PYRIGHT_CACHE_TEST")
reveal_type(with_none_default)
with_none_default.lower()

from os import getenv

direct = getenv("PYRIGHT_CACHE_TEST", "yes")
reveal_type(direct)
direct.lower()
