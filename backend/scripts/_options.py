"""The options that several scripts share, each declared once."""

from pathlib import Path

from scripts._cli import Parser, tr

SCALES = ("1:10000", "1:25000", "1:50000", "1:100000")


def add_point(parser: Parser, *, required: bool, buffer_km: float = 5.0) -> None:
    """Add a point in degrees and the radius of the area around it."""
    parser.option(
        "--latitude",
        tr("szerokość geograficzna (WGS84)", "latitude (WGS84)"),
        old=("--lat",),
        kind=float,
        required=required,
        unit="deg",
    )
    parser.option(
        "--longitude",
        tr("długość geograficzna (WGS84)", "longitude (WGS84)"),
        old=("--lon",),
        kind=float,
        required=required,
        unit="deg",
    )
    if not required:
        parser.needs("--longitude", "--latitude")
    parser.option(
        "--buffer-km",
        tr("promień obszaru wokół punktu", "radius of the area around the point"),
        old=("--buffer",),
        kind=float,
        default=buffer_km,
        unit="km",
    )


def add_scale(parser: Parser) -> None:
    """Add the scale of the NMT sheets."""
    parser.option(
        "--scale",
        tr("skala arkuszy NMT", "scale of the NMT sheets"),
        choices=SCALES,
        default=SCALES[0],
    )


def add_metadata_cache(parser: Parser, text: str) -> None:
    """Add the file of Kartograf's metadata cache."""
    parser.option("--metadata-cache-file", text, old=("--metadata-cache",), kind=Path)


def add_waterbodies(parser: Parser) -> None:
    """Add the handling of the water bodies."""
    parser.section(tr("zbiorniki wodne", "water bodies"))
    parser.option(
        "--waterbody-mode",
        tr(
            "auto: klasyfikacja z BDOT10k; none: pomiń; albo ścieżka pliku "
            ".gpkg/.shp, którego zbiorniki są bezodpływowe",
            "auto: classified from BDOT10k; none: skip; or the path of a .gpkg/.shp "
            "file whose water bodies are endorheic",
        ),
        default="none",
    )
    parser.option(
        "--waterbody-min-area-m2",
        tr(
            "najmniejszy zbiornik; mniejsze są pomijane",
            "the smallest water body; smaller ones are ignored",
        ),
        old=("--waterbody-min-area",),
        kind=float,
        unit="m2",
    )


def add_units_options(parser: Parser, file_text: str) -> None:
    """Add the processing by PGW units (ADR-071): the units, their catchments."""
    parser.section(
        tr("przetwarzanie jednostkami PGW", "processing by PGW units (ADR-071)")
    )
    parser.option("--units-file", file_text, old=("--units",), kind=Path, exists=True)
    parser.option(
        "--units-catchments-file",
        tr(
            "zlewnie (np. MPHP) grupowane w jednostki, każda do jednostki, z którą ma "
            "największą część wspólną",
            "catchments (e.g. of the MPHP) grouped into the units, each to the unit it "
            "overlaps most",
        ),
        old=("--units-catchments",),
        kind=Path,
        exists=True,
    )
    parser.option(
        "--units-catchments-layer",
        tr(
            "warstwa zlewni (domyślnie pierwsza)",
            "layer of the catchments (default: the first)",
        ),
    )
    parser.option(
        "--units-catchments-key",
        tr("pole klucza zlewni", "field of the key of a catchment"),
        default="ID_HYD_10",
    )
    parser.option(
        "--units-scratch-dir",
        tr(
            "katalog plików roboczych przebiegu, usuwanych po nim",
            "directory of the scratch of the run, removed after it",
        ),
        kind=Path,
    )
    parser.switch(
        "--resume",
        tr(
            "wznów przerwany przebieg o tych samych danych i ustawieniach",
            "resume a stopped run with the same inputs and settings",
        ),
        default=True,
    )
    for name in ("--units-catchments-file", "--units-scratch-dir", "--resume"):
        parser.needs(name, "--units-file")
    parser.needs("--units-catchments-layer", "--units-catchments-file")


def add_dem_dir(parser: Parser) -> None:
    """Add the directory of the rasters the pipeline saved."""
    parser.option(
        "--dem-dir",
        tr(
            "katalog rastrów pipeline'u (domyślnie DEM_DIR)",
            "directory of the rasters of the pipeline (default: DEM_DIR)",
        ),
        kind=Path,
        exists=True,
    )


def add_polygons(parser: Parser) -> None:
    """Add the layer of polygons a script reads: its file, layer and key."""
    parser.option(
        "--input-file",
        tr("GeoPackage z wielokątami", "GeoPackage of the polygons"),
        old=("--input",),
        kind=Path,
        required=True,
        exists=True,
    )
    parser.option(
        "--layer",
        tr(
            "warstwa wielokątów (domyślnie jedyna w pliku)",
            "layer of the polygons (default: the only one)",
        ),
    )
    parser.option(
        "--key",
        tr(
            "pole o wartości różnej dla każdego wielokąta",
            "field with a unique value per polygon",
        ),
        required=True,
    )


def add_raster(parser: Parser, text: str) -> None:
    """Add the raster a script draws and the CRS it may lack."""
    parser.option(
        "--input-file", text, old=("--input",), kind=Path, required=True, exists=True
    )
    parser.option(
        "--source-crs",
        tr(
            "układ rastra bez zapisanego układu, np. EPSG:2180",
            "CRS of a raster that names none, e.g. EPSG:2180",
        ),
    )


def add_image(parser: Parser) -> None:
    """Add the PNG a script draws, its metadata and its size."""
    parser.option("--output", tr("plik PNG", "the PNG file"), kind=Path, required=True)
    add_metadata_output(parser)
    add_max_size(parser)


def add_metadata_output(parser: Parser) -> None:
    """Add the JSON file with the bounds and the values of a drawn raster."""
    parser.option(
        "--meta-output",
        tr("plik JSON z metadanymi", "the JSON file of the metadata"),
        old=("--meta",),
        kind=Path,
        required=True,
    )


def add_max_size(parser: Parser) -> None:
    """Add the longest side of a drawn image."""
    parser.option(
        "--max-size",
        tr("najdłuższy bok obrazu w pikselach", "longest side of the image in pixels"),
        kind=int,
        default=1024,
    )


def add_hillshade(parser: Parser) -> None:
    """Add the hillshade blended with the colours of the elevation."""
    parser.switch(
        "--hillshade",
        tr("cieniowanie rzeźby", "blend the colours with a hillshade"),
        default=True,
    )
