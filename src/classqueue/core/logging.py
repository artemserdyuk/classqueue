import logging
import sys

import structlog
from structlog.types import Processor


def configure_logging(level: str) -> None:
    """Configure JSON logging for the application and Uvicorn."""

    shared_processors: list[Processor] = [
        # Merge request-scoped context variables.
        structlog.contextvars.merge_contextvars,
        # Add the logger name.
        structlog.stdlib.add_logger_name,
        # Add the log level.
        structlog.stdlib.add_log_level,
        # Add the event timestamp in UTC.
        structlog.processors.TimeStamper(
            fmt="iso",
            utc=True,
        ),
    ]

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
    )

    # Direct logs to the standard output stream.
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Attach Uvicorn loggers to the common configuration.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        server_logger = logging.getLogger(name)
        server_logger.handlers.clear()
        server_logger.setLevel(logging.NOTSET)
        server_logger.propagate = True

    # HTTP requests will be logged by a custom middleware.
    logging.getLogger("uvicorn.access").disabled = True
