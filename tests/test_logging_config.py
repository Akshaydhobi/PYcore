from io import StringIO

from pycore.logging_config import configure_logging


def test_logging_writes_records_without_duplicate_handlers() -> None:
    logger = configure_logging("INFO")
    handler = next(handler for handler in logger.handlers if hasattr(handler, "_pycore_handler"))
    stream = StringIO()
    previous_stream = handler.setStream(stream)
    original_handler_count = len(logger.handlers)
    original_level = logger.level

    try:
        configure_logging("DEBUG")
        logger.info("logging-check")
    finally:
        handler.setStream(previous_stream)
        logger.setLevel(original_level)

    assert len(logger.handlers) == original_handler_count
    assert "logging-check" in stream.getvalue()
