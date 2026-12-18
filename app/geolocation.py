import requests
from app.config import get_settings

class GeoServiceProvider:
    def search_location(self, text):
        raise NotImplementedError

class StadiaMaps(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "Stadia Maps"
        self.api_key = kwargs.get("api_key")
        
    def search_location(self, text):
        """
            See https://docs.stadiamaps.com/geocoding-search-autocomplete/autocomplete
        """
        url = f"https://api.stadiamaps.com/geocoding/v2/autocomplete?text={text}&api_key={self.api_key}"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

class MapTiler(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "MapTiler"
        self.api_key = kwargs.get("api_key")

    def search_location(self, text):
        """
            See https://docs.maptiler.com/cloud/api/geocoding/#tag/geocoding/GET/geocoding/{query}.json
        """
        url = f"https://api.maptiler.com/geocoding/{text}.json?bbox=5.9559%2C45.818%2C10.4921%2C47.8084&proximity=8.528509%2C47.3774434&language=de%2Cen&country=sk%2Ccz&excludeTypes=false&fuzzyMatch=true&autocomplete=true&worldview=ch&key={self.api_key}"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

class LocationIQ(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "LocationIQ"
        self.api_key = kwargs.get("api_key")

    def search_location(self, text):
        """
            See https://docs.locationiq.com/docs/autocomplete
        """
        url = f"https://api.locationiq.com/v1/autocomplete?key={self.api_key}&q={text}"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

class Geoapify(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "Geoapify"
        self.api_key = kwargs.get("api_key")

    def search_location(self, text):
        """
            See https://www.geoapify.com/address-autocomplete/
        """
        url = f"https://api.geoapify.com/v1/geocode/autocomplete?text={text}&bias=proximity:-73.9857,40.7484&format=json&apiKey={self.api_key}"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

class Nominatim(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "Nominatim"

    def search_location(self, text):
        """
            See https://nominatim.org/release-docs/develop/api/Search/
        """
        url = f"https://nominatim.openstreetmap.org/search?<params>"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

class Photon(GeoServiceProvider):
    def __init__(self, **kwargs):
        self.service_provider = "Photon"

    def search_location(self, text):
        """
            See https://photon.komoot.io/  https://wiki.openstreetmap.org/wiki/Photon#API
        """
        url = f"photon.komoot.io/api/?q={text}&lat=52.3879&lon=13.0582"
        locations = []
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except:
            pass
        return locations

# See also https://wiki.openstreetmap.org/wiki/Overpass_API

GEOSERVICES_MAP = {
    "stadiamaps": StadiaMaps,
    "maptiler": MapTiler,
    "locationiq": LocationIQ,
    "geoapify": Geoapify,
    "nomimatim": Nominatim,
    "photon": Photon
}

def get_geolocation_service(service_name):
    settings = get_settings()
    api_key = None
    geolocation_service = None

    if service_name == "stadiamaps":
        api_key = settings.stadia_maps_api_key
    if service_name == "maptiler":
        api_key = settings.maptiler_api_key
    if service_name == "locationiq":
        api_key = settings.locationiq_api_key
    if service_name == "geoapify":
        api_key = settings.geoapify_api_key

    if not api_key and service_name not in ["nomimatim", "photon"]:
        return

    service_provider = GEOSERVICES_MAP.get(service_name)
    if service_provider:
        geolocation_service = service_provider(
            api_key = api_key
        )
    return geolocation_service

def search_geolocation(text):
    locations = []
    for service_name in GEOSERVICES_MAP:
        geolocation_service = get_geolocation_service(service_name)
        if not geolocation_service:
            continue
        locations = geolocation_service.search_location(text)
        if locations:
            break
    return locations