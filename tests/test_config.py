import logging

from rhc_advisor_collector import rhc


def test_missing_file_uses_defaults(conf_path):
    config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.log_level == "DEBUG"
    assert config.cmd_timeout == rhc.DEFAULT_CMD_TIMEOUT
    assert config.ros_collect == rhc.DEFAULT_ROS_COLLECT


def test_valid_overrides_are_applied(conf_path, write_conf):
    write_conf(conf_path, 'log_level = "debug"\ncmd_timeout = 60\nros_collect = true\n')
    config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.log_level == "debug"
    assert config.cmd_timeout == 60
    assert config.ros_collect is True


def test_invalid_log_level_falls_back(conf_path, write_conf, caplog):
    write_conf(conf_path, 'log_level = "BOGUS"\n')
    with caplog.at_level(logging.WARNING, logger=rhc.logger.name):
        config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.log_level == "DEBUG"
    assert len(caplog.records) == 1


def test_invalid_cmd_timeout_falls_back(conf_path, write_conf, caplog):
    for bad_value in ("cmd_timeout = -5\n", "cmd_timeout = 0\n", 'cmd_timeout = "60"\n'):
        write_conf(conf_path, bad_value)
        with caplog.at_level(logging.WARNING, logger=rhc.logger.name):
            config = rhc.RHCAdvisorCollectorConfig(conf_path)
        assert config.cmd_timeout == rhc.DEFAULT_CMD_TIMEOUT, bad_value


def test_invalid_ros_collect_falls_back(conf_path, write_conf, caplog):
    write_conf(conf_path, 'ros_collect = "yes"\n')
    with caplog.at_level(logging.WARNING, logger=rhc.logger.name):
        config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.ros_collect is False


def test_malformed_toml_falls_back_to_full_defaults(conf_path, write_conf, caplog):
    write_conf(conf_path, "not = valid = toml")
    with caplog.at_level(logging.WARNING, logger=rhc.logger.name):
        config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.log_level == "DEBUG"
    assert config.cmd_timeout == rhc.DEFAULT_CMD_TIMEOUT
    assert config.ros_collect is False


def test_fixed_attributes(conf_path):
    config = rhc.RHCAdvisorCollectorConfig(conf_path)
    assert config.obfuscate is False
    assert config.obfuscation_list is None
    assert config.ansible_host is None
    assert config.username == ""
    assert config.password == ""
    assert config.offline is True
    assert config.display_name is None
