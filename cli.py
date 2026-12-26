"""A command-line interface for metar-weather-bot."""

import json
import os
from datetime import datetime
from typing import Any

import click
import pytz
import requests
from mastodon import Mastodon
from metar import Metar
from retry import retry
from rich import print


@click.group()
def cli() -> None:
    """Download, parse and post weather data from LAX airport."""


@cli.command()
def post() -> None:
    """Post to @LAXWeather on Mastodon."""
    # Read in data
    metar = json.load(open("./latest.json"))  # noqa: SIM115, PTH123  # left as is, no behavior change
    aqi = json.load(open("./aqi.json"))  # noqa: SIM115, PTH123  # left as is, no behavior change

    # Format the metar message
    dt = datetime.strptime(metar["local_time"], "%Y-%m-%d %H:%M:%S%z")
    message = f"LAX at {dt.strftime('%-I:%M %p')}\n\n"

    if metar["temperature"]:
        message += f"🌡️ {metar['temperature']}\n"

    if metar["dewpoint"]:
        message += f"🌫️ {metar['dewpoint']} dew point\n"

    if metar["wind"]:
        message += f"🌬️ {_clean_wind(metar['wind'])}\n"

    if metar["visibility"]:
        message += f"🔭 {metar['visibility']} visibility\n"

    if metar["sky"]:
        message += f"☁️ {metar['sky'].capitalize()}\n"

    if metar["pressure"]:
        message += f"⏱️ {metar['pressure']} air pressure\n"

    if metar["precipitation"]:
        s = metar["precipitation"].capitalize()
        if "thunder" in s:
            message += f"⛈️ {s}\n"
        elif "drizzle" in s or "rain" in s:
            message += f"🌧️ {s}\n"
        elif "snow" in s or "ice" in s:
            message += f"🌨️ {s}\n"
        else:
            message += f"🌧️ {s}\n"

    # Add EPA air quality data
    try:
        pm25 = next(d for d in aqi if d["parameterName"] == "PM2.5")
    except Exception:  # noqa: BLE001
        print("EPA data retrieval failed")
        pm25 = None
    if pm25 and pm25["nowcastAQI"] is not None and len(message) < 250:
        value = pm25["nowcastAQI"]
        message += f"{_aqi_icon(value)} {value} AQI\n"

    # Tack on some hashtags
    message += "\n#CAwx"

    # Post the message
    alt_text = "A screen capture from the @ABC7 web camera at LAX airport"

    print("🐘 Posting to @LAXWeather on Mastodon")
    masto = get_mastodon_client()
    media_obj = masto.media_post("./latest.jpg", description=alt_text)
    masto.status_post(message, media_ids=media_obj["id"])


def _aqi_icon(value: float) -> str:
    """Get the colored square for an Air Quality Index value.

    Args:
        value: The AQI reading.

    Returns:
        The emoji for the EPA category the reading falls in.

    Example:
        >>> _aqi_icon(42)
        '🟩'
    """
    for limit, icon in ((50, "🟩"), (100, "🟨"), (150, "🟧"), (200, "🟥"), (300, "🟪")):
        if value <= limit:
            return icon
    return "🟫"


def _clean_wind(s: str) -> str:
    """Spell out the compass abbreviation at the start of a wind report.

    Args:
        s: The wind string from the METAR report, like "NW at 5 mph".

    Returns:
        The text with the compass point spelled out and capitalized.

    Example:
        >>> _clean_wind("NW at 5 mph")
        'Northwest at 5 mph'
    """
    crosswalk = {
        "N": "North",
        "NNE": "North-northeast",
        "NE": "Northeast",
        "ENE": "East-northeast",
        "E": "East",
        "ESE": "East-southeast",
        "SE": "Southeast",
        "SSE": "South-southeast",
        "S": "South",
        "SSW": "South-southwest",
        "SW": "Southwest",
        "WSW": "West-southwest",
        "W": "West",
        "WNW": "West-Northwest",
        "NW": "Northwest",
        "NNW": "North-northwest",
    }
    for key, value in crosswalk.items():
        if s.startswith(key + " "):
            s = s.replace(key + " ", value + " ")
    return s.capitalize()


