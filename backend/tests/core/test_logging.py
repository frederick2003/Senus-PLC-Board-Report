import json

import pytest
import structlog

from app.core.config import Settings
from app.core.logging import configure_logging


def test_console_rendering_when_json_disabled(
    test_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(test_settings.model_copy(update={"log_json": False}))

    structlog.get_logger().info("report_built", period="FY2025")

    output = capsys.readouterr().out
    assert "report_built" in output
    with pytest.raises(json.JSONDecodeError):
        json.loads(output)


def test_log_level_filters_lower_levels(
    test_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(test_settings.model_copy(update={"log_level": "WARNING"}))

    structlog.get_logger().info("too_quiet")
    structlog.get_logger().warning("loud_enough")

    output = capsys.readouterr().out
    assert "too_quiet" not in output
    assert json.loads(output)["event"] == "loud_enough"


def test_configure_logging_can_be_called_repeatedly(
    test_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(test_settings.model_copy(update={"log_json": False}))
    configure_logging(test_settings)

    structlog.get_logger().info("reconfigured")

    assert json.loads(capsys.readouterr().out)["event"] == "reconfigured"
