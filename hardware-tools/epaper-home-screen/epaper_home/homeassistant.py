"""The reads this project makes from Home Assistant's REST API: states and history. Nothing here can command a device."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from .rules import climate_word
from .timefmt import parse_time


class HomeAssistant:
    def __init__(self, url, token):
        self.url = url.rstrip("/")                          # "http://host/" + "/api" makes "//api"
        self.headers = {"Authorization": "Bearer " + token}

    def _get(self, path, timeout):
        request = urllib.request.Request(self.url + path, headers=self.headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    def states(self, ids):
        """{entity: {"state", "attributes", "last_changed"}} for the given entities."""
        keep = ("state", "attributes", "last_changed")
        return {s["entity_id"]: {k: s.get(k) for k in keep}
                for s in self._get("/api/states", 20) if s["entity_id"] in ids}

    def _history(self, ids, start, end, **options):
        if not ids:
            return []
        # A start time without an offset would be read as Home Assistant's local time.
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
        query = urllib.parse.urlencode(dict(options, filter_entity_id=",".join(sorted(ids)), end_time=iso(end)))
        path = "/api/history/period/%s?%s" % (urllib.parse.quote(iso(start)), query)
        return [rows for rows in self._get(path, 90) if rows]

    def history(self, ids, start, end):
        """{entity: [[epoch, state], ...]}"""
        rows = self._history(ids, start, end, minimal_response="", no_attributes="")
        return {r[0]["entity_id"]: [[parse_time(p["last_changed"]), p["state"]] for p in r if p.get("last_changed")]
                for r in rows}

    def climate_history(self, ids, start, end):
        """{entity: [[epoch, "heat" | "cool" | "fan" | "idle" | "off" | None], ...]}

        Whether a heater runs is in the hvac_action attribute, so this read needs the attributes, asks for
        attribute-only changes too, and dates each row by last_updated (last_changed moves only with the state).
        """
        out = {}
        for rows in self._history(ids, start, end, significant_changes_only="0"):
            series = []
            for p in rows:
                word = climate_word(p["state"], p.get("attributes") or {})
                if not series or series[-1][1] != word:
                    series.append([parse_time(p.get("last_updated") or p.get("last_changed")), word])
            out[rows[0]["entity_id"]] = series
        return out
