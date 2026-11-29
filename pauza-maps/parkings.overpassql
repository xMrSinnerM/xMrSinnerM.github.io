[out:json][timeout:900][maxsize:1073741824];
area["ISO3166-1"="ES"][admin_level=2]->.es;
(
  nwr["amenity"="parking"]["hgv"~"^(yes|designated)$"](area.es);
  nwr["amenity"="parking"]["parking"="truck"](area.es);
  nwr["highway"="services"](area.es);
  nwr["highway"="rest_area"](area.es);
  nwr["amenity"="fuel"]["hgv"~"^(yes|designated)$"](area.es);
);
out center tags;
