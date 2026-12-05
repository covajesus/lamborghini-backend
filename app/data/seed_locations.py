"""Chile regions, communes, and street suggestion seed data."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class RegionSeed:
    id: int
    slug: str
    name: str
    sort_order: int
    active: bool = True


@dataclass(slots=True)
class CommuneSeed:
    id: int
    region_id: int
    slug: str
    name: str
    sort_order: int
    active: bool = True


@dataclass(slots=True)
class StreetSeed:
    id: int
    commune_id: int
    street: str
    active: bool = True


def _slug(value: str) -> str:
    table = str.maketrans(
        {
            "á": "a",
            "é": "e",
            "í": "i",
            "ó": "o",
            "ú": "u",
            "ñ": "n",
            "ü": "u",
            "Á": "a",
            "É": "e",
            "Í": "i",
            "Ó": "o",
            "Ú": "u",
            "Ñ": "n",
            "'": "",
            "’": "",
        }
    )
    cleaned = value.translate(table).lower().strip()
    out = []
    prev_dash = False
    for ch in cleaned:
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
        elif not prev_dash:
            out.append("-")
            prev_dash = True
    return "".join(out).strip("-")


# region_id -> commune names (practical coverage for checkout)
_REGION_COMMUNES: list[tuple[str, str, list[str]]] = [
    ("reg-15", "Arica y Parinacota", ["Arica", "Camarones", "Putre", "General Lagos"]),
    ("reg-01", "Tarapacá", ["Iquique", "Alto Hospicio", "Pozo Almonte", "Pica", "Huara"]),
    (
        "reg-02",
        "Antofagasta",
        ["Antofagasta", "Mejillones", "Calama", "Tocopilla", "San Pedro de Atacama", "Taltal"],
    ),
    ("reg-03", "Atacama", ["Copiapó", "Caldera", "Vallenar", "Huasco", "Chañaral", "Diego de Almagro"]),
    (
        "reg-04",
        "Coquimbo",
        ["La Serena", "Coquimbo", "Ovalle", "Illapel", "Vicuña", "Andacollo", "Los Vilos"],
    ),
    (
        "reg-05",
        "Valparaíso",
        [
            "Valparaíso",
            "Viña del Mar",
            "Quilpué",
            "Villa Alemana",
            "Concón",
            "San Antonio",
            "Quillota",
            "Los Andes",
            "San Felipe",
            "Casablanca",
        ],
    ),
    (
        "reg-13",
        "Región Metropolitana",
        [
            "Santiago",
            "Providencia",
            "Las Condes",
            "Vitacura",
            "Lo Barnechea",
            "Ñuñoa",
            "La Reina",
            "Macul",
            "Peñalolén",
            "La Florida",
            "Puente Alto",
            "Maipú",
            "Cerrillos",
            "Estación Central",
            "Quinta Normal",
            "Independencia",
            "Recoleta",
            "Huechuraba",
            "Conchalí",
            "Renca",
            "Quilicura",
            "Pudahuel",
            "Cerro Navia",
            "Lo Prado",
            "San Miguel",
            "San Joaquín",
            "La Cisterna",
            "El Bosque",
            "Pedro Aguirre Cerda",
            "Lo Espejo",
            "La Granja",
            "San Ramón",
            "La Pintana",
            "San Bernardo",
            "Buin",
            "Colina",
            "Lampa",
            "Melipilla",
            "Talagante",
            "Peñaflor",
        ],
    ),
    (
        "reg-06",
        "O’Higgins",
        ["Rancagua", "Machalí", "San Fernando", "Santa Cruz", "Rengo", "San Vicente", "Pichilemu"],
    ),
    (
        "reg-07",
        "Maule",
        ["Talca", "Curicó", "Linares", "Constitución", "Cauquenes", "Molina", "San Javier"],
    ),
    ("reg-16", "Ñuble", ["Chillán", "Chillán Viejo", "San Carlos", "Bulnes", "Yungay", "Quirihue"]),
    (
        "reg-08",
        "Biobío",
        ["Concepción", "Talcahuano", "Los Ángeles", "Coronel", "Chiguayante", "San Pedro de la Paz", "Lota"],
    ),
    (
        "reg-09",
        "La Araucanía",
        ["Temuco", "Padre Las Casas", "Villarrica", "Pucón", "Angol", "Nueva Imperial", "Victoria"],
    ),
    ("reg-14", "Los Ríos", ["Valdivia", "La Unión", "Río Bueno", "Panguipulli", "Los Lagos", "Paillaco"]),
    (
        "reg-10",
        "Los Lagos",
        ["Puerto Montt", "Osorno", "Castro", "Ancud", "Puerto Varas", "Calbuco", "Frutillar"],
    ),
    ("reg-11", "Aysén", ["Coyhaique", "Puerto Aysén", "Chile Chico", "Cochrane", "Cisnes"]),
    (
        "reg-12",
        "Magallanes",
        ["Punta Arenas", "Puerto Natales", "Porvenir", "Cabo de Hornos", "Laguna Blanca"],
    ),
]

_STREETS_BY_COMMUNE_SLUG: dict[str, list[str]] = {
    "santiago": [
        "Avenida Libertador Bernardo O'Higgins",
        "Calle Estado",
        "Calle Ahumada",
        "Calle Huérfanos",
        "Calle Moneda",
        "Calle San Diego",
        "Avenida Santa Rosa",
        "Calle San Antonio",
        "Calle Bandera",
        "Calle Mac Iver",
    ],
    "providencia": [
        "Avenida Providencia",
        "Avenida Nueva Providencia",
        "Calle Manuel Montt",
        "Calle Pedro de Valdivia",
        "Calle Eliodoro Yáñez",
        "Calle Antonio Varas",
        "Avenida Los Leones",
        "Calle Suecia",
    ],
    "las-condes": [
        "Avenida Apoquindo",
        "Avenida Las Condes",
        "Avenida El Bosque Norte",
        "Avenida Isidora Goyenechea",
        "Calle Enrique Foster Norte",
        "Avenida Alonso de Córdova",
        "Calle Rosario Norte",
        "Avenida Presidente Kennedy",
    ],
    "vitacura": [
        "Avenida Vitacura",
        "Avenida Alonso de Córdova",
        "Avenida Nueva Costanera",
        "Calle Juan XXIII",
        "Avenida Bicentenario",
        "Calle Tabancura",
    ],
    "nunoa": [
        "Avenida Irarrázaval",
        "Avenida Grecia",
        "Calle José Pedro Alessandri",
        "Avenida Vicuña Mackenna",
        "Calle Campo de Deportes",
        "Avenida José Arrieta",
    ],
    "maipu": [
        "Avenida Pajaritos",
        "Avenida Los Pajaritos",
        "Calle Alberto Llona",
        "Avenida 5 de Abril",
        "Calle Carmen",
        "Avenida Américo Vespucio",
    ],
    "puente-alto": [
        "Avenida Concha y Toro",
        "Avenida Vicuña Mackenna",
        "Calle Eyzaguirre",
        "Avenida Nonato Coo",
        "Calle El Peral",
    ],
    "vina-del-mar": [
        "Avenida Libertad",
        "Avenida San Martín",
        "Calle Valparaíso",
        "Avenida Alicia",
        "Calle 1 Norte",
        "Avenida Agua Santa",
    ],
    "valparaiso": [
        "Avenida Argentina",
        "Calle Condell",
        "Avenida Errázuriz",
        "Calle Serrano",
        "Avenida Pedro Montt",
        "Calle Esmeralda",
    ],
    "concepcion": [
        "Avenida Arturo Prat",
        "Calle Barros Arana",
        "Avenida Paicaví",
        "Calle O'Higgins",
        "Avenida Los Carrera",
        "Calle Castellón",
    ],
    "la-serena": [
        "Avenida Francisco de Aguirre",
        "Calle Balmaceda",
        "Avenida El Santo",
        "Calle Brasil",
        "Avenida Cuatro Esquinas",
    ],
    "antofagasta": [
        "Avenida Argentina",
        "Calle Prat",
        "Avenida Grecia",
        "Calle Washington",
        "Avenida Edmundo Pérez Zujovic",
    ],
    "temuco": [
        "Avenida Alemania",
        "Calle Manuel Montt",
        "Avenida Caupolicán",
        "Calle Prat",
        "Avenida Pedro de Valdivia",
    ],
    "puerto-montt": [
        "Avenida Diego Portales",
        "Calle Urmeneta",
        "Avenida Juan Soler Manfredini",
        "Calle Antonio Varas",
        "Avenida Presidente Ibáñez",
    ],
}


def seed_regions() -> list[RegionSeed]:
    """
    @return: Chile region seed rows
    """
    rows: list[RegionSeed] = []
    for index, (_legacy_id, name, _) in enumerate(_REGION_COMMUNES, start=1):
        rows.append(
            RegionSeed(
                id=index,
                slug=_slug(name),
                name=name,
                sort_order=index,
            )
        )
    return rows


def seed_communes() -> list[CommuneSeed]:
    """
    @return: Chile commune seed rows
    """
    rows: list[CommuneSeed] = []
    commune_id = 0
    for region_index, (_legacy_id, _, communes) in enumerate(_REGION_COMMUNES, start=1):
        for index, name in enumerate(communes, start=1):
            commune_id += 1
            slug = _slug(name)
            rows.append(
                CommuneSeed(
                    id=commune_id,
                    region_id=region_index,
                    slug=slug,
                    name=name,
                    sort_order=index,
                )
            )
    return rows


def seed_street_suggestions() -> list[StreetSeed]:
    """
    @return: Street autocomplete seed rows for major communes
    """
    communes_by_slug = {item.slug: item for item in seed_communes()}
    rows: list[StreetSeed] = []
    street_id = 0
    for commune_slug, streets in _STREETS_BY_COMMUNE_SLUG.items():
        commune = communes_by_slug.get(commune_slug)
        if not commune:
            continue
        for street in streets:
            street_id += 1
            rows.append(
                StreetSeed(
                    id=street_id,
                    commune_id=commune.id,
                    street=street,
                )
            )
    return rows
