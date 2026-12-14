import logging


def setup_logging() -> None:
    """Show our own logs (app.*) in the terminal. Used by the API and the worker."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("pika").setLevel(logging.WARNING)  # pika is very chatty at INFO
