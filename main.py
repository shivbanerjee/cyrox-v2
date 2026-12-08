import logging

from cyrox.bot import Cyrox
from cyrox.config import load_settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    bot = Cyrox(settings)
    bot.run(settings.token, log_handler=None)


if __name__ == "__main__":
    main()
