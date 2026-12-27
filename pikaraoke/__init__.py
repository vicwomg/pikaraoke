from pikaraoke.version import __version__

PACKAGE = __package__
VERSION = __version__

# Karaoke and get_platform stay reachable as pikaraoke.Karaoke / .get_platform
# via __getattr__ below, but are kept out of __all__ (and so out of import *): they
# are resolved lazily, so a static name would not exist to export.
__all__ = ["VERSION", "PACKAGE"]


def __getattr__(name: str):
    # Lazy: the package is imported before app.py runs gevent's monkey.patch_all,
    # so eagerly importing Karaoke here pulls requests/ssl in before gevent can
    # patch them. Deferred so only an explicit pikaraoke.Karaoke access loads it.
    if name == "Karaoke":
        from pikaraoke.karaoke import Karaoke

        return Karaoke
    if name == "get_platform":
        from pikaraoke.lib.get_platform import get_platform

        return get_platform
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
