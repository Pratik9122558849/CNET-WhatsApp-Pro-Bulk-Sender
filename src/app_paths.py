import os
import sys


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> str:
    """Return directory containing bundled read-only resources (src/, assets/, etc.)."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return str(sys._MEIPASS)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def get_resource_path(*parts: str) -> str:
    return os.path.join(get_bundle_dir(), *parts)


def get_runtime_dir() -> str:
    """Return writable directory for runtime databases, logs, and Chrome session profiles."""
    if not is_frozen():
        return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    if sys.platform == "darwin" and ".app/Contents/MacOS" in exe_dir:
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "CNET-WhatsApp-Pro")
        os.makedirs(base, exist_ok=True)
        return base

    # Prefer portable folder next to the .exe if writable; otherwise use user home data folder
    probe = os.path.join(exe_dir, ".write_test")
    try:
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return exe_dir
    except OSError:
        fallback = os.path.join(
            os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
            "CNET-WhatsApp-Pro",
        )
        os.makedirs(fallback, exist_ok=True)
        return fallback


def get_temp_path(*parts: str) -> str:
    base = os.path.join(get_runtime_dir(), "temp")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, *parts) if parts else base


def get_logs_dir() -> str:
    if is_frozen():
        d = os.path.join(get_runtime_dir(), "logs")
    else:
        d = os.path.join(get_bundle_dir(), "src", "logs")
    os.makedirs(d, exist_ok=True)
    return d
