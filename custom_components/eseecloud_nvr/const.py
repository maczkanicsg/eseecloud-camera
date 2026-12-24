"""Constants for the Eseecloud NVR integration."""

from datetime import timedelta

DOMAIN = "eseecloud_nvr"
VERSION = "0.3.0"  # keep in step with manifest.json; also refreshes the card in browsers
MANUFACTURER = "Eseecloud"

CONF_HTTP_PORT = "http_port"
CONF_KP2P_PORT = "kp2p_port"
CONF_DEVICE_ID = "device_id"

DEFAULT_USERNAME = "admin"
DEFAULT_HTTP_PORT = 80
DEFAULT_KP2P_PORT = 10000

OPT_LIVE_QUALITY = "live_quality"
OPT_IMAGE_QUALITY = "image_quality"
OPT_H264 = "h264"
QUALITY_HD = "hd"
QUALITY_SD = "sd"
STREAM_IDS = {QUALITY_HD: 0, QUALITY_SD: 1}

POLL_INTERVAL = timedelta(seconds=30)
REQUEST_TIMEOUT = 8.0

# Still images. The recorder answers "busy" when connections follow each other too fast, so
# there is only ever one image connection, which visits camera after camera. It stays open for
# a moment, because after a small, quick picture the HD one is asked for.
IMAGE_FRESH = 25.0
IMAGE_WAIT = 8.5
IMAGE_IDLE_REFRESH = 300.0
IMAGE_LINGER = 3.0
IMAGE_PAUSE = 0.5
PREVIEW_WIDTH = 800  # up to this width the small picture is good enough
BUSY_PAUSE = 60.0

CARD_URL = f"/{DOMAIN}/eseecloud-kamera-kartya.js"
ATTR_IMAGE_TIME = "image_time"
ATTR_PREVIEW_TIME = "preview_time"
