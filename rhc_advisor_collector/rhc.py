"""
Adapter that lets rhc's Collector framework (rhc-collector) trigger
insights-core's existing collection engine.

1. Implements the executable contract rhc-collector expects
   (<executable> collect, write into CWD, exit 0/non-zero).
2. Calls insights.collect.collect() - the same engine
   insights-client uses internally.
"""

import logging
import os
import shutil
import sys
import tomllib


logger = logging.getLogger(__name__)

# Exit codes. rhc-collector only cares about zero vs. non-zero,
# but we keep a couple of named values for our own log messages/tests.
EXIT_OK = 0
EXIT_USAGE_ERROR = 64
EXIT_COLLECTION_FAILED = 1

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
# Matches LogsDirectory=rhc-advisor-collector in the systemd unit.
LOG_FILE = "/var/log/rhc-advisor-collector/com.redhat.advisor.log"

CONFIG_FILE = "/etc/rhc-advisor-collector/rhc-advisor-collector.conf"

# stderr (the journal) only needs to flag problems; it's fixed and not
# something CONFIG_FILE's log_level controls.
CONSOLE_LOG_LEVEL = "WARNING"

# Default for the dedicated log file's level when log_level isn't set in
# CONFIG_FILE.
DEFAULT_FILE_LOG_LEVEL = "DEBUG"
DEFAULT_CMD_TIMEOUT = 120
DEFAULT_ROS_COLLECT = False

VALID_LOG_LEVELS = ("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG")


def _get_config_value(path, raw, key, validate_func, default_value):
    effective_value = default_value

    if key not in raw:
        logger.info("%s not specified in %s: using %s", key, path, default_value)
    elif validate_func(raw[key]):
        effective_value = raw[key]
        logger.info("Using the %s value for %s", effective_value, key)
    else:
        logger.warning("Invalid %s value %r in %s; using %s.", key, raw[key], path, default_value)
    return effective_value


def _load_config(path=CONFIG_FILE):
    """
    Reads CONFIG_FILE (TOML). A missing file, an unreadable/invalid file, or
    an individual setting with a bad value, logs a warning and falls back to
    default setting rather than aborting collection.
    """
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except:
        logger.warning("Could not read %s; using default configuration.", path)
        raw = {}

    config = {}
    config["log_level"] = _get_config_value(
        path,
        raw,
        "log_level",
        lambda log_level: isinstance(log_level, str) and log_level.upper() in VALID_LOG_LEVELS,
        DEFAULT_FILE_LOG_LEVEL,
    )
    config["cmd_timeout"] = _get_config_value(
        path,
        raw,
        "cmd_timeout",
        lambda cmd_timeout: isinstance(cmd_timeout, int)
        and not isinstance(cmd_timeout, bool)
        and cmd_timeout > 0,
        DEFAULT_CMD_TIMEOUT,
    )
    config["ros_collect"] = _get_config_value(
        path,
        raw,
        "ros_collect",
        lambda ros_collect: isinstance(ros_collect, bool),
        DEFAULT_ROS_COLLECT,
    )
    return config


def _setup_logging(log_level):
    """
    log_level configures only the dedicated log file; The console (stderr)
    stays at the fixed CONSOLE_LOG_LEVEL regardless.

    log_level must already be a resolved level name (one of VALID_LOG_LEVELS)
    - RHCAdvisorCollectorConfig/_load_config guarantees this, falling back to
    DEFAULT_FILE_LOG_LEVEL themselves when CONFIG_FILE didn't set one.
    """
    console_level = getattr(logging, CONSOLE_LOG_LEVEL)
    file_level = getattr(logging, log_level)

    root = logging.getLogger()
    # The root logger's own level gates both handlers, so it has to allow
    # through whichever of the two wants to see more.
    root.setLevel(min(console_level, file_level))

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(console_level)
    stream_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root.addHandler(stream_handler)

    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        file_handler = logging.FileHandler(LOG_FILE)
    except OSError:
        logger.warning(
            "Could not open %s for logging; continuing without it.", LOG_FILE, exc_info=True
        )
        return

    file_handler.setLevel(file_level)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root.addHandler(file_handler)


class RHCAdvisorCollectorConfig:
    """
    insights.collect.collect() and the datasources/Cleaner it drives only
    ever read these attributes off "client_config" (never anything from
    insights.client itself), so this supplies just them, all inert:

    - insights/collect.py:                            cmd_timeout, obfuscate
    - insights/cleaner/__init__.py (Cleaner.__init__): obfuscation_list
    - insights/specs/datasources/client_metadata.py:  ansible_host,
                                                       username, password,
                                                       offline, display_name,
                                                       obfuscation_list
    - insights/specs/datasources/pcp.py:              ros_collect
    """

    def __init__(self, path=CONFIG_FILE):
        values = _load_config(path)
        self.cmd_timeout = values["cmd_timeout"]
        self.ros_collect = values["ros_collect"]

        # Not read by insights-core; carried here only so callers have a
        # single object to pull both this and the real client_config from.
        self.log_level = values["log_level"]

    obfuscate = False
    obfuscation_list = None
    ansible_host = None
    username = ""
    password = ""
    offline = True
    display_name = None


def _flatten_into_cwd(output_path, cwd):
    """
    insights.collect.collect() writes into tmp_path/archive_name/, not
    directly into the caller's CWD. rhc-collector expects the final
    archive contents directly in the scratch working directory it set
    via cmd.Dir before tar/xz-ing it, so we move everything up one level
    and remove the now-empty intermediate directory.
    """
    for name in os.listdir(output_path):
        shutil.move(os.path.join(output_path, name), os.path.join(cwd, name))
    os.rmdir(output_path)


def collect(client_config):
    """
    Runs one collection into the current working directory. Returns an
    exit code (0 = success).
    """
    from insights import collect as core_collect

    cwd = os.getcwd()

    archive_name = core_collect.generate_archive_name()

    try:
        output_path, collect_errors = core_collect.collect(
            client_config=client_config,
            tmp_path=cwd,
            archive_name=archive_name,
            compress=False,  # rhc-collector does the tar/xz + upload itself
        )
    except Exception:
        logger.error("Core collection failed catastrophically.", exc_info=True)
        return EXIT_COLLECTION_FAILED

    if collect_errors:
        for exc_type, occurrences in collect_errors.items():
            for exc, component in occurrences:
                logger.warning(
                    "%s raised %s during collection of %s", component, exc_type.__name__, exc
                )

    _flatten_into_cwd(output_path, cwd)

    logger.info("Collection complete.")
    return EXIT_OK


def _main(argv=None):
    """
    Entry point implementing the Collector executable contract
    (rhc/doc/COLLECTORS.md): exactly one subcommand, collect.
    """
    argv = sys.argv[1:] if argv is None else argv
    prog = sys.argv[0] if sys.argv else __file__

    if argv != ["collect"]:
        sys.stderr.write("usage: {} collect\n".format(prog))
        return EXIT_USAGE_ERROR

    client_config = RHCAdvisorCollectorConfig()
    _setup_logging(client_config.log_level)
    return collect(client_config)


if __name__ == "__main__":
    sys.exit(_main())
