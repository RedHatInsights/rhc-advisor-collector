import logging
from unittest import mock

import pytest

from rhc_advisor_collector import rhc


@pytest.fixture
def isolated_root_logger(tmp_path):
    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    original_level = root_logger.level
    tmp_log_file = tmp_path / "com.redhat.advisor.log"

    with mock.patch.object(rhc, "LOG_FILE", str(tmp_log_file)):
        yield root_logger, original_handlers

    for handler in list(root_logger.handlers):
        if handler not in original_handlers:
            root_logger.removeHandler(handler)
            handler.close()
    root_logger.setLevel(original_level)


def _handler_levels(root_logger, original_handlers):
    stream_level = file_level = None
    for handler in root_logger.handlers:
        if handler in original_handlers:
            continue
        if isinstance(handler, logging.FileHandler):
            file_level = handler.level
        elif isinstance(handler, logging.StreamHandler):
            stream_level = handler.level
    return stream_level, file_level


def test_default_log_level_splits_console_and_file_levels(isolated_root_logger):
    root_logger, original_handlers = isolated_root_logger
    rhc._setup_logging(rhc.DEFAULT_FILE_LOG_LEVEL)
    stream_level, file_level = _handler_levels(root_logger, original_handlers)
    assert stream_level == logging.WARNING
    assert file_level == logging.DEBUG


def test_explicit_log_level_only_changes_file_handler(isolated_root_logger):
    root_logger, original_handlers = isolated_root_logger
    rhc._setup_logging("ERROR")
    stream_level, file_level = _handler_levels(root_logger, original_handlers)
    assert stream_level == logging.WARNING
    assert file_level == logging.ERROR


def test_unwritable_log_directory_does_not_raise(isolated_root_logger, caplog, tmp_path):
    root_logger, original_handlers = isolated_root_logger
    nonexistent_log_file = tmp_path / "nonexistent" / "rhc-advisor-collector.log"
    with mock.patch.object(rhc, "LOG_FILE", str(nonexistent_log_file)), mock.patch(
        "os.makedirs", side_effect=OSError("boom")
    ), caplog.at_level(logging.WARNING, logger=rhc.logger.name):
        rhc._setup_logging(rhc.DEFAULT_FILE_LOG_LEVEL)
    stream_level, file_level = _handler_levels(root_logger, original_handlers)
    assert stream_level == logging.WARNING
    assert file_level is None
