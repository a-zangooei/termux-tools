"""Copying text to the Android clipboard."""

import shutil
import subprocess


def copy(text):
    """Return None on success, otherwise what went wrong."""
    if not shutil.which("termux-clipboard-set"):
        return "run: pkg install termux-api (and install the Termux:API app)"
    try:
        subprocess.run(["termux-clipboard-set"], input=text.encode(),
                       check=True, timeout=15)
    except subprocess.TimeoutExpired:
        return "no answer; is the Termux:API app installed?"
    except (OSError, subprocess.CalledProcessError) as error:
        return str(error)
    return None
