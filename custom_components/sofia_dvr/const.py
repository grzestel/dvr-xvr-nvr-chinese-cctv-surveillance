"""Constants for the Sofia DVR integration."""

DOMAIN = "sofia_dvr"

DEFAULT_PORT = 34567
DEFAULT_USERNAME = "admin"
DEFAULT_RTSP_PORT = 554
DEFAULT_SCAN_INTERVAL = 60
MOTION_SAFETY_TIMEOUT = 300  # s, clear motion if device never sends "Stop"

CONF_HASH_TYPE = "hash_type"
CONF_RTSP_ENABLED = "rtsp_enabled"
CONF_RTSP_PORT = "rtsp_port"
CONF_RTSP_STREAM = "rtsp_stream"  # legacy (<=1.1.2): "main" / "extra"
CONF_CAMERA_MAIN = "camera_main_stream"
CONF_CAMERA_SUB = "camera_sub_stream"
CONF_RTSP_URL_TEMPLATE = "rtsp_url_template"

HASH_MD5 = "md5"
HASH_PLAIN = "plain"

STREAM_MAIN = "main"
STREAM_EXTRA = "extra"

# Standard XMEye RTSP URL. Placeholders: host, port, username, password, channel (1-based), stream (0/1)
DEFAULT_RTSP_TEMPLATE = (
    "rtsp://{host}:{port}/user={username}&password={password}"
    "&channel={channel}&stream={stream}.sdp?real_stream"
)

EVENT_ALARM = "sofia_dvr_alarm"

MOTION_EVENTS = {"VideoMotion", "MotionDetect", "HumanDetect", "humanDetect", "FaceDetect", "VideoAnalyze"}
HUMAN_EVENTS = {"HumanDetect", "humanDetect", "PedestrianDetect", "FaceDetect"}

SERVICE_PTZ = "ptz"
SERVICE_SYNC_TIME = "sync_time"

CONF_MOTION_ENABLED = "motion_enabled"
CONF_ALARM_PUSH = "alarm_push"
CONF_POLL_INTERVAL = "motion_poll_interval"
CONF_HUMAN_ENABLED = "human_enabled"
CONF_VIDEO_LOSS_ENABLED = "video_loss_enabled"
CONF_RECORDING_ENABLED = "recording_enabled"
CONF_ENCODING_ENABLED = "encoding_sensors"
CONF_PTZ_CHANNELS = "ptz_channels"  # list of 0-based channels with PTZ controls
ENCODING_REFRESH = 600  # s, encoding settings rarely change

DEFAULT_POLL_INTERVAL = 5  # s, motion polling when alarm push is unavailable/disabled; 0 = off

# option key -> binary sensor key, default
SENSOR_OPTIONS = {
    "motion": (CONF_MOTION_ENABLED, True),
    "human": (CONF_HUMAN_ENABLED, False),
    "video_loss": (CONF_VIDEO_LOSS_ENABLED, False),
    "recording": (CONF_RECORDING_ENABLED, False),
}


def camera_streams(options) -> tuple[bool, bool]:
    """Which camera entities to create: (main stream, sub stream)."""
    legacy_sub = options.get(CONF_RTSP_STREAM) == STREAM_EXTRA
    main = options.get(CONF_CAMERA_MAIN, not legacy_sub)
    sub = options.get(CONF_CAMERA_SUB, legacy_sub)
    if not main and not sub:
        main = True
    return main, sub


def ptz_channels(options) -> set[int]:
    """Channels for which PTZ control entities are enabled."""
    return {int(c) for c in options.get(CONF_PTZ_CHANNELS, [])}

LOG_REFRESH = 6 * 3600  # s, how often to scan the event log for the last start
LOG_DAYS = 365
BOOT_LOG_KEYWORDS = ("reboot", "restart", "poweron", "power on", "startup", "start up", "boot")
