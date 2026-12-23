"""python -m epaper_home --config config.json              run the server
   python -m epaper_home --config config.json --once DIR   read Home Assistant once and draw every page into DIR"""
import argparse
import os
import sys
import time

from . import config
from .homeassistant import HomeAssistant
from .server import App, serve


def main():
    parser = argparse.ArgumentParser(prog="epaper_home", description="Home pages for an e-paper panel.")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--once", metavar="DIR", help="draw the pages into DIR and stop")
    args = parser.parse_args()
    url, token = os.environ.get("HASS_URL"), os.environ.get("HASS_TOKEN")
    if not url or not token:
        sys.exit("Set HASS_URL and HASS_TOKEN (a long-lived access token) in the environment.")
    try:
        cfg = config.load(args.config)
    except (OSError, ValueError) as error:
        sys.exit("%s: %s" % (args.config, error))
    client = HomeAssistant(url, token)
    if not args.once:
        return serve(cfg, client)
    app = App(cfg, client)
    failed = app.refresh()
    if "states" in failed:
        sys.exit("No answer from Home Assistant, no pages drawn: %s" % failed["states"])
    missing = config.state_entities(cfg) - set(app.store.read("states")["data"])
    if missing:
        print("Home Assistant does not know: " + ", ".join(sorted(missing)))
    os.makedirs(args.once, exist_ok=True)
    for name in config.PAGE_NAMES:
        path = os.path.join(args.once, name + ".png")
        app.draw(name, time.time()).save(path)
        print(path)


if __name__ == "__main__":
    main()