@cli.command()
def aqi() -> None:
    """Download Air Quality Index data from the EPA."""
    print("🏭 Downloading EPA air quality data")

    # Download the data
    api_key = os.getenv("EPA_API_KEY")
    url = f"https://www.airnowapi.org/aq/observation/current/ziplatlong/?format=application/json&zipCode=90045&API_KEY={api_key}"
    r = _request(url)

    # Write it out
    json.dump(r.json(), open("./aqi.json", "w"), indent=2)  # noqa: SIM115, PTH123  # left as is, no behavior change


@cli.command()
def metar() -> None:
    """Download the latest METAR weather report."""
    print("🌡️ Downloading METAR report")

    # Download the data
    url = "https://tgftp.nws.noaa.gov/data/observations/metar/stations/KLAX.TXT"
    r = _request(url)

    # Write out the raw report
    with open("./latest.txt", "w") as f:  # noqa: PTH123  # left as is
        f.write(r.text)

    # Parse out the report
    obs = Metar.Metar(r.text.split("\n")[1])

    d = {}

    d["temperature"] = obs.temp.string("F") if obs.temp else None
    d["dewpoint"] = obs.dewpt.string("F") if obs.dewpt else None
    d["wind"] = obs.wind()
    d["visibility"] = obs.visibility()
    if obs.runway:
        d["runway"] = obs.runway_visual_range()
    else:
        d["runway"] = None
    d["pressure"] = obs.press.string("mb") if obs.press else None
    d["sky"] = obs.sky_conditions()
    if obs.precip_1hr:
        d["precipitation"] = obs.precip_1hr.string("in")
    else:
        d["precipitation"] = None

    local_tz = pytz.timezone("America/Los_Angeles")
    assert obs.time, "METAR report has no observation time"
    local_time = obs.time.replace(tzinfo=pytz.utc).astimezone(local_tz)
    d["local_time"] = str(local_time)

    # Write it out
    json.dump(d, open("./latest.json", "w"), indent=2)  # noqa: SIM115, PTH123  # left as is, no behavior change


@cli.command()
def abc7() -> None:
    """Download the ABC7 live camera image."""
    print("📸 Downloading latest photo")

    # Download the data
    url = "https://cdns.abclocal.go.com/three/kabc/webcam/web1-2.jpg?w=630&r=16%3A9"
    r = _request(url, stream=True)

    # Write it out
    with open("./latest.jpg", "wb") as f:  # noqa: PTH123  # left as is
        f.writelines(r)


@retry(tries=3, delay=5, backoff=2)
def _request(url: str, **kwargs: Any) -> requests.Response:  # noqa: ANN401  # passed straight to requests
    """Fetch a URL, retrying on failure.

    Args:
        url: The address to download.
        **kwargs: Extra options passed straight to `requests.get`.

    Returns:
        The successful response. Errors are raised after the retries run out.

    Example:
        >>> _request("https://example.com")  # doctest: +SKIP
    """
    r = requests.get(url, **kwargs)  # noqa: S113  # no timeout today, kept to avoid a behavior change
    try:
        assert r.ok
    except AssertionError:
        r.raise_for_status()
    return r


def get_mastodon_client() -> Mastodon:
    """Build a Mastodon client from the credentials in the environment.

    Returns:
        A client ready to post to the API.

    Example:
        >>> get_mastodon_client()  # doctest: +SKIP
    """
    return Mastodon(
        client_id=os.getenv("MASTODON_CLIENT_KEY"),
        client_secret=os.getenv("MASTODON_CLIENT_SECRET"),
        access_token=os.getenv("MASTODON_ACCESS_TOKEN"),
        api_base_url="https://mastodon.palewi.re",
    )


if __name__ == "__main__":
    cli()
