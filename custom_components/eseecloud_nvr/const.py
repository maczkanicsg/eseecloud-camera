"""Constants for the EseeCloud NVR integration."""

from datetime import timedelta

DOMAIN = "eseecloud_nvr"
VERSION = "0.7.0"  # keep in step with manifest.json; also refreshes the card in browsers
MANUFACTURER = "EseeCloud"

CONF_HTTP_PORT = "http_port"
CONF_KP2P_PORT = "kp2p_port"
CONF_DEVICE_ID = "device_id"

DEFAULT_USERNAME = "admin"
DEFAULT_HTTP_PORT = 80
DEFAULT_KP2P_PORT = 10000

OPT_LIVE_QUALITY = "live_quality"
OPT_IMAGE_QUALITY = "image_quality"
OPT_H264 = "h264"
OPT_DETECT = "detect"
OPT_ALERTS = "alerts"
OPT_PHONES = "phones"
OPT_PRESENCE = "presence"
OPT_KINDS = "kinds"
OPT_CAMERAS = "cameras"
OPT_INDOOR = "indoor"
OPT_OPEN = "open"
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

# Motion. While the recorder records because something moved, it says so; asked every second.
MOTION_INTERVAL = 1.0
MOTION_ERROR_PAUSE = 10.0
MOTION_LOST_AFTER = 5  # failed questions, then nothing moves any more

# Recorders may report a motion some seconds late, when the person has already gone, and they
# have a new still picture only every 10 seconds. So the last seconds of the
# small live video of each camera are kept, undecoded until something moves. This stays between
# the recorder and Home Assistant.
MEMORY_SPAN = 20.0
MEMORY_STEP = 1.0  # seconds between the pictures taken out of it
MEMORY_ERROR_PAUSE = 15.0
MEMORY_MOST = 16_000_000  # bytes per camera; a normal one needs about a tenth

# Recorders may overlook a motion. When
# something moves, the encoded pictures get much bigger, and that can be seen without decoding
# them. Then the kept video is looked at as well. It is only told if a person is found, not
# every vehicle. The pauses are shorter than what is kept, so nobody is missed in between.
STIR_TIMES = 2.5  # so much bigger than usual
STIR_USUAL = 300  # seconds the usual size is taken from
STIR_LEAST = 30  # seconds needed before the usual size is known
STIR_WAIT = 2.0  # let the person come into view
STIR_PAUSE = 5.0
STIR_CALM = 4.0  # over when it was quiet for so long
STIR_BREAK = 12.0  # after a look that found nothing
STIR_REST = 60.0  # after a person was told: the same one is not told again and again
STIR_EARLY = 20.0  # the recorder's late report of what was already told

# Following: on request (the action `follow`) the way of a person through the view is noted, one
# place a second, and told as an event. So an automation can know who came and who left.
SERVICE_FOLLOW = "follow"
EVENT_PATH = f"{DOMAIN}_path"
FOLLOW_MOST = 14400  # seconds
TRACE_PAUSE = 2.5
TRACE_QUIET = 6.0  # nobody in sight for so long: the way is complete
TRACE_MOST = 90.0
TRACE_LEAST = 3  # places

# Turning. A camera turns until it is told to stop; a finger that is lost must not turn it on and on.
TURN_SPEED = 4
TURN_LEAST = 0.2  # seconds, for a short tap
TURN_MOST = 5.0
TURN_THERE = 3.0  # until a saved position is reached
POSITION_FIRST = 11  # the lower numbers may be in use by the app of the maker
POSITIONS_MOST = 8

# Recognition: what was it? Pictures are looked at quickly at first, then now and then.
DETECTOR = "ncnn==1.0.20261020"
DETECT_BRISK = 25.0
DETECT_PAUSE = 0.3
DETECT_SLOW_PAUSE = 10.0
DETECT_LEAST = 8.0  # look at least this long, even if the motion is over
DETECT_GRACE = 6.0  # after a car or an animal, wait for the person with it
DETECT_TIMEOUT = 30.0
DETECT_LINGER = 60.0
DETECT_GIVE_UP = 3
QUIET_AFTER = 20.0
PERSON, VEHICLE, ANIMAL, NOTHING = "person", "vehicle", "animal", "nothing"
KINDS = [PERSON, VEHICLE, ANIMAL, NOTHING]  # the most important one first
SURE = {PERSON: 0.45, VEHICLE: 0.5, ANIMAL: 0.45}
CLEAR = 0.7  # less sure, and the recorder is silent: only somebody who moves is a person
MAYBE = 0.3  # a person this unsure counts when two pictures show one, at different places
LOW = 1.1  # wider than this for its height and not CLEAR: a cat or a dog, not a person

# Alerts to the phones.
KINDS_TOLD = [PERSON, VEHICLE]  # unless something else is chosen
ALERT_PAUSE = {PERSON: 180.0, VEHICLE: 600.0, ANIMAL: 600.0}  # per camera, until the next one
ALERT_LEFT = 120.0  # after the last one has left, who may still be seen on the way out
MUTE_HOURS = (1, 3)  # the buttons
MUTE_MOST = 1440  # minutes
PRESENCE_KINDS = ["person", "device_tracker", "zone", "binary_sensor", "input_boolean"]

CARD_URL = f"/{DOMAIN}/eseecloud-camera-card.js"
ATTR_IMAGE_TIME = "image_time"
ATTR_PREVIEW_TIME = "preview_time"
ATTR_POSITIONS = "positions"
