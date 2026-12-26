"""Rebuild cities.zip offline with geonamescache==1.3.0 (build-time only)."""
from collections import defaultdict
from importlib.metadata import distribution
import json
import re
import zipfile

import geonamescache


def build():
    places=defaultdict(dict)
    for row in geonamescache.GeonamesCache().get_cities().values():
        code=row["countrycode"]
        if not re.fullmatch("[A-Z]{2}",code) or not row["timezone"]:
            continue
        city=(row["timezone"],round(row["longitude"],2),round(row["latitude"],2))
        names={row["name"].casefold()}
        for alias in row["alternatenames"]:
            if re.fullmatch(r"[\u3400-\u9fff]+",alias):
                names.add(alias)
                if alias.endswith("市") and len(alias)>2:
                    names.add(alias[:-1])
        for name in names:
            # Do not silently choose between different cities with the same name.
            if places[code].setdefault(name,city)!=city:
                places[code][name]=None
    dist=distribution("geonamescache")
    with zipfile.ZipFile("cities.zip","w",zipfile.ZIP_DEFLATED) as out:
        for code,data in sorted(places.items()):
            out.writestr(code+".json",json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")))
        out.writestr("NOTICE.txt",f"City index derived from GeoNames via geonamescache {dist.version}. "
                     "Names filtered and coordinates rounded. https://www.geonames.org/ "
                     "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/")
        out.writestr("LICENSE.txt",dist.read_text("LICENSE"))


if __name__=="__main__":
    build()
