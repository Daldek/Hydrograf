"""Message catalogue of the errors of the REST API and the scripts (ERR-6, AGI-6.4).

Code refers to a message by its English ID. Each message has an English text, which
answers requests without ``Accept-Language`` and fills the error document of a script
(AGI-9.2), and a Polish text for ``Accept-Language: pl`` (the interface sends it) and
for the human-readable lines of a script. A text may use ``{name}`` fields, which the
details of the error fill in; a message may also carry a hint, the one line that tells
how to fix the call (ERR-5). Codes, ``details`` keys and reasons do not depend on the
language.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

type Language = Literal["en", "pl"]


@dataclass(frozen=True)
class Message:
    """One message of the catalogue in both languages.

    Attributes
    ----------
    en : str
        English text.
    pl : str
        Polish text.
    hint_en : str or None
        English line telling how to fix the problem.
    hint_pl : str or None
        Polish line telling how to fix the problem.
    """

    en: str
    pl: str
    hint_en: str | None = None
    hint_pl: str | None = None

    def text(self, lang: Language) -> str:
        """Return the text in ``lang``."""
        return self.pl if lang == "pl" else self.en

    def hint(self, lang: Language) -> str | None:
        """Return the hint in ``lang``, or None when the message has none."""
        return self.hint_pl if lang == "pl" else self.hint_en


MESSAGES: Final[dict[str, Message]] = {
    # --- Request validation and the framework ---
    "invalid_request": Message(
        "The request has invalid values: {fields}.",
        "Żądanie zawiera nieprawidłowe wartości: {fields}.",
        "See errors[] for each value.",
        "Szczegóły każdej wartości są w errors[].",
    ),
    "unknown_collection": Message(
        "Hydrograf has no collection {collection}.",
        "Hydrograf nie ma kolekcji {collection}.",
        "The collections are listed at /ogcapi/collections.",
        "Kolekcje wymienia /ogcapi/collections.",
    ),
    "unknown_tile_matrix_set": Message(
        "The tiles have no tile matrix set {tms}.",
        "Kafelki nie mają układu {tms}.",
        "Use {allowed}.",
        "Użyj {allowed}.",
    ),
    "unknown_tile": Message(
        "There is no tile {z}/{row}/{col} (matrix, row, column).",
        "Nie ma kafelka {z}/{row}/{col} (poziom, wiersz, kolumna).",
    ),
    "route_not_found": Message(
        "No such route: {path}.",
        "Nie ma takiego adresu: {path}.",
    ),
    "method_not_supported": Message(
        "{method} is not supported on {path}.",
        "Metoda {method} nie jest obsługiwana dla {path}.",
        "Allowed methods: {allowed}.",
        "Dozwolone metody: {allowed}.",
    ),
    "http_error": Message(
        "The request failed with HTTP status {status}.",
        "Żądanie nie powiodło się: status HTTP {status}.",
    ),
    "internal_error": Message(
        "An internal error occurred.",
        "Wystąpił błąd wewnętrzny.",
        "Try again later; if it persists, report it with the date and time of the "
        "request.",
        "Spróbuj ponownie później; jeśli błąd się powtarza, zgłoś go, podając datę "
        "i godzinę żądania.",
    ),
    # --- The settings of the server ---
    "setting_refused": Message(
        "A setting of the server cannot be used: {cause}.",
        "Nie można użyć ustawienia serwera: {cause}.",
    ),
    "database_url_password": Message(
        "{variable} holds the database's password.",
        "{variable} zawiera hasło bazy danych.",
        "Leave the password out of the address and put it alone in the file "
        "POSTGRES_PASSWORD_FILE names.",
        "Usuń hasło z adresu i zapisz samo hasło w pliku, który wskazuje "
        "POSTGRES_PASSWORD_FILE.",
    ),
    # --- Admin authentication ---
    "admin_key_not_configured": Message(
        "No admin API key is set on the server.",
        "Serwer nie ma ustawionego klucza API administratora.",
        "Put it in the file keys/hydrograf-admin.key of the configuration directory "
        "or in the one HYDROGRAF_ADMIN_API_KEY_FILE names; ADMIN_API_KEY is not read.",
        "Zapisz go w pliku keys/hydrograf-admin.key w katalogu konfiguracji albo w "
        "pliku, który wskazuje HYDROGRAF_ADMIN_API_KEY_FILE; zmienna ADMIN_API_KEY "
        "nie jest czytana.",
    ),
    "admin_key_missing": Message(
        "The admin API key is missing.",
        "Brak klucza API administratora.",
        "Send it in the X-Admin-Key header.",
        "Wyślij go w nagłówku X-Admin-Key.",
    ),
    "admin_key_invalid": Message(
        "The admin API key is invalid.",
        "Nieprawidłowy klucz API administratora.",
        "Send the configured key in the X-Admin-Key header.",
        "Wyślij skonfigurowany klucz w nagłówku X-Admin-Key.",
    ),
    # --- Admin panel ---
    "stats_period_reversed": Message(
        "The period ends before it begins: from {first} to {last}.",
        "Okres kończy się przed początkiem: od {first} do {last}.",
        "Give `from` no later than `to`.",
        "Podaj datę początkową (from) nie późniejszą niż końcowa (to).",
    ),
    "unknown_cleanup_target": Message(
        "Unknown cleanup target: {target}.",
        "Nie wiadomo, co wyczyścić: {target}.",
        "Use one of: {allowed}.",
        "Użyj jednej z wartości: {allowed}.",
    ),
    "filename_missing": Message(
        "No filename was provided.",
        "Nie podano nazwy pliku.",
        "Send the file in the `file` field of a multipart form.",
        "Wyślij plik w polu `file` formularza multipart.",
    ),
    "invalid_file_type": Message(
        "Invalid file type: {suffix}. Allowed: {allowed}.",
        "Nieprawidłowy typ pliku: {suffix}. Dozwolone: {allowed}.",
    ),
    "file_too_large": Message(
        "File too large: {size_mb:.1f} MB (maximum {max_mb} MB).",
        "Plik jest za duży: {size_mb:.1f} MB (maksimum {max_mb} MB).",
    ),
    "invalid_filename": Message(
        "Invalid filename.",
        "Nieprawidłowa nazwa pliku.",
    ),
    "invalid_boundary_file": Message(
        "Invalid boundary file: {cause}",
        "Nieprawidłowy plik granicy: {cause}",
    ),
    "invalid_geodata": Message(
        "The uploaded file is not valid geodata.",
        "Wgrany plik nie zawiera poprawnych danych przestrzennych.",
    ),
    "boundary_file_missing": Message(
        "Boundary file not found: {filename}.",
        "Nie znaleziono pliku granicy: {filename}.",
        "Upload the boundary file first.",
        "Najpierw wgraj plik granicy.",
    ),
    "bootstrap_running": Message(
        "Bootstrap is already running.",
        "Bootstrap jest już uruchomiony.",
        "Wait for it to finish or cancel it.",
        "Poczekaj na jego zakończenie albo anuluj go.",
    ),
    "bootstrap_not_running": Message(
        "No bootstrap process is running.",
        "Żaden proces bootstrap nie jest uruchomiony.",
    ),
    "bootstrap_source_required": Message(
        "Exactly one of bbox, sheets or boundary_file must be provided.",
        "Podaj obszar w dokładnie jeden sposób: bbox (prostokąt), sheets (arkusze) "
        "albo boundary_file (plik granicy).",
    ),
    "invalid_sheet_code": Message(
        "Invalid sheet code: {sheet}.",
        "Nieprawidłowe godło arkusza: {sheet}.",
    ),
    "invalid_bbox": Message(
        "Invalid bbox: {cause}.",
        "Nieprawidłowy prostokąt (bbox): {cause}.",
        "Use min_lon,min_lat,max_lon,max_lat in WGS84.",
        "Podaj min_lon,min_lat,max_lon,max_lat w stopniach (WGS84).",
    ),
    "bootstrap_start_failed": Message(
        "Cannot start bootstrap: {cause}",
        "Nie można uruchomić bootstrapu: {cause}",
    ),
    "path_outside_project": Message(
        "The path must be within the project directory.",
        "Ścieżka musi leżeć w katalogu projektu.",
    ),
    "source_file_missing": Message(
        "File not found: {path}.",
        "Nie znaleziono pliku: {path}.",
    ),
    # --- Feedback ---
    "feedback_not_found": Message(
        "Feedback {feedback_id} not found.",
        "Nie znaleziono zgłoszenia {feedback_id}.",
    ),
    "feedback_store_failed": Message(
        "The feedback could not be stored.",
        "Nie udało się zapisać zgłoszenia.",
        "Try again later.",
        "Spróbuj ponownie później.",
    ),
    "feedback_list_failed": Message(
        "The feedback list could not be read.",
        "Nie udało się odczytać listy zgłoszeń.",
    ),
    "feedback_update_failed": Message(
        "The feedback could not be updated.",
        "Nie udało się zaktualizować zgłoszenia.",
    ),
    "feedback_delete_failed": Message(
        "The feedback could not be deleted.",
        "Nie udało się usunąć zgłoszenia.",
    ),
    # --- The instance ---
    "layer_missing": Message(
        "This instance has no layer {layer}.",
        "Ten serwer nie ma warstwy {layer}.",
        "The layers it has are those of layers describe.",
        "Jego warstwy podaje polecenie layers describe.",
    ),
    "instance_not_described": Message(
        "This instance has no description of its data.",
        "Ten serwer nie ma opisu swoich danych.",
        "Write it with scripts.write_instance_info on the server.",
        "Zapisz go na serwerze skryptem scripts.write_instance_info.",
    ),
    # --- The public service (ADR-084) ---
    "request_limit": Message(
        "Too many requests. Try again in {retry_after_s} s.",
        "Zbyt wiele żądań. Spróbuj ponownie za {retry_after_s} s.",
    ),
    "terms_not_configured": Message(
        "This deployment serves no terms of use.",
        "Ten serwer nie udostępnia regulaminu.",
    ),
    # --- The catalog and the jobs of /api/v1 (ADR-091) ---
    "unknown_command": Message(
        "Hydrograf has no command {command}.",
        "Hydrograf nie ma polecenia {command}.",
        "Commands: {allowed}.",
        "Polecenia: {allowed}.",
    ),
    "run_as_job": Message(
        "{command} runs only as a job: its run can outlast a request.",
        "Polecenie {command} działa tylko jako zadanie: obliczenie może trwać dłużej "
        "niż żądanie.",
        'Start it with POST /api/v1/jobs {{"command": "{command}", "options": '
        "{{…}}}} and follow jobs/<id>.",
        'Uruchom je przez POST /api/v1/jobs {{"command": "{command}", "options": '
        "{{…}}}} i sprawdzaj jego stan pod adresem jobs/<id>.",
    ),
    "not_a_job": Message(
        "{command} is not served as a job.",
        "Polecenie {command} nie jest uruchamiane jako zadanie.",
        "Call its route {path}; jobs run {allowed}.",
        "Wywołaj je pod adresem {path}; jako zadania działają: {allowed}.",
    ),
    "job_limit": Message(
        "{limit} of your jobs are running already.",
        "Liczba Twoich trwających zadań osiągnęła limit: {limit}.",
        "Wait until one ends, or cancel one, then start the next.",
        "Poczekaj, aż jedno się skończy, albo anuluj jedno z nich, a potem uruchom "
        "następne.",
    ),
    "job_expired": Message(
        "This server keeps no job {job_id}: a job is kept an hour after it ends and "
        "a restart of the server forgets the ended ones.",
        "Ten serwer nie ma już zadania {job_id}: przechowuje je przez godzinę po "
        "zakończeniu, a jego restart usuwa zakończone zadania.",
        "Start the job again.",
        "Uruchom zadanie ponownie.",
    ),
    "job_running": Message(
        "The job {job_id} has not ended yet.",
        "Zadanie {job_id} jeszcze się nie zakończyło.",
        "Ask for its result once GET jobs/{job_id} shows that it ended.",
        "Pobierz wynik, gdy GET jobs/{job_id} pokaże, że zadanie się zakończyło.",
    ),
    "job_interrupted": Message(
        "The job {job_id} was interrupted by a restart of the server and has no "
        "result.",
        "Zadanie {job_id} przerwał restart serwera; nie ma wyniku.",
        "Start the job again.",
        "Uruchom zadanie ponownie.",
    ),
    "job_failed": Message(
        "The job could not be run.",
        "Nie udało się wykonać zadania.",
    ),
    # --- Settings of the deployment ---
    "basemap_catalogue_unreadable": Message(
        "The kit's catalogue of base maps cannot be read: {path}.",
        "Nie można odczytać wykazu podkładów mapy: {path}.",
        "Copy nogat-basemaps.json from Nogat's kit into frontend/nogat/ again, byte "
        "for byte.",
        "Skopiuj ponownie nogat-basemaps.json z pakietu Nogat do frontend/nogat/, bez "
        "żadnych zmian.",
    ),
    "basemap_unknown": Message(
        "{option} of {source} names a base map the kit's catalogue does not have: "
        "{value}.",
        "{option} w {source} wskazuje podkład, którego nie ma w wykazie podkładów: "
        "{value}.",
        "Use the ids of the catalogue: {known}.",
        "Użyj identyfikatorów z wykazu: {known}.",
    ),
    "basemaps_invalid": Message(
        "basemaps of {source} is not a list of base map ids: {value}.",
        "basemaps w {source} nie jest listą identyfikatorów podkładów: {value}.",
        'Give a list of texts, e.g. basemaps = ["openfreemap", "gugik-ortho"]; '
        "[] offers none.",
        'Podaj listę identyfikatorów, np. basemaps = ["openfreemap", "gugik-ortho"]; '
        "pusta lista [] nie udostępnia żadnego podkładu.",
    ),
    "basemap_mirrors_invalid": Message(
        "basemap_mirrors of {source} has a wrong value: {value}.",
        "basemap_mirrors w {source} ma błędną wartość: {value}.",
        "Give a table of catalogue ids to the http or https addresses of the "
        "deployment's copies, e.g. basemap_mirrors = {{ openfreemap = "
        '"https://tiles.example.org/planet" }}.',
        "Podaj dla identyfikatora z wykazu adres http lub https własnej kopii "
        "podkładu, np. basemap_mirrors = {{ openfreemap = "
        '"https://tiles.example.org/planet" }}.',
    ),
    "basemap_extra_invalid": Message(
        "basemap_extra of {source} has a wrong {field}: {value}.",
        "basemap_extra w {source} ma błędną wartość {field}: {value}.",
        "Give a list of tables with id, name, kind (xyz, wms or vector), url (http "
        "or https), attribution and, optionally, grayscale (true or false); each id "
        "unique, not none and not an id of the kit's catalogue.",
        "Podaj listę wpisów z polami id, name, kind (xyz, wms albo vector), url (http "
        "lub https), attribution i opcjonalnie grayscale (true albo false); id nie "
        "mogą się powtarzać ani być równe none lub identyfikatorom z wykazu.",
    ),
    "basemap_extra_missing": Message(
        "An own base map of basemap_extra in {source} has no {field}: {value}.",
        "Własny podkład z basemap_extra w {source} nie ma pola {field}: {value}.",
        "Give a list of tables with id, name, kind (xyz, wms or vector), url (http "
        "or https), attribution and, optionally, grayscale (true or false); each id "
        "unique, not none and not an id of the kit's catalogue.",
        "Podaj listę wpisów z polami id, name, kind (xyz, wms albo vector), url (http "
        "lub https), attribution i opcjonalnie grayscale (true albo false); id nie "
        "mogą się powtarzać ani być równe none lub identyfikatorom z wykazu.",
    ),
    # --- Watershed and hydrograph ---
    "catchment_graph_unavailable": Message(
        "The catchment graph is not loaded.",
        "Serwer nie wczytał jeszcze danych o zlewniach (grafu zlewni).",
        "Try again in a moment.",
        "Spróbuj ponownie za chwilę.",
    ),
    "no_catchment_at_point": Message(
        "No catchment at this point.",
        "Nie znaleziono zlewni cząstkowej w tym miejscu.",
        "Click inside a catchment area.",
        "Kliknij w obszarze zlewni.",
    ),
    "catchment_cell_not_stored": Message(
        "The processing of the terrain left this cell out of the stored "
        "sub-catchments.",
        "Przetwarzanie terenu pominęło to miejsce (komórkę rastra) przy zapisie zlewni "
        "cząstkowych.",
        "Use the nearest place on a stream that works, {nearest_distance_m:.0f} m "
        "away: {nearest_latitude:.6f}, {nearest_longitude:.6f}. It drains "
        "{nearest_area_km2:.3f} km², this cell {area_km2:.3f} km².",
        "Użyj najbliższego działającego miejsca na cieku, {nearest_distance_m:.0f} m "
        "dalej: {nearest_latitude:.6f}, {nearest_longitude:.6f}. Spływa do niego woda "
        "z {nearest_area_km2:.3f} km², a do tej komórki z {area_km2:.3f} km².",
    ),
    "catchment_cells_not_stored": Message(
        "The processing of the terrain left this cell and the stream beside it out of "
        "the stored sub-catchments.",
        "Przetwarzanie terenu pominęło to miejsce (komórkę rastra) i ciek obok niego "
        "przy zapisie zlewni cząstkowych.",
        "Choose a place on a stream more than 50 m from here.",
        "Wybierz miejsce na cieku dalej niż 50 m stąd.",
    ),
    "catchment_too_large": Message(
        "The catchment ({area_km2:.1f} km²) exceeds the SCS-CN limit of "
        "{limit_km2} km².",
        "Zlewnia ({area_km2:.1f} km²) jest za duża dla metody SCS-CN (najwyżej "
        "{limit_km2} km²).",
        "Choose a point that drains a smaller catchment.",
        "Wybierz punkt o mniejszej zlewni.",
    ),
    "boundary_build_failed": Message(
        "The catchment boundary could not be built.",
        "Nie udało się zbudować granicy zlewni.",
    ),
    "delineation_failed": Message(
        "The watershed could not be delineated.",
        "Nie udało się wyznaczyć zlewni.",
    ),
    "delineation_preview_failed": Message(
        "The watershed preview could not be built.",
        "Nie udało się wyznaczyć podglądu zlewni.",
    ),
    "precise_window_too_large": Message(
        "The watershed of this point is too large for the precise mode: its window "
        "of the rasters has {cells} cells, more than the {max_cells} allowed.",
        "Zlewnia tego punktu jest za duża dla trybu dokładnego: obejmujący ją fragment "
        "rastra ma {cells} komórek, więcej niż dopuszczalne {max_cells}.",
        "Give threshold_m2 to delineate it from the precomputed sub-catchments.",
        "Podaj próg threshold_m2, by wyznaczyć ją ze zlewni cząstkowych.",
    ),
    "raster_grids_differ": Message(
        "The DEM is not on the grid of the flow directions: its transform or its "
        "shape differs.",
        "Raster NMT nie leży na siatce kierunków spływu: ma inną transformację albo "
        "inne wymiary.",
        "Contact the administrator.",
        "Skontaktuj się z administratorem.",
    ),
    # --- Network delineation (ADR-080) ---
    "network_point_off_stream": Message(
        "Point {point_id} lies more than {snap_m:g} m from a stream of the "
        "{threshold_m2} m² network.",
        "Punkt {point_id} leży dalej niż {snap_m:g} m od cieku sieci o progu "
        "{threshold_m2} m².",
        "Place the point on a stream drawn on the map.",
        "Postaw punkt na cieku narysowanym na mapie.",
    ),
    "network_point_outside": Message(
        "Point {point_id} does not drain to the closing section {outlet_id}.",
        "Woda z punktu {point_id} nie spływa do przekroju zamykającego {outlet_id}.",
        "Move the point onto a stream above the closing section.",
        "Przesuń punkt na ciek powyżej przekroju zamykającego.",
    ),
    "network_points_coincide": Message(
        "Points {point_ids} fall on the same node of the network: one point at a "
        "node already divides the catchment into the streams that join there.",
        "Punkty {point_ids} trafiają w ten sam węzeł sieci: jeden punkt w węźle już "
        "dzieli zlewnię na cieki, które się w nim łączą.",
        "Remove one of them or move it more than 50 m from the node.",
        "Usuń jeden z nich albo przesuń go dalej niż 50 m od węzła.",
    ),
    "network_window_too_large": Message(
        "The catchment of the closing section is too large for a network: its "
        "window of the rasters has {cells} cells, more than the {max_cells} allowed.",
        "Zlewnia przekroju zamykającego jest za duża, by wyznaczyć sieć: obejmujący ją "
        "fragment rastra ma {cells} komórek, więcej niż dopuszczalne {max_cells}.",
        "Choose a closing section that drains a smaller catchment.",
        "Wybierz przekrój zamykający o mniejszej zlewni.",
    ),
    "network_rasters_missing": Message(
        "Rasters of the terrain are missing: {rasters}.",
        "Brakuje rastrów terenu: {rasters}.",
        "Contact the administrator.",
        "Skontaktuj się z administratorem.",
    ),
    "network_area_mismatch": Message(
        "The elements of the network do not add up to the catchment of the closing "
        "section: {elements_cells} cells against {watershed_cells}.",
        "Elementy sieci nie sumują się do zlewni przekroju zamykającego: "
        "{elements_cells} komórek wobec {watershed_cells}.",
    ),
    "network_delineation_busy": Message(
        "Another network is being delineated: this request waited {wait_s:g} s.",
        "Trwa wyznaczanie innej sieci: to żądanie czekało {wait_s:g} s.",
        "Try again in a moment.",
        "Spróbuj ponownie za chwilę.",
    ),
    "network_delineation_failed": Message(
        "The network could not be delineated.",
        "Nie udało się wyznaczyć sieci.",
    ),
    "network_preview_failed": Message(
        "The preview of the network could not be built.",
        "Nie udało się zbudować podglądu sieci.",
    ),
    "lutz_parameters_missing": Message(
        "The Lutz method needs flow_path_length_km, length_to_centroid_km and "
        "flow_path_equal_area_slope_m_per_m.",
        "Metoda Lutza wymaga długości najdłuższej drogi spływu (flow_path_length_km), "
        "długości do środka ciężkości zlewni (length_to_centroid_km) i spadku "
        "wyrównanego drogi spływu (flow_path_equal_area_slope_m_per_m).",
        "Delineate the watershed on this server, whose filled DEM gives the "
        "equal-area slope of the longest flow path, or give it in the morphometry.",
        "Wyznacz zlewnię na tym serwerze, który liczy spadek wyrównany z wypełnionego "
        "NMT, albo podaj go w morfometrii.",
    ),
    "snyder_parameters_missing": Message(
        "The Snyder model needs flow_path_length_km and length_to_centroid_km in the "
        "catchment parameters.",
        "Model Snydera wymaga w parametrach zlewni długości najdłuższej drogi spływu "
        "(flow_path_length_km) i długości do środka ciężkości zlewni "
        "(length_to_centroid_km).",
    ),
    "unknown_attribution_line": Message(
        "custom_precipitation brings the line „{line}”, which is not a line of the "
        "{provider} data that derived_from names.",
        "Seria opadu zawiera wiersz „{line}”, którego nie ma wśród wierszy danych "
        "{provider} wskazanych w derived_from.",
        "Send the lines of the file the series was read from unchanged, as "
        "Obserwator's series export writes them; export a file of an older Obserwator "
        "again.",
        "Wyślij bez zmian wiersze pliku, z którego pochodzi seria, tak jak zapisuje je "
        "eksport szeregu Obserwatora; plik ze starszego Obserwatora wyeksportuj "
        "ponownie.",
    ),
    "attribution_line_without_origin": Message(
        "custom_precipitation brings the line „{line}” without derived_from, which "
        "names the data the series came from.",
        "Seria opadu zawiera wiersz „{line}”, ale nie podaje w derived_from, z jakich "
        "danych pochodzi.",
        "Set derived_from to imgw or chmu, or leave the lines out for data of your "
        "own.",
        "Ustaw derived_from na imgw lub chmu, a przy własnych danych pomiń te wiersze.",
    ),
    "storm_not_whole_steps": Message(
        "The duration of {duration_min:g} min is not a whole number of time steps of "
        "{timestep_min:g} min: a design hyetograph is made of whole steps.",
        "Czas trwania {duration_min:g} min nie jest wielokrotnością kroku czasowego "
        "{timestep_min:g} min: hietogram projektowy składa się z całych kroków.",
        "Choose a time step that divides the duration.",
        "Wybierz krok, który dzieli czas trwania bez reszty.",
    ),
    "tc_inputs_missing": Message(
        "The time of concentration by the {method} method needs: {missing}.",
        "Czas koncentracji metodą {method} wymaga: {missing}.",
        "Give tc_runoff_coeff (FAA's C) or tc_retardance (Kerby's N) in the request "
        "and the missing watershed fields in the morphometry (advanced mode), or "
        "choose another method.",
        "Podaj w żądaniu tc_runoff_coeff (C metody FAA) albo tc_retardance (N metody "
        "Kerby'ego), a brakujące parametry zlewni w morfometrii (tryb zaawansowany), "
        "albo wybierz inną metodę.",
    ),
    # Hydrolog's refusals by the reasons of Nogat's computation standard (CMP-3.1,
    # CMP-3.2; core/hydrolog_refusals.py)
    "formula_input_outside_physical_range": Message(
        "{option} = {value} is outside its physical range {range} (formula {formula}).",
        "Wartość {option} = {value} jest poza zakresem fizycznym {range} (wzór "
        "{formula}).",
    ),
    "formula_input_invalid_type": Message(
        "{option} is not a number (formula {formula}).",
        "{option} nie jest liczbą (wzór {formula}).",
    ),
    "formula_physical_condition": Message(
        "A physical condition of the formula {formula} is not met ({constraint}): "
        "{text}",
        "Niespełniony warunek fizyczny wzoru {formula} ({constraint}): {text}",
    ),
    "formula_precondition_failed": Message(
        "A condition of applicability of the formula {formula} is not met "
        "({constraint}): {text}",
        "Niespełniony warunek stosowalności wzoru {formula} ({constraint}): {text}",
    ),
    "lutz_centroid_beyond_length": Message(
        "Lutz's method: the length to the centroid Lc cannot exceed the length of the "
        "longest flow path L: both run from the outlet, Lc along the main channel to "
        "its point nearest the centroid of the watershed, L to the divide.",
        "Metoda Lutza: długość do środka ciężkości zlewni Lc nie może być większa od "
        "długości najdłuższej drogi spływu L. Obie mierzy się od przekroju "
        "zamykającego: Lc wzdłuż cieku głównego do jego punktu położonego najbliżej "
        "środka ciężkości zlewni, L do działu wodnego.",
        "Correct length_to_centroid_km or flow_path_length_km (advanced mode).",
        "Popraw Lc albo najdłuższą drogę spływu (tryb zaawansowany).",
    ),
    "lutz_shares_over_area": Message(
        "Lutz's method: the shares of urbanised land U and of forest W together "
        "cannot exceed 100% of the watershed.",
        "Metoda Lutza: udział terenów zurbanizowanych U i udział lasów W razem nie "
        "mogą przekroczyć 100% powierzchni zlewni.",
        "Correct urban_percent or forest_percent (advanced mode).",
        "Popraw udział terenów zurbanizowanych albo lasów (tryb zaawansowany).",
    ),
    "kerby_kirpich_overland_not_shorter": Message(
        "Kerby-Kirpich: the longest flow path must be longer than its overland "
        "segment: the method times the rest of the path as channel flow.",
        "Kerby–Kirpich: najdłuższa droga spływu musi być dłuższa od odcinka spływu "
        "powierzchniowego, bo metoda liczy resztę drogi jako przepływ korytem.",
        "Choose another method of the time of concentration, or correct "
        "flow_path_length_km or overland_length_km (advanced mode).",
        "Wybierz inną metodę czasu koncentracji albo popraw najdłuższą drogę spływu "
        "lub długość spływu powierzchniowego (tryb zaawansowany).",
    ),
    "invalid_parameters": Message(
        "Invalid parameters: {cause}",
        "Nieprawidłowe parametry: {cause}",
    ),
    "hydrograph_failed": Message(
        "The hydrograph could not be generated.",
        "Nie udało się wygenerować hydrogramu.",
    ),
    # --- Terrain profile and depressions ---
    "profile_geometry_type": Message(
        "The geometry must be a GeoJSON LineString.",
        "Geometria musi być obiektem GeoJSON typu LineString.",
    ),
    "profile_too_few_coordinates": Message(
        "A LineString needs at least 2 coordinates.",
        "Linia (LineString) wymaga co najmniej 2 punktów.",
    ),
    "dem_unavailable": Message(
        "The DEM raster is not available.",
        "Raster wysokości terenu (NMT) nie jest dostępny.",
        "Contact the administrator.",
        "Skontaktuj się z administratorem.",
    ),
    "cn_missing": Message(
        "The watershed has no curve number (CN): its land cover or its soil groups "
        "are missing.",
        "Zlewnia nie ma parametru CN: brakuje danych o pokryciu terenu albo o grupach "
        "glebowych.",
        "Give the CN (morphometry.cn), or ask the operator to load the land cover and "
        "the soil groups (soil.default_hsg for an area without soil data).",
        "Podaj CN (morphometry.cn, w trybie zaawansowanym) albo poproś administratora "
        "o wczytanie pokrycia terenu i grup glebowych (soil.default_hsg dla obszaru "
        "bez danych o glebie).",
    ),
    "cn_not_determined": Message(
        "The CN of the watershed cannot be determined: neither the database nor "
        "Kartograf's data have its land cover with soil groups.",
        "Nie można wyznaczyć CN zlewni: ani baza, ani dane Kartografa nie mają jej "
        "pokrycia terenu z grupami glebowymi.",
        "Give the CN with --cn, or load the data with scripts.bootstrap (steps 4 and "
        "5; soil.default_hsg for an area without soil data).",
        "Podaj CN opcją --cn albo wczytaj dane skryptem scripts.bootstrap (kroki 4 i "
        "5; soil.default_hsg dla obszaru bez danych o glebie).",
    ),
    "no_elevation_data": Message(
        "There is no elevation data for the line.",
        "Brak danych wysokościowych dla podanej linii.",
    ),
    "profile_failed": Message(
        "The terrain profile could not be extracted.",
        "Nie udało się wyznaczyć profilu terenu.",
    ),
    "depressions_failed": Message(
        "The depressions could not be read.",
        "Nie udało się odczytać zagłębień terenu.",
    ),
    # --- Point identification ---
    "no_data_at_point": Message(
        "There is no data at this point: it lies outside the area of Hydrograf's data.",
        "Brak danych w tym miejscu: punkt leży poza obszarem danych Hydrografa.",
        "Click inside the area covered by the data.",
        "Kliknij w obszarze objętym danymi.",
    ),
    "identify_failed": Message(
        "The information about the point could not be read.",
        "Nie udało się odczytać informacji o punkcie.",
    ),
    # --- The command lines of the scripts (AGI-3.3) ---
    "cli_unknown_command": Message(
        "{value} is no command: a script takes only options.",
        "{value} to nie jest polecenie: skrypt przyjmuje tylko opcje.",
        "Every value has an option of its own, see --help.",
        "Każda wartość ma swoją opcję, zobacz --help.",
    ),
    "cli_unknown_option": Message(
        "Unknown option {flag}.",
        "Nieznana opcja {flag}.",
        "See --help; an option is written in full.",
        "Zobacz --help; opcję pisze się w całości.",
    ),
    "cli_missing_option": Message(
        "The option {flag} is required.",
        "Brak wymaganej opcji {flag}.",
        "Give {flag}; --help describes it.",
        "Podaj {flag}; opisuje ją --help.",
    ),
    "cli_one_of_missing": Message(
        "One of these options is required: {options}.",
        "Wymagana jest jedna z opcji: {options}.",
        "Give one of them.",
        "Podaj jedną z nich.",
    ),
    "cli_option_needs": Message(
        "The option {flag} needs {needs}.",
        "Opcja {flag} wymaga {needs}.",
        "Give {needs} too, or leave {flag} out.",
        "Podaj też {needs} albo pomiń {flag}.",
    ),
    "cli_missing_value": Message(
        "The option {flag} needs a value.",
        "Opcja {flag} wymaga wartości.",
        "Give a value after {flag}.",
        "Podaj wartość po {flag}.",
    ),
    "cli_repeated_option": Message(
        "The option {flag} takes one value and is given more than once.",
        "Opcja {flag} przyjmuje jedną wartość, a podano ją więcej niż raz.",
        "Give {flag} once.",
        "Podaj {flag} raz.",
    ),
    "cli_exclusive_options": Message(
        "These options exclude each other: {options}.",
        "Te opcje wykluczają się: {options}.",
        "Keep one of them.",
        "Zostaw jedną z nich.",
    ),
    "cli_not_integer": Message(
        "The option {flag}: {value} is not an integer.",
        "Opcja {flag}: {value} to nie jest liczba całkowita.",
    ),
    "cli_not_number": Message(
        "The option {flag}: {value} is not a number.",
        "Opcja {flag}: {value} to nie jest liczba.",
    ),
    "cli_not_allowed": Message(
        "The option {flag}: the value {value} is not allowed.",
        "Opcja {flag}: niedozwolona wartość {value}.",
        "Allowed values: {allowed}.",
        "Dozwolone wartości: {allowed}.",
    ),
    "cli_not_positive": Message(
        "The option {flag}: {value} is not above zero.",
        "Opcja {flag}: wartość {value} musi być większa od zera.",
        "Give a number above zero.",
        "Podaj liczbę większą od zera.",
    ),
    "cli_usage": Message(
        "The command line cannot be read: {cause}.",
        "Nie można odczytać wiersza polecenia: {cause}.",
        "See --help.",
        "Zobacz --help.",
    ),
    "cli_unknown_level": Message(
        "Unknown log level {value} (from {name}).",
        "Nieznany poziom dziennika {value} (z {name}).",
        "Use one of {allowed}.",
        "Dozwolone poziomy: {allowed}.",
    ),
    "cli_raster_without_crs": Message(
        "The raster {path} names no coordinate reference system.",
        "Raster {path} nie ma zapisanego układu współrzędnych.",
        "Give it with --source-crs, e.g. EPSG:2180.",
        "Podaj go opcją --source-crs, np. EPSG:2180.",
    ),
    "cli_input_refused": Message(
        "The input cannot be used: {cause}.",
        "Nie można użyć danych wejściowych: {cause}.",
    ),
    "cli_path_missing": Message(
        "There is no file or directory {path} ({flag}).",
        "Nie ma pliku ani katalogu {path} ({flag}).",
        "Check the path; a relative one starts in the current directory.",
        "Sprawdź ścieżkę; względna liczy się od bieżącego katalogu.",
    ),
    "cli_file_missing": Message(
        "A file is missing: {cause}.",
        "Brakuje pliku: {cause}.",
    ),
    "cli_confirmation_required": Message(
        "The run deletes data and there is no terminal to ask at.",
        "Skrypt usuwa dane, a nie ma terminala, w którym mógłby zapytać o zgodę.",
        "Look at the plan with --check, then confirm with --yes.",
        "Obejrzyj plan z --check, potem potwierdź opcją --yes.",
    ),
    "cli_database_unavailable": Message(
        "The database does not answer: {cause}.",
        "Baza danych nie odpowiada: {cause}.",
        "Start it (docker compose up -d db) or check its address in .env.",
        "Uruchom ją (docker compose up -d db) albo sprawdź jej adres w .env.",
    ),
    "cli_program_missing": Message(
        "The program {program} is not installed.",
        "Nie ma programu {program}.",
        "Install it; backend/scripts/README.md lists what the scripts need.",
        "Zainstaluj go; czego wymagają skrypty, podaje backend/scripts/README.md.",
    ),
    "cli_program_failed": Message(
        "The program {program} failed: {cause}.",
        "Program {program} zakończył się błędem: {cause}.",
    ),
    "cli_module_missing": Message(
        "A Python package is missing: {cause}.",
        "Brakuje pakietu Pythona: {cause}.",
        "Run uv sync --locked in backend/ (the figures: --extra viz).",
        "Uruchom uv sync --locked w backend/ (wykresy: --extra viz).",
    ),
    "cli_kartograf_failed": Message(
        "Kartograf refused or failed: {cause}",
        "Kartograf odrzucił polecenie albo zakończył się błędem: {cause}",
    ),
    "cli_download_failed": Message(
        "The download failed: {cause}.",
        "Pobieranie nie powiodło się: {cause}.",
        "Run it again: what is already in the store is not downloaded twice.",
        "Uruchom ponownie: to, co jest już w magazynie, nie jest pobierane drugi raz.",
    ),
    "cli_io_failed": Message(
        "A file or a directory cannot be read or written: {cause}.",
        "Nie można odczytać lub zapisać pliku albo katalogu: {cause}.",
        "Check the permissions and the space on the disk.",
        "Sprawdź uprawnienia i miejsce na dysku.",
    ),
    "cli_internal_error": Message(
        "The script failed: {cause}.",
        "Skrypt zakończył się błędem: {cause}.",
        "The traceback stands above.",
        "Szczegóły błędu (traceback) są wyżej.",
    ),
    "cli_copy_stale": Message(
        "Generated files differ from what the script would write: {files}.",
        "Wygenerowane pliki różnią się od tego, co zapisałby skrypt: {files}.",
        "Run the script without --check.",
        "Uruchom skrypt bez --check.",
    ),
    "storm_step_not_whole": Message(
        "The storm of {duration_min} min is no whole number of steps of "
        "{timestep_min} min.",
        "Czas trwania opadu {duration_min} min nie jest wielokrotnością kroku "
        "{timestep_min} min: hietogram składa się z całych kroków.",
        "Choose a step that divides it, such as --timestep-min {suggested}.",
        "Wybierz krok, który dzieli czas trwania opadu bez reszty, np. --timestep-min "
        "{suggested}.",
    ),
    "storm_depth_not_rain": Message(
        "A rainfall of {precipitation_mm} mm in {duration_min} min is not real: it is "
        "above the envelope of the greatest rainfalls measured on earth, {limit_mm} mm "
        "for this duration.",
        "Opad {precipitation_mm} mm w ciągu {duration_min} min jest nierealny: "
        "przekracza górną granicę (obwiednię) największych opadów zmierzonych na "
        "świecie, {limit_mm} mm dla tego czasu trwania.",
        "Check the units: the depth is in millimetres, the duration in minutes.",
        "Sprawdź jednostki: opad podaj w milimetrach, czas trwania w minutach.",
    ),
    "cli_no_streams": Message(
        "The database has no stream network.",
        "W bazie nie ma sieci cieków.",
        "Load it with scripts.bootstrap or scripts.process_dem.",
        "Wczytaj ją skryptem scripts.bootstrap albo scripts.process_dem.",
    ),
    "no_sheets": Message(
        "The area has no NMT sheets.",
        "Dla obszaru nie znaleziono arkuszy NMT.",
        "Check the area: Hydrograf's data cover Poland.",
        "Sprawdź obszar: dane Hydrografa obejmują Polskę.",
    ),
    "nothing_processed": Message(
        "No NMT sheet was processed: {cause}.",
        "Nie przetworzono żadnego arkusza NMT: {cause}.",
    ),
    # --- Bootstrap: the shared store and the sets of Archiwista projects (ADR-067) ---
    "shared_store_read_only": Message(
        "The Kartograf store {root} is shared with Archiwista and Hydrograf only reads "
        "it: nothing is downloaded into it.",
        "Magazyn Kartografa {root} jest wspólny z Archiwistą i Hydrograf tylko z niego "
        "czyta: nic nie jest do niego pobierane.",
        "Bootstrap from a set of an Archiwista project (--project and --set), or unset "
        "HYDROGRAF_KARTOGRAF_ROOT to download into <cache_dir>/kartograf.",
        "Uruchom bootstrap z zestawu projektu Archiwisty (--project i --set) albo usuń "
        "HYDROGRAF_KARTOGRAF_ROOT, aby pobierać do <cache_dir>/kartograf.",
    ),
    "project_file_missing": Message(
        "There is no Archiwista project file archiwista-project.json in {path}.",
        "W {path} nie ma pliku projektu Archiwisty archiwista-project.json.",
        "Give the directory of the project that its card in Archiwista shows.",
        "Podaj katalog projektu pokazany na jego karcie w Archiwiście.",
    ),
    "project_schema_unsupported": Message(
        "The project file has the schema {schema}; Hydrograf reads "
        "archiwista-project/1.",
        "Plik projektu ma schemat {schema}; Hydrograf czyta archiwista-project/1.",
        "Use a newer Hydrograf.",
        "Użyj nowszej wersji Hydrografa.",
    ),
    "project_file_invalid": Message(
        "The project file {path} breaks the rule {rule} of archiwista-project/1 at the "
        "JSON pointer '{pointer}'.",
        "Plik projektu {path} narusza regułę {rule} formatu archiwista-project/1 w "
        "polu „{pointer}” (wskaźnik JSON).",
        "Open the project's card in Archiwista: it names the problem.",
        "Otwórz kartę projektu w Archiwiście: wskaże problem.",
    ),
    "file_unreadable": Message(
        "{path} cannot be read: {cause}",
        "Nie można odczytać {path}: {cause}",
        "Grant the bootstrap read access to the project and the store (ADR-067).",
        "Nadaj skryptowi scripts.bootstrap prawo odczytu projektu i magazynu "
        "(ADR-067).",
    ),
    "project_area_unset": Message(
        "The project {project} has no area.",
        "Projekt {project} nie ma obszaru.",
        "In Archiwista, set the project's area on its card.",
        "Ustaw obszar projektu na jego karcie w Archiwiście.",
    ),
    "project_area_missing": Message(
        "The area file {path} of the project is missing.",
        "Brak pliku obszaru projektu {path}.",
        "In Archiwista, set the project's area again on its card.",
        "Ustaw obszar projektu ponownie na jego karcie w Archiwiście.",
    ),
    "project_area_changed": Message(
        "The area file {path} changed after Archiwista recorded it (SHA-256 {actual}, "
        "recorded {expected}).",
        "Plik obszaru {path} zmienił się po zapisaniu przez Archiwistę (SHA-256 "
        "{actual}, zapisany {expected}).",
        "In Archiwista, set the project's area again on its card.",
        "Ustaw obszar projektu ponownie na jego karcie w Archiwiście.",
    ),
    "project_area_unreadable": Message(
        "The area file {path} cannot be read as an area: {cause}",
        "Nie można odczytać obszaru z pliku {path}: {cause}",
        "In Archiwista, set the project's area again on its card.",
        "Ustaw obszar projektu ponownie na jego karcie w Archiwiście.",
    ),
    "set_not_found": Message(
        "The project {project} has no set {name}.",
        "Projekt {project} nie ma zestawu {name}.",
        "Name one of its sets (letter case does not matter): {sets}.",
        "Podaj jeden z jego zestawów (wielkość liter nie ma znaczenia): {sets}.",
    ),
    "set_open": Message(
        "The set {name} is open: it is being built in Archiwista, and Hydrograf reads "
        "only closed sets.",
        "Zestaw {name} jest otwarty: jest w budowie w Archiwiście, a Hydrograf czyta "
        "tylko zamknięte zestawy.",
        "Close it in Archiwista: „Zamknij zestaw” on the project's card.",
        "Zamknij go w Archiwiście: „Zamknij zestaw” na karcie projektu.",
    ),
    "set_digest_mismatch": Message(
        "The pins of the set {name} do not match its pins_sha256 (recorded {expected}, "
        "computed {actual}): the project file was changed outside Archiwista.",
        "Lista przypiętych plików zestawu {name} nie zgadza się z jego sumą "
        "pins_sha256 (zapisana {expected}, obliczona {actual}): plik projektu "
        "zmieniono poza Archiwistą.",
        "In Archiwista, check the set („Weryfikuj”), then „Otwórz do edycji” and "
        "„Zamknij zestaw” to record its pins again.",
        "Sprawdź zestaw w Archiwiście („Weryfikuj”), potem „Otwórz do edycji” i "
        "„Zamknij zestaw”, aby zapisać tę listę na nowo.",
    ),
    "project_store_unset": Message(
        "The project {project} names no Kartograf store.",
        "Projekt {project} nie wskazuje magazynu Kartografa.",
        "In Archiwista, choose the project's store („Zmień…” on its card).",
        "Wybierz magazyn projektu w Archiwiście („Zmień…” na jego karcie).",
    ),
    "project_store_unusable": Message(
        "The project's Kartograf store {root} cannot be used ({state}).",
        "Nie można użyć magazynu Kartografa {root}, który wskazuje projekt ({state}).",
        "Check that the store is mounted at this path, or change the project's store "
        "in Archiwista („Zmień…”).",
        "Sprawdź, czy magazyn jest zamontowany pod tą ścieżką, albo zmień magazyn "
        "projektu w Archiwiście („Zmień…”).",
    ),
    "host_store_unusable": Message(
        "The project names no root of its Kartograf store, so it is this host's, "
        "{root} ({setting}), which cannot be used ({state}).",
        "Projekt nie podaje katalogu swojego magazynu Kartografa, więc jest nim "
        "magazyn tego komputera, {root} ({setting}), którego nie można użyć ({state}).",
        "Point {setting} at the Kartograf store: in a deployment it is kartograf/ in "
        "the data_dir of [nogat] in nogat.toml (NOGAT_CONFIG), mounted at the same "
        "path on every host (Nogat DEV-18.7).",
        "Wskaż w {setting} magazyn Kartografa: na serwerze to katalog kartograf/ w "
        "data_dir z sekcji [nogat] pliku nogat.toml (NOGAT_CONFIG), zamontowany pod tą "
        "samą ścieżką na każdym komputerze (Nogat DEV-18.7).",
    ),
    "project_store_mismatch": Message(
        "The project's Kartograf store {root} is not the store {shared} that "
        "HYDROGRAF_KARTOGRAF_ROOT names.",
        "Magazyn Kartografa {root}, który wskazuje projekt, to nie {shared}, który "
        "wskazuje HYDROGRAF_KARTOGRAF_ROOT.",
        "Mount the project's store at its own path and set HYDROGRAF_KARTOGRAF_ROOT "
        "to it.",
        "Zamontuj magazyn projektu pod jego własną ścieżką i ustaw na nią "
        "HYDROGRAF_KARTOGRAF_ROOT.",
    ),
    "pins_missing": Message(
        "Pinned files of the set {name} missing from the store {root}: {count}.",
        "Przypięte pliki zestawu {name}, których brakuje w magazynie {root}: {count}.",
        "In Archiwista, restore them: „Przywróć brakujące” of the set "
        "(archiwista project restore).",
        "Przywróć je w Archiwiście: „Przywróć brakujące” w zestawie "
        "(archiwista project restore).",
    ),
    "pins_changed": Message(
        "Pinned files of the set {name} whose size or SHA-256 differs from the pin: "
        "{count}.",
        "Przypięte pliki zestawu {name}, których rozmiar lub SHA-256 różni się od "
        "zapisanego w zestawie: {count}.",
        "In Archiwista, check the set („Weryfikuj”, archiwista project verify), then "
        "„Przywróć brakujące”.",
        "Sprawdź zestaw w Archiwiście („Weryfikuj”, archiwista project verify), potem "
        "„Przywróć brakujące”.",
    ),
    "pins_unreadable": Message(
        "Pinned files of the set {name} that cannot be read: {count} ({cause}).",
        "Przypięte pliki zestawu {name}, których nie można odczytać: {count} "
        "({cause}).",
        "Grant the bootstrap read access to the store (ADR-067).",
        "Nadaj skryptowi scripts.bootstrap prawo odczytu magazynu (ADR-067).",
    ),
    "set_sheets_missing": Message(
        "NMT sheets ({resolution}) of the project's area that the set {name} lacks: "
        "{count}.",
        "Arkusze NMT ({resolution}) obszaru projektu, których brakuje w zestawie "
        "{name}: {count}.",
        "In Archiwista: „Otwórz do edycji”, add an elevation download over the "
        "project's area (a sheet the source lacks at this resolution: the same sheet "
        "at a finer one, e.g. NMT 1 m), then „Zamknij zestaw”.",
        "W Archiwiście wybierz „Otwórz do edycji”, dodaj polecenie elevation download "
        "dla obszaru projektu (gdy źródło nie ma arkusza w tej rozdzielczości, weź go "
        "w dokładniejszej, np. NMT 1 m), potem wybierz „Zamknij zestaw”.",
    ),
    "set_counties_missing": Message(
        "Counties of the NMT mosaic whose BDOT10k package the set {name} lacks: "
        "{count}.",
        "Powiaty mozaiki NMT, których paczki BDOT10k brakuje w zestawie {name}: "
        "{count}.",
        "In Archiwista: „Otwórz do edycji”, add a landcover download over the "
        "project's area, then „Zamknij zestaw”.",
        "W Archiwiście wybierz „Otwórz do edycji”, dodaj polecenie landcover download "
        "dla obszaru projektu, potem wybierz „Zamknij zestaw”.",
    ),
    "set_hsg_missing": Message(
        "The set {name} has no HSG raster of {segment} (soil.hsg_depth_rule "
        "{depth_rule}) that covers the NMT mosaic.",
        "Zestaw {name} nie ma rastra HSG z {segment} (soil.hsg_depth_rule "
        "{depth_rule}) pokrywającego mozaikę NMT.",
        "In Archiwista: „Otwórz do edycji”, add the call {command}, then „Zamknij "
        "zestaw”.",
        "W Archiwiście wybierz „Otwórz do edycji”, dodaj polecenie {command}, potem "
        "wybierz „Zamknij zestaw”.",
    ),
    "nmt_coverage_gap": Message(
        "The NMT sheets leave {area_km2} km² of the area, or of the inside of their "
        "mosaic, without data; missing sheets ({count}): {sheets}.",
        "Arkusze NMT zostawiają bez danych {area_km2} km² obszaru lub wnętrza ich "
        "mozaiki; brakujące arkusze ({count}): {sheets}.",
        "Add the missing sheets (in Archiwista: „Otwórz do edycji”, an elevation "
        "download over them, „Zamknij zestaw”), or run with --allow-uncovered "
        "(ADR-076).",
        "Dodaj brakujące arkusze (w Archiwiście: „Otwórz do edycji”, polecenie "
        "elevation download dla nich, „Zamknij zestaw”) albo uruchom z "
        "--allow-uncovered (ADR-076).",
    ),
    "set_unit_ambiguous": Message(
        "Units with more than one version in the set {name} ({count}): {units}.",
        "Dane, które zestaw {name} ma w więcej niż jednej wersji ({count}): {units}.",
        "In Archiwista: „Otwórz do edycji”, keep one version per sheet, county and "
        "raster, then „Zamknij zestaw”.",
        "W Archiwiście wybierz „Otwórz do edycji”, zostaw po jednej wersji każdego "
        "arkusza, powiatu i rastra, potem wybierz „Zamknij zestaw”.",
    ),
    "prg_unavailable": Message(
        "The county register (PRG) did not answer: {cause}",
        "Rejestr powiatów (PRG) nie odpowiedział: {cause}",
        "Try again later.",
        "Spróbuj ponownie później.",
    ),
}


class _Params(dict[str, Any]):
    """Format parameters that leave an unknown ``{name}`` field as it is."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render(template: str, details: Mapping[str, Any]) -> str:
    """Fill the ``{name}`` fields of ``template`` from ``details``.

    A list or tuple is written as its items joined with a comma; a field that
    ``details`` lacks stays in the text.

    Parameters
    ----------
    template : str
        Text of a message or of its hint.
    details : Mapping[str, Any]
        Details of the error.

    Returns
    -------
    str
        The text with the fields filled in.
    """
    params = _Params(
        {
            key: ", ".join(map(str, value))
            if isinstance(value, list | tuple)
            else value
            for key, value in details.items()
        }
    )
    try:
        return template.format_map(params)
    except (ValueError, TypeError):
        # A missing field that has a number format (`{size_mb:.1f}`): keep the text.
        return template
