"""Importing the package must not drag in networking before gevent patches it.

`pikaraoke/__init__.py` runs before `app.py`'s `monkey.patch_all()`. If it imports
anything that pulls in `ssl` (via `requests`/`urllib3`), gevent cannot patch `ssl`
and warns -- a bug that has resurfaced whenever a new eager import crept into the
chain. This locks the fix: a fresh interpreter importing the package alone must not
have loaded `ssl` or the heavy `Karaoke` module.
"""

import subprocess
import sys


def test_importing_the_package_does_not_import_ssl_or_karaoke():
    probe = (
        "import sys\n"
        "import pikaraoke\n"
        "loaded = set(sys.modules)\n"
        "offenders = [m for m in ('ssl', 'requests', 'urllib3', 'pikaraoke.karaoke') "
        "if m in loaded]\n"
        "print(','.join(offenders))\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "", f"package import eagerly loaded: {result.stdout.strip()}"


def test_the_lazy_reexports_still_resolve():
    import pikaraoke

    assert pikaraoke.Karaoke.__name__ == "Karaoke"
    assert pikaraoke.get_platform.__name__ == "get_platform"
