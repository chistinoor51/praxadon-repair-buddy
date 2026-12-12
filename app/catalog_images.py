from pathlib import Path
import re
from urllib.parse import urlsplit


CATALOG_DIRECTORY = Path(__file__).with_name("static") / "catalog"

DEVICE_MODELS = {
    "lenovo thinkpad t480": "lenovo-thinkpad-t480.webp",
    "apple iphone 12": "apple-iphone-12.webp",
    "dell optiplex 7060": "dell-optiplex-7060.webp",
    "apple iphone 13": "apple-iphone-13.webp",
    "samsung galaxy s21": "samsung-galaxy-s21.webp",
    "hp probook 450 g8": "hp-probook-450-g8.webp",
    "sony playstation 4": "sony-playstation-4.webp",
    "custom gaming pc": "custom-gaming-pc.webp",
    "dell latitude 5420": "dell-latitude-5420.webp",
    "samsung galaxy tab s7": "samsung-galaxy-tab-s7.webp",
    "acer aspire 5": "acer-aspire-5.webp",
    "lenovo thinkcentre m720": "lenovo-thinkcentre-m720.webp",
}

DEVICE_TYPES = {kind: f"generic-{kind}.webp" for kind in ("laptop", "desktop", "phone", "console", "tablet")}


def displayable_photo(value):
    if not value or any(char.isspace() or ord(char) < 32 for char in value):
        return None
    try:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").rstrip(".").casefold()
        if parsed.scheme != "https" or not hostname or parsed.port == 0 or parsed.username is not None or parsed.password is not None:
            return None
        if hostname == "example.com" or hostname.endswith(".example.com"):
            return None
        return parsed.geturl()
    except ValueError:
        return None


def reference_image(resource, record):
    if resource == "inventory":
        sku = (record.get("sku") or "").strip().lower()
        specific = f"{sku}.webp" if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", sku) else None
        candidates = (specific, "generic-part.webp")
    else:
        model = " ".join(f"{record.get('brand') or ''} {record.get('model') or ''}".casefold().split())
        device_type = (record.get("device_type") or "").strip().casefold()
        candidates = (DEVICE_MODELS.get(model), DEVICE_TYPES.get(device_type), "generic-device.webp")
    for filename in candidates:
        if filename and (CATALOG_DIRECTORY / filename).is_file():
            return f"catalog/{filename}"
    return "repair-buddy.svg"
