/**
 * Hydrograf explanation texts for the (i) markers (js/info.js).
 *
 * Keys are API/morphometry field names (result rows), form control ids
 * (form fields), free keys used with data-info or Hydrograf.info.attach
 * (custom-rain, rain-export, bdot_coverage and, for the network of „Sieć
 * zlewni” (js/network.js), network-headwater, network-intermediate,
 * reach_length_km, reach_slope_m_per_m and reach_vector_length_km) and
 * '<selectId>:<value>' for the options of the UH model, Tc method and Nash
 * estimation selects. Every entry follows Nogat DEV-15.14: a definition of
 * one or two sentences, then the formula with its symbols and units, how to
 * read the value in one or two sentences and the sources; Polish and
 * impersonal, at most about 400 characters without the formula and the
 * sources. A longer explanation is a section of the guide's part
 * „Objaśnienia wielkości i metod” (guide/index.html#quantities-explained),
 * which the entry links. The fields, all optional but the definition:
 *
 *   title       name of the quantity (the label of the row when missing)
 *   symbol      its symbol, in the formula notation below
 *   definition  what the quantity is
 *   formula     a formula or an array of formulas
 *   variables   rows [symbol, meaning, unit] of the "gdzie:" list
 *   unit        unit of the value
 *   reading     how to read the value (a form field: how to set it)
 *   summary     option entries: the compact applicability line under the
 *               select
 *   sources     literature the content rests on (author year), shown as
 *               "Źródła:" at the end of the entry
 *   guide       id of the guide's section with the longer explanation
 *
 * Text may hold inline formulas between $...$. Formula notation, typeset
 * as MathML by info.js: x_i, x_{ab} subscript; x^2, x^{0,77} superscript;
 * \frac{a}{b}; \sqrt{a}; \text{...} upright text; { } groups; ( ) and [ ]
 * are fences that take scripts as a whole; a run of Latin letters is one
 * identifier (one letter italic, more letters upright: max, CN); a Greek
 * letter is one identifier; numbers use a decimal comma; '-' is a minus.
 *
 * Every formula, unit and statement about what Hydrograf computes follows
 * the code: Hydrograf backend (core/catchment_graph.py,
 * core/watershed_service.py, core/divide_flow_path.py, core/morphometry.py,
 * core/land_cover.py, core/precipitation.py, api/endpoints/hydrograph.py; the
 * network: core/network_tree.py, core/network_delineation.py,
 * core/handoff.py) and Hydrolog, the version the backend pins
 * (docs/INFO_TEXTS_SOURCES.md, "Wersja Hydrologu"; time/concentration.py,
 * morphometry/watershed_params.py, morphometry/profile.py, runoff/*.py,
 * precipitation/hietogram.py, routing/cunge.py). Hydrological
 * statements rest on the literature in `sources`; every claim of the entries
 * and of their guide sections, its verdict and the place where the source was
 * checked are listed in docs/INFO_TEXTS_SOURCES.md.
 */
(function () {
    'use strict';

    window.Hydrograf = window.Hydrograf || {};

    var f = String.raw;

    // Rows shared by several "gdzie:" lists
    var A = ['A', 'powierzchnia zlewni', 'km²'];
    var P = ['P', 'obwód zlewni', 'km'];
    var L = ['L', 'długość zlewni (najdłuższa droga spływu)', 'km'];
    var H_MAX = ['H_{max}', 'najwyższa wysokość terenu w zlewni', 'm n.p.m.'];
    var H_MIN = ['H_{min}', 'najniższa wysokość terenu w zlewni', 'm n.p.m.'];
    var H_MEAN = ['H_{śr}', 'średnia wysokość terenu zlewni', 'm n.p.m.'];
    var L_G = ['L_g', 'długość cieku głównego', 'km'];
    var L_C = ['L_c', 'długość cieku głównego od ujścia do punktu najbliższego środkowi ciężkości zlewni', 'km'];
    var S = ['S', 'retencja maksymalna zlewni, $S = 25400/CN - 254$', 'mm'];
    var TC = ['T_c', 'czas koncentracji', 'min'];
    var DT = ['Δt', 'krok czasowy obliczeń: 5 min, przy własnej serii opadu – jej krok', 'min'];
    var L_MAX = ['L_{max}', 'najdłuższa droga spływu od punktu zlewni najdalszego hydraulicznie do ujścia', 'km'];
    var H_POCZ = ['H_{pocz}', 'wysokość początku najdłuższej drogi spływu (najdalszej hydraulicznie komórki NMT zlewni, zwykle na dziale wodnym)', 'm n.p.m.'];
    var L_SP = ['L_{sp}', 'długość spływu powierzchniowego: od początku najdłuższej drogi spływu do sieci cieków z NMT', 'km'];
    // Snyder's and Lutz's L: the main stream to the divide, which the longest flow path is
    var L_MAX_DIVIDE = ['L_{max}', 'najdłuższa droga spływu, od działu wodnego (punktu zlewni najdalszego hydraulicznie) do ujścia', 'km'];

    var BETA_PEAK = {
        formula: f`t_s = \frac{α - 1}{α + β - 2}`,
        variables: [
            ['t_s', 'położenie szczytu opadu jako ułamek czasu trwania (dla $α, β > 1$)', '–'],
            ['α, β', 'parametry rozkładu Beta', '–'],
        ],
    };

    /**
     * Where the app points the user for a design depth (ADR-099): the hint
     * under the field (#hydro-depth-hint, filled by hydrograph.js) and the
     * reading of 'hydro-depth' below. The one place to edit for another
     * target. The UI shows `pl`; `en` documents it for a later English UI.
     *
     *   pl, en   the hint; {key} marks where the name of `links[key]` goes,
     *            as a link when its `link` gives an address
     *   links    the targets by key:
     *     name   the linked name
     *     gui    key of the deployment's GUI table (GET /api/v1/gui,
     *            js/nogat.js) whose address `link` receives, or null for a
     *            fixed address
     *     link   (base, point) → the address for the clicked point
     *            {lat, lng}, or null for plain text; `base` is the GUI
     *            table's address of `gui` (null when it names none)
     *   text     (lang) → the hint as plain text, the names in place
     *
     * The source is IMGW-PIB's PMAXTP atlas, a fixed link, on IMGW-PIB's
     * terms. Obserwator is a preview for non-commercial use: its view
     * „PMAXTP” at the point (its GUI's deep link `?view=pmaxtp&lat&lon`,
     * four decimals). Links open in a new tab; Hydrograf never asks either
     * of them for anything.
     */
    var DEPTH_SOURCE = {
        pl: 'Opad projektowy P [mm] dla wybranego czasu trwania wpisujesz sam; w zlewni większej niż ok. 10 km² podaj średnią w zlewni, nie wartość w jednym punkcie. Źródło wartości: atlas PMAXTP IMGW-PIB ({atlas}), na warunkach IMGW-PIB; za prawo do użycia wpisanej wartości odpowiadasz Ty. Podgląd do użytku niekomercyjnego: {obserwator}.',
        en: 'You type the design depth P [mm] for the chosen duration yourself; for a catchment above about 10 km² give its mean, not the value at one point. Source of the values: IMGW-PIB\'s PMAXTP atlas ({atlas}), on IMGW-PIB\'s terms; you are responsible for the right to use the value you type. Preview for non-commercial use: {obserwator}.',
        links: {
            atlas: {
                name: 'klimat.imgw.pl/opady-maksymalne',
                gui: null,
                link: function () {
                    return 'https://klimat.imgw.pl/opady-maksymalne';
                },
            },
            obserwator: {
                name: 'Obserwator',
                gui: 'obserwator',
                link: function (base, point) {
                    if (!base || !point || point.lat == null || point.lng == null) return null;
                    var url = new URL(base, location.href);
                    url.searchParams.set('view', 'pmaxtp');
                    url.searchParams.set('lat', point.lat.toFixed(4));
                    url.searchParams.set('lon', point.lng.toFixed(4));
                    return url.href;
                },
            },
        },
        text: function (lang) {
            var links = this.links;
            return this[lang].replace(/\{(\w+)\}/g, function (mark, key) {
                return links[key].name;
            });
        },
    };

    window.Hydrograf.depthSource = DEPTH_SOURCE;

    window.Hydrograf.infoTexts = {
        // ── Parametry podstawowe ───────────────────────────────────────
        area_km2: {
            title: 'Powierzchnia zlewni',
            symbol: 'A',
            definition: 'Powierzchnia obszaru, z którego woda spływa do ujścia: suma powierzchni zlewni cząstkowych wyznaczonych z NMT – klikniętej i wszystkich położonych powyżej niej.',
            formula: 'A = ∑ A_i',
            variables: [['A_i', 'powierzchnia i-tej zlewni cząstkowej: liczba komórek NMT razy powierzchnia komórki', 'km²']],
            unit: 'km²',
            reading: 'Od powierzchni zależy objętość odpływu ($V = P_e·A$) i skala szczytu; większa zlewnia reaguje jednak wolniej, więc szczyt rośnie wolniej niż proporcjonalnie do $A$. Hietogram i hydrogram są liczone dla zlewni do 250 km².',
            sources: 'Chow i in. 1988; USDA-NRCS 2007 (NEH 630-16); USDA-NRCS 2010 (NEH 630-15)',
            guide: 'o-area_km2',
        },
        perimeter_km: {
            title: 'Obwód zlewni',
            symbol: 'P',
            definition: 'Długość granicy zlewni (działu wodnego). Granica powstaje z połączenia zlewni cząstkowych, uproszczonego z tolerancją 5 m i wygładzonego.',
            unit: 'km',
            reading: 'Sam obwód nie jest parametrem odpływu – jego znaczenie hydrologiczne ujawnia się we wskaźnikach kształtu. Zależy od rozdzielczości NMT i uogólnienia granicy, więc wskaźniki zależne od obwodu porównuj tylko między zlewniami wyznaczonymi tą samą metodą.',
            sources: 'Bendjoudi i Hubert 2002; Baścik 2006',
            guide: 'o-perimeter_km',
        },
        length_km: {
            title: 'Długość zlewni',
            symbol: 'L',
            definition: 'Długość zlewni mierzona wzdłuż najdłuższej drogi spływu od punktu najdalszego hydraulicznie do ujścia, po kierunkach spływu z NMT. Gdy jej brak – największa odległość w linii prostej od ujścia do granicy zlewni.',
            unit: 'km',
            reading: 'Dłuższa droga spływu wydłuża czas koncentracji i opóźnienie odpływu, co daje późniejszy i niższy szczyt.',
            sources: 'USDA-NRCS 2010 (NEH 630-15); Baścik 2006; Schumm 1956',
            guide: 'o-length_km',
        },
        mean_width_km: {
            title: 'Średnia szerokość zlewni',
            symbol: 'B',
            definition: 'Szerokość prostokąta o powierzchni i długości zlewni.',
            formula: f`B = \frac{A}{L}`,
            variables: [A, L],
            unit: 'km',
            reading: 'Przy tej samej powierzchni mniejsza szerokość oznacza zlewnię bardziej wydłużoną: czasy dopływu wody z różnych części zlewni do ujścia rozkładają się na dłuższy okres, więc fala jest zwykle niższa, późniejsza i dłuższa niż w zlewni zwartej. Efekt zależy też od układu sieci rzecznej, położenia ujścia i kierunku przemieszczania się opadu.',
            sources: 'Horton 1932; Baścik 2006; USDA-NRCS 2007 (NEH 630-16); Wisler i Brater 1959; Linsley i in. 1949',
            guide: 'o-shape',
        },
        elevation_min_m: {
            title: 'Wysokość minimalna',
            symbol: 'H_{min}',
            definition: 'Najniższa wysokość terenu w zlewni według NMT, przyjmowana także jako wysokość ujścia.',
            unit: 'm n.p.m.',
            reading: 'Wysokość ujścia jest poziomem odniesienia deniwelacji: im wyżej zlewnia wznosi się nad ujście, tym krótszy czas koncentracji (Giandotti) i wyższy przepływ maksymalny w polskim równaniu regionalnym.',
            sources: 'Baścik 2006; Giandotti 1934 (za Grimaldi i in. 2012); KZGW 2017',
            guide: 'o-elevation_min_m',
        },
        elevation_max_m: {
            title: 'Wysokość maksymalna',
            symbol: 'H_{max}',
            definition: 'Najwyższa wysokość terenu w zlewni według NMT.',
            unit: 'm n.p.m.',
            reading: 'Wyznacza deniwelację zlewni; duża deniwelacja sprzyja szybkiemu spływowi i gwałtownym wezbraniom, choć w danych z różnych zlewni nie zawsze to widać.',
            sources: 'Baścik 2006; Patton i Baker 1976; Carlston 1963',
            guide: 'o-elevation_max_m',
        },
        elevation_mean_m: {
            title: 'Wysokość średnia',
            symbol: 'H_{śr}',
            definition: 'Średnia wysokość terenu zlewni: średnie wysokości zlewni cząstkowych ważone ich powierzchnią, czyli w praktyce średnia z komórek NMT.',
            formula: f`H_{śr} = \frac{∑ A_i H_{śr,i}}{∑ A_i}`,
            variables: [
                ['A_i', 'powierzchnia i-tej zlewni cząstkowej', 'km²'],
                ['H_{śr,i}', 'średnia wysokość komórek NMT tej zlewni cząstkowej', 'm n.p.m.'],
            ],
            unit: 'm n.p.m.',
            reading: 'Średnia wysokość nad ujściem wyznacza deniwelację w metodzie Giandottiego: im mniejsza, tym dłuższy czas koncentracji. Od $H_{śr}$ zależy też całka hipsometryczna $HI$.',
            sources: 'Baścik 2006; Giandotti 1934 (za Grimaldi i in. 2012); Pike i Wilson 1971',
            guide: 'o-elevation_mean_m',
        },
        mean_slope_m_per_m: {
            title: 'Średni spadek terenu',
            symbol: 'I_{śr}',
            definition: 'Średnie nachylenie stoków: spadki komórek NMT uśrednione w zlewniach cząstkowych, a następnie średnia ważona ich powierzchnią.',
            formula: f`I_{śr} = \frac{∑ A_i I_i}{∑ A_i}`,
            variables: [
                ['A_i', 'powierzchnia i-tej zlewni cząstkowej', 'km²'],
                ['I_i', 'średni spadek komórek NMT tej zlewni cząstkowej', '%'],
            ],
            unit: '%',
            reading: 'Im większe nachylenie stoków, tym szybszy spływ powierzchniowy, mniej wody wsiąka i paruje, a czas koncentracji jest krótszy – szczyt wcześniejszy i wyższy. To spadek stoków, nie cieku.',
            sources: 'Baścik 2006; USDA-NRCS 2010 (NEH 630-15); USDA-NRCS 2007 (NEH 630-16)',
            guide: 'o-mean_slope_m_per_m',
        },
        channel_length_km: {
            title: 'Długość cieku głównego',
            symbol: 'L_g',
            definition: 'Ciek główny biegnie od ujścia w górę sieci cieków wyznaczonej z NMT, na każdym rozwidleniu w stronę dopływu o największej powierzchni zlewni. Jego długość to suma długości odcinków.',
            formula: 'L_g = ∑ l_j',
            variables: [['l_j', 'długość j-tego odcinka sieci na drodze cieku głównego', 'km']],
            unit: 'km',
            reading: 'Dłuższy ciek główny wydłuża czas koncentracji metodą Giandottiego, więc szczyt hydrogramu jest późniejszy i niższy. Ciek z NMT nie sięga działu wodnego, a jego długość zależy od progu sieci; dlatego Snyder i Lutz biorą najdłuższą drogę spływu.',
            sources: 'KZGW 2017; Tarboton i in. 1991; Giandotti 1934 (za Grimaldi i in. 2012)',
            guide: 'o-channel_length_km',
        },
        real_channel_length_km: {
            title: 'Długość cieku wg BDOT10k',
            symbol: 'L_{BDOT}',
            definition: 'Długość części cieku głównego od ujścia w górę, która pokrywa się z ciekami BDOT10k. Przerwy do dwóch odcinków są wliczane; liczenie kończy się na dłuższej przerwie.',
            unit: 'km',
            reading: 'Odcinek z korytem, w którym woda płynie znacznie szybciej niż po stoku: dłuższy odcinek korytowy przy tej samej drodze spływu daje krótszy czas koncentracji. Wartość 0 – odcinek przy ujściu nie jest ciekiem BDOT10k.',
            sources: 'USDA-SCS 1986 (TR-55); Roussel i in. 2005',
            guide: 'o-real_channel_length_km',
        },
        channel_slope_m_per_m: {
            title: 'Spadek cieku głównego',
            symbol: 'I_g',
            definition: 'Różnica wysokości wzdłuż cieku głównego podzielona przez jego długość.',
            formula: f`I_g = \frac{H_{źr} - H_{min,u}}{1000 · L_g}`,
            variables: [
                ['H_{źr}', 'wysokość źródła cieku głównego: górnego końca cieku w sieci z NMT', 'm n.p.m.'],
                ['H_{min,u}', 'najniższa wysokość zlewni cząstkowej przy ujściu', 'm n.p.m.'],
                L_G,
            ],
            unit: 'm/m (w tabeli w %)',
            reading: 'Większy spadek cieku przyspiesza przepływ korytem: skraca czas koncentracji i czas do szczytu, więc szczyt jest wcześniejszy i wyższy. Źródło to początek cieku w sieci z NMT, tam gdzie powierzchnia spływająca przekracza próg akumulacji, więc spadek zależy od progu sieci.',
            sources: 'Kirpich 1940 (za Roussel i in. 2005); KZGW 2017; Baścik 2006',
            guide: 'o-channel_slope_m_per_m',
        },
        flow_path_length_km: {
            title: 'Najdłuższa droga spływu',
            symbol: 'L_{max}',
            definition: 'Długość drogi spływu od najdalszej hydraulicznie komórki NMT zlewni do ujścia, po kierunkach spływu z NMT. Ta komórka leży na grzbiecie – zwykle na dziale wodnym, ale może leżeć na grzbiecie wewnątrz zlewni.',
            formula: 'L_{max} = max_i d_i - d_u',
            variables: [
                ['d_i', 'najdłuższa droga spływu z i-tej zlewni cząstkowej do ujścia całego obszaru danych', 'km'],
                ['d_u', 'droga spływu z ujścia zlewni do ujścia obszaru danych', 'km'],
            ],
            unit: 'km',
            reading: 'Czas koncentracji liczy się od hydraulicznie najdalszego punktu zlewni; w metodach Tc reprezentuje go najdłuższa droga spływu – dłuższa droga wydłuża $T_c$, opóźnia i obniża szczyt.',
            sources: 'USDA-NRCS 2010 (NEH 630-15); Roussel i in. 2005; USDA-SCS 1986 (TR-55)',
            guide: 'o-flow_path_length_km',
        },
        flow_path_slope_m_per_m: {
            title: 'Spadek najdłuższej drogi spływu',
            symbol: 'I_{dr}',
            definition: 'Różnica wysokości między początkiem najdłuższej drogi spływu (punktem zlewni najdalszym hydraulicznie) a ujściem, podzielona przez długość tej drogi.',
            formula: f`I_{dr} = \frac{H_{pocz} - H_{min}}{1000 · L_{max}}`,
            variables: [H_POCZ, ['H_{min}', 'najniższa wysokość terenu w zlewni, przyjmowana jako wysokość ujścia', 'm n.p.m.'], L_MAX],
            unit: 'm/m (w tabeli w %)',
            reading: 'Większy spadek skraca czas koncentracji ($T_c ∝ I_{dr}^{-0,385}$), więc szczyt jest wcześniejszy i wyższy. Najdalszy punkt nie musi być najwyższym, więc $I_{dr}$ nie jest deniwelacją zlewni podzieloną przez $L_{max}$.',
            sources: 'Kirpich 1940 (za Fang i in. 2005 i Mota i Kobiyama 2015); Roussel i in. 2005; TxDOT 2019',
            guide: 'o-flow_path_slope_m_per_m',
        },
        flow_path_equal_area_slope_m_per_m: {
            title: 'Spadek wyrównany najdłuższej drogi spływu',
            symbol: 'J_g',
            definition: 'Spadek prostej z ujścia, nad którą i pod którą pola profilu podłużnego najdłuższej drogi spływu są równe; wysokości profilu pochodzą z NMT z wypełnionymi zagłębieniami.',
            formula: f`J_g = \frac{2 A_p}{(1000 · L_{max})^2}`,
            variables: [
                ['A_p', 'pole profilu nad wysokością końca drogi przy ujściu, sumowane trapezami między kolejnymi komórkami NMT', 'm²'],
                L_MAX,
            ],
            unit: 'm/m (w tabeli w %)',
            reading: 'Na profilu wklęsłym, stromym w górnym biegu, $J_g$ jest mniejszy od spadku między końcami drogi $I_{dr}$. To spadek metody Lutza: czas do szczytu rośnie jak $J_g^{-0,39}$, więc mniejszy $J_g$ daje szczyt późniejszy i niższy.',
            sources: 'KZGW 2017; Ministry of Works and Development 1980 (TM61); Lutz 1984 (za KZGW 2017)',
            guide: 'o-flow_path_equal_area_slope_m_per_m',
        },
        overland_length_km: {
            title: 'Spływ powierzchniowy – długość',
            symbol: 'L_{sp}',
            definition: 'Długość odcinka najdłuższej drogi spływu, na którym woda spływa po stoku: od jej początku do pierwszej komórki sieci cieków z NMT przy progu akumulacji, przy którym wyznaczono zlewnię.',
            unit: 'km',
            reading: 'Spływ po stoku jest wolny, więc nawet krótki jego odcinek może stanowić dużą część czasu dopływu w małej zlewni. Odcinek rośnie z progiem sieci cieków i może przekraczać 0,366 km – górną granicę danych Kerby’ego.',
            sources: 'Kerby 1959 (za Fang i in. 2005); FAA 1970; Roussel i in. 2005; Tarboton i in. 1991; USDA-SCS 1986 (TR-55)',
            guide: 'o-overland_length_km',
        },
        overland_slope_m_per_m: {
            title: 'Spływ powierzchniowy – spadek',
            symbol: 'I_{sp}',
            definition: 'Spadek odcinka spływu powierzchniowego: różnica wysokości jego początku (punktu zlewni najdalszego hydraulicznie) i końca (pierwszej komórki sieci cieków z NMT) podzielona przez jego długość.',
            formula: f`I_{sp} = \frac{H_{pocz} - H_k}{1000 · L_{sp}}`,
            variables: [H_POCZ, ['H_k', 'wysokość pierwszej komórki sieci cieków na najdłuższej drodze spływu', 'm n.p.m.'], L_SP],
            unit: 'm/m (w tabeli w %)',
            reading: 'Większy spadek przyspiesza spływ po stoku i skraca czas koncentracji. FAA i Kerby biorą spadek powierzchni, po której spływa woda – nie średni spadek zlewni ani spadek cieku.',
            sources: 'FAA 1970; Kerby 1959 (za Roussel i in. 2005); TxDOT 2019; Cleveland i in. 2012 (TxDOT 0-6382-P1)',
            guide: 'o-overland_slope_m_per_m',
        },
        divide_flow_path_km: {
            title: 'Najdłuższa droga spływu od granicy zlewni',
            symbol: 'L_{dz}',
            definition: 'Długość drogi spływu od najdalszej hydraulicznie komórki NMT na granicy zlewni do ujścia, po kierunkach spływu z NMT. Nigdy nie jest dłuższa od najdłuższej drogi spływu $L_{max}$.',
            formula: 'L_{dz} = max_k d_k - d_u',
            variables: [
                ['d_k', 'droga spływu z k-tej komórki na granicy zlewni do ujścia obszaru danych', 'km'],
                ['d_u', 'droga spływu z ujścia zlewni do ujścia obszaru danych', 'km'],
            ],
            unit: 'km',
            reading: 'W metodach Tc długość spływu mierzy się od działu wodnego do ujścia; gdy najdalszy hydraulicznie punkt leży na grzbiecie wewnątrz zlewni, $L_{dz}$ pokazuje, o ile krótsza jest droga od granicy.',
            sources: 'USDA-NRCS 2010 (NEH 630-15)',
            guide: 'o-divide_flow_path_km',
        },
        cn: {
            title: 'Parametr CN (krzywa odpływu)',
            symbol: 'CN',
            definition: 'Bezwymiarowy parametr metody SCS-CN (0–100) opisujący zdolność zlewni do zatrzymania opadu. Liczony dla przeciętnego uwilgotnienia (AMC II) jako średnia ważona powierzchnią z CN kompleksów glebowo-roślinnych: klas pokrycia terenu BDOT10k na grupach glebowych HSG.',
            formula: f`CN = \frac{∑ A_i CN_i}{∑ A_i}`,
            variables: [
                ['A_i', 'powierzchnia i-tego kompleksu (klasa pokrycia terenu na grupie HSG) w zlewni', 'm²'],
                ['CN_i', 'CN kompleksu: wartość tablic TR-55 dla typu pokrycia przypisanego klasie (tablica Hydrologa) i dla grupy HSG', '–'],
            ],
            unit: '–',
            reading: 'Wyższy CN – mniejsze straty i większy odpływ; wynik metody SCS-CN jest bardzo wrażliwy na CN.',
            sources: 'USDA-SCS 1986 (TR-55); USDA-NRCS 2004 (NEH 630-9, NEH 630-10); USDA-NRCS 2009 (NEH 630-7); Ponce i Hawkins 1996',
            guide: 'o-cn',
        },
        hsg_assumed_pct: {
            title: 'Luki w danych o glebie',
            definition: 'Udział pokrycia terenu zlewni, pod którym SoilGrids nie ma danych (miasta, wody): komórka bez danych dostaje grupę HSG najbliższej komórki z danymi.',
            unit: '%',
            reading: 'Im większy udział, tym więcej CN zlewni zależy od grupy przyjętej, a nie odczytanej: sprawdź ją i w razie potrzeby podaj CN w trybie zaawansowanym.',
            guide: 'o-cn',
        },
        latitude: {
            title: 'Szerokość geograficzna ujścia',
            symbol: 'φ',
            definition: 'Położenie ujścia zlewni w układzie WGS84, przeliczone z układu PL-1992. Ujście to dolny koniec klikniętego odcinka cieku, dosunięty do granicy zlewni, gdy leży poza nią.',
            unit: '°N',
            reading: 'Lokalizuje ujście – nie wchodzi do obliczeń. Opad PMAXTP to średnia w zlewni (wieloboki Thiessena), a nie wartość w ujściu.',
        },
        longitude: {
            title: 'Długość geograficzna ujścia',
            symbol: 'λ',
            definition: 'Położenie ujścia zlewni w układzie WGS84, przeliczone z układu PL-1992. Ujście to dolny koniec klikniętego odcinka cieku, dosunięty do granicy zlewni, gdy leży poza nią.',
            unit: '°E',
            reading: 'Lokalizuje ujście – nie wchodzi do obliczeń. Opad PMAXTP to średnia w zlewni (wieloboki Thiessena), a nie wartość w ujściu.',
        },
        elevation_m: {
            title: 'Wysokość ujścia',
            symbol: 'H_u',
            definition: 'Wysokość przyjęta dla ujścia: najniższa wysokość terenu w zlewni według NMT ($H_{min}$), a nie odczyt w punkcie ujścia.',
            unit: 'm n.p.m.',
            reading: 'To ta sama wartość co „Wysokość min.” – punkt odniesienia deniwelacji zlewni i, w metodzie Giandottiego, wyniesienia średniej wysokości nad ujście.',
        },

        // ── Wskaźniki kształtu ─────────────────────────────────────────
        compactness_coefficient: {
            title: 'Wskaźnik zwartości Graveliusa',
            symbol: 'C_z',
            definition: 'Stosunek obwodu zlewni do obwodu koła o tej samej powierzchni (Gravelius 1914).',
            formula: f`C_z = \frac{P}{2 \sqrt{π A}}`,
            variables: [P, A],
            unit: '–',
            reading: 'Dla koła $C_z = 1$, dla kwadratu ≈ 1,13; im większy, tym zlewnia mniej zwarta – wydłużona lub o poszarpanej granicy. Z nierówności izoperymetrycznej $C_z ≥ 1$; wartość poniżej 1 oznacza niespójność danych: $A$ to suma komórek NMT, a $P$ – długość wygładzonej granicy.',
            sources: 'Gravelius 1914 (za Horton 1932 oraz Bendjoudi i Hubert 2002); USDA-NRCS 2007 (NEH 630-16); Baścik 2006',
            guide: 'o-compactness_coefficient',
        },
        circularity_ratio: {
            title: 'Wskaźnik kolistości Millera',
            symbol: 'C_k',
            definition: 'Stosunek powierzchni zlewni do powierzchni koła o tym samym obwodzie (Miller 1953).',
            formula: f`C_k = \frac{4 π A}{P^2}`,
            variables: [A, P],
            unit: '–',
            reading: 'Dla koła $C_k = 1$, dla kwadratu ≈ 0,785; mniejsze wartości – zlewnia mniej zwarta. Jest odwrotnością kwadratu $C_z$ i niesie tę samą informację; wartość powyżej 1 nie opisuje kształtu, tylko niespójność $A$ (suma komórek NMT) i $P$ (wygładzona granica).',
            sources: 'Miller 1953 (za Chorley i in. 1957 i Różycka 2015); Bendjoudi i Hubert 2002; USDA-NRCS 2007 (NEH 630-16)',
            guide: 'o-circularity_ratio',
        },
        elongation_ratio: {
            title: 'Wskaźnik wydłużenia Schumma',
            symbol: 'C_w',
            definition: 'Stosunek średnicy koła o powierzchni zlewni do długości zlewni (Schumm 1956).',
            formula: f`C_w = \frac{2}{L} \sqrt{\frac{A}{π}}`,
            variables: [A, L],
            unit: '–',
            reading: 'Dla koła ($L$ równe średnicy) $C_w = 1$; im mniejszy, tym zlewnia bardziej wydłużona. $L$ to tu najdłuższa droga spływu, a nie – jak u Schumma – maksymalna długość zlewni w linii prostej, więc $C_w$ wychodzi niższy niż w klasycznej definicji i nie należy go wprost porównywać z wartościami z literatury.',
            sources: 'Schumm 1956; Kumar 2011; USDA-NRCS 2007 (NEH 630-16); Baścik 2006',
            guide: 'o-elongation_ratio',
        },
        form_factor: {
            title: 'Wskaźnik formy Hortona',
            symbol: 'C_f',
            definition: 'Stosunek powierzchni zlewni do kwadratu jej długości (Horton 1932).',
            formula: f`C_f = \frac{A}{L^2}`,
            variables: [A, L],
            unit: '–',
            reading: 'Dla koła ($L$ równe średnicy) $C_f = π/4 ≈ 0,785$; mniejsze wartości – zlewnia wydłużona: dłuższe drogi spływu i zwykle niższa, dłuższa fala. $L$ to najdłuższa droga spływu – kręta droga spływu obniża $C_f$, a przy ujściu z boku zlewni $C_f$ może przekraczać $π/4$.',
            sources: 'Horton 1932; Wisler i Brater 1959; USDA-NRCS 2007 (NEH 630-16); USDA-NRCS 2021 (NEH 650-2)',
            guide: 'o-form_factor',
        },
        lemniscate_ratio: {
            title: 'Wskaźnik lemniskaty Chorleya',
            symbol: 'C_l',
            definition: 'Stosunek powierzchni koła o średnicy równej długości zlewni do powierzchni zlewni – parametr $k$ pętli lemniskaty, z którą Chorley i in. (1957) porównali kształt zlewni.',
            formula: f`C_l = \frac{π L^2}{4 A}`,
            variables: [L, A],
            unit: '–',
            reading: 'Dla koła $C_l = 1$; im większy, tym zlewnia bardziej wydłużona. Niesie tę samą informację co $C_f$ i $C_w$ ($C_l = π/(4 C_f) = 1/C_w^2$); $L$ to najdłuższa droga spływu – kręta droga spływu podwyższa $C_l$.',
            sources: 'Chorley i in. 1957; USDA-NRCS 2007 (NEH 630-16)',
            guide: 'o-lemniscate_ratio',
        },

        // ── Rzeźba terenu ──────────────────────────────────────────────
        relief_ratio: {
            title: 'Wskaźnik rzeźby – spadek zlewni ψ (Meltona)',
            symbol: 'R',
            definition: 'Deniwelacja zlewni odniesiona do pierwiastka z jej powierzchni, czyli do boku kwadratu o tej samej powierzchni. W metodyce KZGW (2017) to średni spadek zlewni ψ, w literaturze anglojęzycznej – wskaźnik Meltona ($R/1000$).',
            formula: f`R = \frac{H_{max} - H_{min}}{\sqrt{A}}`,
            variables: [H_MAX, H_MIN, A],
            unit: '‰ (m/km)',
            reading: 'Pozwala porównywać rzeźbę zlewni różnej wielkości: większy $R$ – teren bardziej stromy i urozmaicony.',
            sources: 'KZGW 2017; Melton 1965 (za Chen i in. 2022); Wilford i in. 2004; Millard i in. 2006; Baścik 2006',
            guide: 'o-relief_ratio',
        },
        divide_slope: {
            title: 'Spadek działu wodnego',
            symbol: 'R_p',
            definition: 'Deniwelacja zlewni odniesiona do długości jej granicy (obwodu) – średni spadek działu wodnego, zwany też wskaźnikiem urzeźbienia działu wodnego.',
            formula: f`R_p = \frac{H_{max} - H_{min}}{P}`,
            variables: [H_MAX, H_MIN, P],
            unit: '‰ (m/km)',
            reading: 'Deniwelacja przypadająca na kilometr działu wodnego – miara urzeźbienia granicy zlewni; licznikiem jest jednak deniwelacja całej zlewni, a nie – jak w definicji podręcznikowej – deniwelacja wzdłuż działu wodnego.',
            sources: 'Baścik 2006',
            guide: 'o-divide_slope',
        },
        asymmetry_coefficient: {
            title: 'Współczynnik asymetrii',
            symbol: 'α',
            definition: 'Różnica powierzchni lewo- i prawobrzeżnej części zlewni (podział wzdłuż cieku głównego) odniesiona do połowy powierzchni zlewni; przyjmuje wartości od −2 do 2.',
            formula: f`α = \frac{2 (A_L - A_P)}{A}`,
            variables: [
                ['A_L', 'powierzchnia części lewobrzeżnej', 'km²'],
                ['A_P', 'powierzchnia części prawobrzeżnej', 'km²'],
                A,
            ],
            unit: '–',
            reading: '0 – zlewnia symetryczna względem cieku głównego; wartość dodatnia – przewaga części lewobrzeżnej, ujemna – prawobrzeżnej.',
            sources: 'Radczuk 2008; Flerko i Valova 2015',
            guide: 'o-relief',
        },
        hypsometric_integral: {
            title: 'Całka hipsometryczna',
            symbol: 'HI',
            definition: 'Pole pod krzywą hipsometryczną (wykres powyżej; Strahler 1952). Liczona jako względne położenie średniej wysokości zlewni między wysokością minimalną a maksymalną – to wyrażenie jest jej równoważne (Pike i Wilson 1971).',
            formula: f`HI = \frac{H_{śr} - H_{min}}{H_{max} - H_{min}}`,
            variables: [H_MEAN, H_MIN, H_MAX],
            unit: '–',
            reading: 'Opisuje rozkład powierzchni zlewni względem wysokości: bliska 1 – większość powierzchni leży wysoko, bliska 0 – większość leży nisko, blisko wysokości ujścia.',
            sources: 'Strahler 1952; Pike i Wilson 1971; Vivoni i in. 2008',
            guide: 'o-hypsometric_integral',
        },

        // ── Sieć rzeczna ───────────────────────────────────────────────
        drainage_density_km_per_km2: {
            title: 'Gęstość sieci rzecznej',
            symbol: 'D_d',
            definition: 'Łączna długość cieków na jednostkę powierzchni zlewni. Liczone są tylko odcinki sieci z NMT zgodne z ciekami BDOT10k.',
            formula: f`D_d = \frac{∑ l_j}{A}`,
            variables: [['l_j', 'długość j-tego odcinka sieci zgodnego z BDOT10k', 'km'], A],
            unit: 'km/km²',
            reading: 'Gęstsza sieć oznacza krótszą drogę wody po stokach do koryta – średnia długość spływu po stoku to ok. $1/(2 D_d)$ – a więc szybszy odpływ. Wynik zależy od progu sieci cieków; 0 – brak odcinków zgodnych z BDOT10k.',
            sources: 'Horton 1945; Carlston 1963; Patton i Baker 1976; KZGW 2017; Tarboton i in. 1991',
            guide: 'o-drainage_density_km_per_km2',
        },
        stream_frequency_per_km2: {
            title: 'Częstość cieków',
            symbol: 'F_s',
            definition: 'Liczba odcinków cieków na jednostkę powierzchni zlewni (Horton 1945); liczone są odcinki sieci z NMT zgodne z BDOT10k.',
            formula: f`F_s = \frac{N}{A}`,
            variables: [['N', 'liczba odcinków zgodnych z BDOT10k; odcinek kończy się na połączeniu cieków lub zmianie rzędu', '–'], A],
            unit: '1/km²',
            reading: 'Opisuje rozczłonkowanie sieci; rośnie mniej więcej z kwadratem gęstości sieci ($F_s ≈ 0,694 D_d^2$, Melton 1958), więc niesie podobną informację o potencjale szybkiego odpływu. Liczba odcinków zależy od progu sieci, więc zlewnie warto porównywać przy tym samym progu.',
            sources: 'Horton 1945; Melton 1958 (za Hooshyar i in. 2019); Strahler 1957',
            guide: 'o-stream_frequency_per_km2',
        },
        ruggedness_number: {
            title: 'Liczba chropowatości',
            symbol: 'R_n',
            definition: 'Iloczyn gęstości sieci rzecznej i deniwelacji zlewni wyrażonej w kilometrach (ang. ruggedness number, Strahler 1958).',
            formula: f`R_n = D_d · \frac{H_{max} - H_{min}}{1000}`,
            variables: [['D_d', 'gęstość sieci rzecznej', 'km/km²'], H_MAX, H_MIN],
            unit: '–',
            reading: 'Duża wartość – zlewnia jednocześnie stroma i gęsto pocięta ciekami; zlewnie skłonne do gwałtownych wezbrań mają zwykle większe $R_n$, choć zależność nie jest uniwersalna.',
            sources: 'Strahler 1958 (za Carlston 1963); Patton i Baker 1976; Carlston 1963',
            guide: 'o-river-network',
        },
        max_strahler_order: {
            title: 'Maksymalny rząd cieku wg Strahlera',
            definition: 'Najwyższy rząd wśród odcinków sieci zgodnych z BDOT10k. Odcinki źródłowe mają rząd 1; połączenie dwóch cieków rzędu $n$ daje rząd $n + 1$, a połączenie cieków różnych rzędów zachowuje wyższy (Strahler 1957).',
            unit: '–',
            reading: 'Rząd rośnie z wielkością zlewni, koryta i przepływu. Jest liczony w sieci z NMT przy bieżącym progu – gęstsza sieć (niższy próg) daje wyższe rzędy.',
            sources: 'Strahler 1957; Horton 1945; Rodríguez-Iturbe i in. 1979',
            guide: 'o-max_strahler_order',
        },
        bdot_coverage: {
            title: 'Pokrycie cieku głównego przez BDOT10k',
            symbol: 'p_{BDOT}',
            definition: 'Udział cieku głównego (liczonego od ujścia) pokrytego ciekami BDOT10k.',
            formula: f`p_{BDOT} = 100 · \frac{L_{BDOT}}{L_g}`,
            variables: [['L_{BDOT}', 'część cieku głównego zgodna z BDOT10k', 'km'], L_G],
            unit: '%',
            reading: 'Pokazuje, jaka część cieku głównego z NMT ma odpowiednik w BDOT10k.',
            sources: 'Roussel i in. 2005; USDA-SCS 1986 (TR-55)',
            guide: 'o-bdot_coverage',
        },

        // ── Sieć zlewni ────────────────────────────────────────────────
        'network-headwater': {
            title: 'Dopływ',
            definition: 'Element sieci zlewni: zlewnia cieku powyżej węzła sieci (J w zbiegu cieków, P poza zbiegiem), do którego ciek wpływa bez odcinka. Parametry, jak dla wyznaczonej zlewni, mierzy się z komórek samego dopływu.',
            reading: 'W węźle hydrogram dopływu dodaje się do innych fal, które tam wpływają; szczyt poniżej zbiegu zależy od tego, jak w czasie nałożą się szczyty fal, a to – od czasu przepływu fal przez odcinki.',
            sources: 'USACE 2000 (HEC-HMS); USDA-NRCS 2014 (NEH 630-17); KZGW 2017',
            guide: 'o-network-headwater',
        },
        'network-intermediate': {
            title: 'Przyrzecze',
            definition: 'Element sieci zlewni: obszar, z którego woda spływa do odcinka rzeki między jego końcami – zlewnia dolnego końca odcinka bez elementów, które wpływają do jego górnego końca. Parametry, jak dla wyznaczonej zlewni, mierzy się z komórek przyrzecza.',
            reading: 'To dopływ boczny odcinka, rozłożony wzdłuż niego: wpływa wprost do węzła na dolnym końcu odcinka, więc omija przesunięcie i spłaszczenie fali w odcinku.',
            sources: 'USDA-NRCS 2014 (NEH 630-17); Ponce 2014; USACE 2000 (HEC-HMS)',
            guide: 'o-network-intermediate',
        },
        reach_length_km: {
            title: 'Długość odcinka',
            symbol: 'L_o',
            definition: 'Długość odcinka rzeki od górnego do dolnego końca: różnica odległości spływu jego końców do ujścia obszaru danych, liczonych po kierunkach spływu z NMT. To długość linii odcinka na mapie.',
            formula: f`L_o = \frac{d_g - d_d}{1000}`,
            variables: [
                ['d_g', 'odległość spływu z komórki górnego końca odcinka do ujścia obszaru danych', 'm'],
                ['d_d', 'odległość spływu z komórki dolnego końca odcinka do ujścia obszaru danych', 'm'],
            ],
            unit: 'km',
            reading: 'W metodzie Muskingum–Cunge wyznacza czas przepływu fali ($K = L_o/c$, $c$ – prędkość fali): dłuższy odcinek opóźnia szczyt i bardziej go spłaszcza. Czy linia biegnie korytem, pokazuje „Długość wzdłuż BDOT10k”.',
            sources: 'Ponce 2014; USDA-NRCS 2014 (NEH 630-17); USACE 2000 (HEC-HMS)',
            guide: 'o-reach_length_km',
        },
        reach_slope_m_per_m: {
            title: 'Spadek odcinka',
            symbol: 'I_o',
            definition: 'Różnica wysokości NMT w komórkach końców odcinka podzielona przez jego długość („NMT na końcach”). Gdy NMT nie opada albo na którymś końcu brak danych, przyjmuje się spadek minimalny 0,0001 m/m, czyli 0,1 ‰ („minimalny (NMT nie opada)”).',
            formula: f`I_o = \frac{H_g - H_d}{1000 · L_o}`,
            variables: [
                ['H_g', 'wysokość NMT w komórce górnego końca odcinka', 'm n.p.m.'],
                ['H_d', 'wysokość NMT w komórce dolnego końca odcinka', 'm n.p.m.'],
                ['L_o', 'długość odcinka', 'km'],
            ],
            unit: 'm/m (w panelu w ‰)',
            reading: 'W metodzie Muskingum–Cunge na łagodnym odcinku fala płynie wolniej i bardziej się spłaszcza, a na stromym – szybciej i prawie bez spłaszczenia.',
            sources: 'Ponce 2014; USACE 2000 (HEC-HMS); USDA-NRCS 2014 (NEH 630-17)',
            guide: 'o-reach_slope_m_per_m',
        },
        reach_vector_length_km: {
            title: 'Długość odcinka wzdłuż cieków BDOT10k',
            symbol: 'L_{o,BDOT}',
            definition: 'Kontrolna długość odcinka mierzona wzdłuż linii cieków BDOT10k (rzek i strumieni, kanałów, rowów): linię odcinka z NMT próbkuje się co 10 m, a każdą próbkę przypisuje do najbliższej linii BDOT10k w promieniu 25 m.',
            formula: f`L_{o,BDOT} = \frac{1}{1000} ∑_{k=1}^{n-1} s_k`,
            variables: [
                ['s_k', 'odległość między k-tą a następną próbką: wzdłuż wspólnej linii BDOT10k albo między rzutami próbek na ich linie', 'm'],
                ['n', 'liczba próbek', '–'],
            ],
            unit: 'km',
            reading: 'Pozwala sprawdzić, czy linia odcinka z NMT biegnie korytem; do trasowania służy „Długość odcinka”. Wartość „brak”: co najmniej jedna próbka nie ma linii BDOT10k w promieniu 25 m.',
            sources: 'USACE 2000 (HEC-HMS); USDA-NRCS 2014 (NEH 630-17)',
            guide: 'o-reach_vector_length_km',
        },

        // ── Hietogram: formularz ───────────────────────────────────────
        'hydro-depth': {
            title: 'Opad projektowy',
            symbol: 'P',
            definition: 'Wysokość opadu o wybranym czasie trwania $D$, którą podaje użytkownik – np. kwantyl z normy lub ze statystyki opadów stacji; Hydrograf jej nie wylicza. Wysokość ponad obwiednią rekordów świata jest odrzucana:',
            formula: f`P ≤ 422 · D^{0,475}`,
            variables: [
                ['P', 'opad projektowy', 'mm'],
                ['D', 'czas trwania opadu', 'h'],
            ],
            unit: 'mm (większy od 0)',
            reading: DEPTH_SOURCE.text('pl') + ' Opad punktowy jest reprezentatywny do ok. 10 km²; w większej zlewni zmniejsza go współczynnik redukcji obszarowej.',
            sources: 'KZGW 2017; DVWK 1984 (za KZGW 2017); Jennings 1950',
            guide: 'o-design-depth',
        },
        'hydro-duration': {
            title: 'Czas trwania opadu',
            symbol: 'D',
            definition: 'Czas trwania opadu projektowego. Dla wybranych $D$ i $p$ wysokość opadu $P$ to kwantyl opadu maksymalnego z atlasu PMAXTP, uśredniony w zlewni wielobokami równego opadu (Thiessena).',
            formula: f`P = \frac{1}{A} ∑_{i=1}^{K} P_i A_i`,
            variables: [
                ['P_i', 'opad PMAXTP w i-tym punkcie siatki', 'mm'],
                ['A_i', 'pole wieloboku i-tego punktu wewnątrz zlewni', 'km²'],
                ['A', 'powierzchnia zlewni', 'km²'],
                ['K', 'liczba punktów, których wieloboki obejmują zlewnię', '–'],
            ],
            unit: 'min lub h (od 5 min do 72 h)',
            reading: 'Dłuższy opad ma większą sumę, ale mniejsze średnie natężenie; krytyczny czas trwania, dający największe wezbranie, nie jest znany z góry (wg DVWK zwykle między $T_c$ a $2 T_c$), więc warto porównać kilka czasów trwania.',
            sources: 'IMGW-PIB 2022 (PMAXTP); KZGW 2017; DVWK 1984 (za KZGW 2017)',
            guide: 'o-hydro-duration',
        },
        'hydro-arf': {
            title: 'Współczynnik redukcji obszarowej (własny)',
            symbol: 'ARF',
            definition: 'Własny mnożnik opadu PMAXTP, przeliczający średnią opadów punktowych na opad obszarowy; pole puste (domyślnie) – bez redukcji. Nie jest wyliczany: wartość i jej uzasadnienie (krzywa redukcyjna, źródło) podaje użytkownik.',
            formula: f`P = ARF · P_{PMAXTP}`,
            variables: [
                ['P_{PMAXTP}', 'opad PMAXTP: średnia w zlewni albo IDW w punkcie', 'mm'],
                ['ARF', 'współczynnik redukcji obszarowej, 0 < ARF ≤ 1', '–'],
            ],
            unit: '– (0 < ARF ≤ 1)',
            reading: 'Opad punktowy jest reprezentatywny do ok. 10 km²; dla większych zlewni redukcja rośnie z powierzchnią i maleje z czasem trwania opadu, a dla 10–100 km² nie przekracza 10 %.',
            sources: 'KZGW 2017; DVWK 1984 (za KZGW 2017); Chow i in. 1988 (za KZGW 2017)',
            guide: 'o-hydro-arf',
        },
        'hydro-probability': {
            title: 'Prawdopodobieństwo przewyższenia',
            symbol: 'p',
            definition: 'Prawdopodobieństwo, że w danym roku opad o czasie trwania $D$ osiągnie lub przekroczy wysokość $P$ (kwantyl PMAXTP); odpowiada mu okres powtarzalności $T$.',
            formula: f`T = \frac{100}{p}`,
            variables: [
                ['p', 'prawdopodobieństwo przewyższenia', '%'],
                ['T', 'okres powtarzalności', 'lata'],
            ],
            unit: '%',
            reading: 'Mniejsze $p$ – rzadszy i wyższy opad, a przy tych samych założeniach większy odpływ; np. $p = 1 %$ to $T = 100$ lat. Hydrogramowi przypisuje się $p$ opadu – to założenie metodyki, bo opad stuletni nie zawsze wywołuje wezbranie stuletnie.',
            sources: 'IMGW-PIB 2022 (PMAXTP); KZGW 2017; USGS 2018',
        },
        'hydro-hyetograph-type': {
            title: 'Rozkład opadu w czasie (hietogram)',
            definition: 'Rozkład opadu na $n = D/Δt$ kroków po 5 min: Beta – według rozkładu Beta ($α$, $β$), Euler II – z przyrostów krzywej PMAXTP wysokość–czas trwania, największy od 0,3 czasu trwania, Blokowy – stałe natężenie.',
            formula: [
                f`P_i = P · [I_{i/n}(α, β) - I_{(i-1)/n}(α, β)]`,
                f`Δh_j = h(j Δt) - h((j - 1) Δt)`,
                f`P_i = \frac{P}{n}`,
            ],
            variables: [
                ['P_i', 'opad w i-tym kroku, $i = 1…n$', 'mm'],
                ['I_u(α, β)', 'dystrybuanta rozkładu Beta: część sumy, która spadła do chwili $u·D$', '–'],
                ['h(D)', 'opad PMAXTP o czasie trwania $D$ przy wybranym $p$, średni w zlewni (razy własny ARF); między czasami tablicy liniowo względem ln D', 'mm'],
                ['Δh_j', 'przyrost krzywej w j-tym kroku: $Δh_1$ w bloku od 0,3 D zaokrąglonego w dół do kroku, $Δh_2$, $Δh_3$… przed nim, reszta po nim', 'mm'],
            ],
            unit: 'mm w kroku',
            reading: 'Przy tej samej sumie rozkład zmienia wysokość i czas kulminacji: blok spadający później daje więcej odpływu (straty $I_a$ są już pokryte). W Eulerze II każde $m$ bloków wokół szczytu ma opad PMAXTP dla $m·Δt$. Nie dotyczy własnej serii opadu.',
            sources: 'KZGW 2017; ATV-DVWK 2001 (A 118, za Thewes 2005); Malitz 2009; Kaźmierczak i Kotowski 2012; Chow i in. 1988; Wachulec i in. 2016',
            guide: 'o-hydro-hyetograph-type',
        },
        'hydro-alpha': {
            title: 'Parametr α rozkładu Beta',
            symbol: 'α',
            definition: 'Parametr kształtu rozkładu Beta; razem z $β$ ustala, kiedy w czasie trwania wypada szczyt opadu. Domyślnie $α = 2$, $β = 5$: szczyt w 0,2 czasu trwania; zakres $0 < α ≤ 20$.',
            formula: BETA_PEAK.formula,
            variables: BETA_PEAK.variables,
            unit: '–',
            reading: 'Wczesny szczyt ($α < β$) pada na zlewnię, w której straty nie są jeszcze pokryte, więc kulminacja jest zwykle niższa i wcześniejsza; późny ($α > β$) daje wyższą i późniejszą. Przy $α = β$ opad jest symetryczny.',
            sources: 'Chow i in. 1988; Wachulec i in. 2016',
            guide: 'o-hydro-alpha',
        },
        'hydro-beta': {
            title: 'Parametr β rozkładu Beta',
            symbol: 'β',
            definition: 'Parametr kształtu rozkładu Beta; razem z $α$ ustala, kiedy w czasie trwania wypada szczyt opadu. Domyślnie $β = 5$, zakres $0 < β ≤ 20$.',
            formula: BETA_PEAK.formula,
            variables: BETA_PEAK.variables,
            unit: '–',
            reading: 'Większe $β$ przy tym samym $α$ przesuwa szczyt ku początkowi opadu; $α = β$ daje opad symetryczny. Przy stałym $α : β$ większe wartości obu zmniejszają rozrzut opadu w czasie, a gdy szczyt leży wewnątrz opadu (np. $α, β ≥ 2$), zwiększają też największe natężenie.',
        },
        'hydro-amc': {
            title: 'Uwilgotnienie początkowe (AMC)',
            definition: 'Stan zlewni przed opadem wg SCS (w nowszych wydaniach NRCS – ARC): I – suche, II – przeciętne (domyślnie; dla niego podawane są wartości CN), III – mokre. CN zlewni, podany dla AMC II, jest przeliczany:',
            formula: [
                f`CN_{\text{I}} = \frac{CN}{2,281 - 0,01281 · CN}`,
                f`CN_{\text{III}} = \frac{CN}{0,427 + 0,00573 · CN}`,
            ],
            variables: [['CN', 'CN zlewni dla AMC II', '–']],
            reading: 'AMC III podnosi CN (mniejsza retencja, większy odpływ), AMC I go obniża, np. CN 78,3 daje 61 przy AMC I i 89 przy AMC III; ten sam opad może więc dać kilkakrotnie różny odpływ.',
            sources: 'Hawkins i in. 1985 (za Ponce i Hawkins 1996); USDA-NRCS 2004 (NEH 630-10)',
            guide: 'o-hydro-amc',
        },
        'custom-rain': {
            title: 'Własna seria opadu',
            definition: 'Własny hietogram zamiast opadu PMAXTP i rozkładu: wysokość opadu w każdym kroku czasowym o stałej długości $Δt$. Czas trwania $D$ musi być wielokrotnością kroku.',
            formula: [f`n = \frac{D}{Δt}`, f`P = ∑_{i=1}^{n} P_i`],
            variables: [
                ['D', 'czas trwania opadu', 'min'],
                ['Δt', 'krok czasowy (większy od 0, najwyżej 1440)', 'min'],
                ['n', 'liczba kroków (od 1 do 2000)', '–'],
                ['P_i', 'opad w i-tym kroku (≥ 0)', 'mm'],
                ['P', 'suma opadu (większa od 0)', 'mm'],
            ],
            reading: 'Seria, np. z deszczomierza, daje hydrogram konkretnego zdarzenia – bez przypisanego prawdopodobieństwa – i zachowuje rzeczywisty rozkład natężenia. Wpisz wysokości opadu w kroku [mm], a nie natężenia [mm/h].',
            sources: 'KZGW 2017',
            guide: 'o-custom-rain',
        },

        // ── Hietogram: wyniki ──────────────────────────────────────────
        total_precip_mm: {
            title: 'Opad całkowity',
            symbol: 'P',
            definition: 'Suma opadu we wszystkich krokach hietogramu: wysokość z PMAXTP albo suma własnej serii opadu.',
            formula: f`P = ∑_{i=1}^{n} P_i`,
            variables: [['P_i', 'opad w i-tym kroku', 'mm'], ['n', 'liczba kroków', '–']],
            unit: 'mm',
            reading: 'W metodzie SCS-CN objętość odpływu zależy tylko od sumy opadu i CN, nie od natężenia: poniżej strat $I_a$ odpływu nie ma, powyżej $P_e$ rośnie szybciej niż proporcjonalnie do $P$. Rozkład opadu w czasie decyduje o przyrostach $P_e$, liczonych z sumy narastającej, a więc o kształcie i kulminacji fali.',
            sources: 'USDA-NRCS 2004 (NEH 630-10); USDA-SCS 1986 (TR-55)',
        },
        pmaxtp_interpolation: {
            title: 'Opad PMAXTP: skąd wysokość',
            definition: 'Jak powstała wysokość opadu PMAXTP z punktów siatki co 2 km: „średnia w zlewni” – ważona wielobokami równego opadu (Thiessena), „w punkcie (IDW)” – interpolacja z 4 najbliższych punktów, gdy granica zlewni nie jest znana.',
            formula: [f`P = \frac{1}{A} ∑_{i=1}^{K} P_i A_i`, f`P = \frac{∑ P_i / d_i^2}{∑ 1 / d_i^2}`],
            variables: [
                ['P_i', 'opad PMAXTP w i-tym punkcie siatki', 'mm'],
                ['A_i', 'pole wieloboku i-tego punktu wewnątrz zlewni', 'km²'],
                ['A', 'powierzchnia zlewni', 'km²'],
                ['d_i', 'IDW: odległość punktu siatki od klikniętego punktu', 'm'],
            ],
            reading: 'Liczba to użyte punkty siatki, przy średniej w zlewni – te, których wieloboki obejmują zlewnię; ich opad i wagi zawierają pliki „Hietogram JSON” i „Punkty PMAXTP (GeoJSON)”.',
            sources: 'KZGW 2017; IMGW-PIB 2022 (PMAXTP); DVWK 1984 (za KZGW 2017)',
            guide: 'o-pmaxtp_interpolation',
        },
        'rain-export': {
            title: 'Eksport hietogramu',
            definition: 'Pliki z opadem ostatnio policzonego hydrogramu: hietogram (CSV lub JSON) i punkty siatki PMAXTP, z których powstała wysokość opadu (GeoJSON).',
            reading: 'Pozwalają sprawdzić i powtórzyć obliczenie opadu projektowego w innym programie, np. wczytać punkty i granicę zlewni do QGIS; przy własnej serii opadu punktów PMAXTP nie ma.',
            guide: 'o-rain-export',
        },
        total_effective_mm: {
            title: 'Opad efektywny',
            symbol: 'P_e',
            definition: 'Część opadu, która odpływa po odjęciu strat (metoda SCS-CN): wysokość odpływu bezpośredniego. Liczony od sumy narastającej; przyrosty w kolejnych krokach tworzą hietogram opadu efektywnego, splatany z hydrogramem jednostkowym.',
            formula: f`P_e = \frac{(P - I_a)^2}{P - I_a + S}`,
            variables: [['P', 'suma opadu', 'mm'], ['I_a', 'straty początkowe', 'mm'], S],
            unit: 'mm',
            reading: 'Objętość fali $V = P_e·A$; gdy $P ≤ I_a$, $P_e = 0$ – odpływu nie ma. Przy odpływie poniżej ok. 13 mm metoda SCS-CN jest mniej dokładna.',
            sources: 'USDA-NRCS 2004 (NEH 630-10); USDA-SCS 1986 (TR-55); Chow i in. 1988',
            guide: 'o-total_effective_mm',
        },
        runoff_coefficient: {
            title: 'Współczynnik odpływu',
            symbol: 'ψ',
            definition: 'Udział opadu efektywnego w opadzie całkowitym, wynik bilansu; to nie jest współczynnik spływu $C$ metody racjonalnej (FAA).',
            formula: f`ψ = \frac{P_e}{P}`,
            variables: [['P_e', 'opad efektywny', 'mm'], ['P', 'opad całkowity', 'mm']],
            unit: '–',
            reading: 'Jaka część opadu odpływa: 0 – nic, 1 – całość. Nie jest stałą zlewni: w metodzie SCS-CN rośnie z CN, z sumą opadu (gdy $P > I_a$) i z uwilgotnieniem – w przykładzie NEH 630 wynosi 15 %, 42 % i 70 % przy AMC I, II i III.',
            sources: 'USDA-NRCS 2004 (NEH 630-10); WMO i UNESCO 2012',
        },
        cn_used: {
            title: 'CN użyty w obliczeniu',
            symbol: 'CN',
            definition: 'Wartość CN, z której policzono retencję $S$ i straty $I_a$, a więc opad efektywny i cały hydrogram: CN zlewni (AMC II) albo – przy AMC I lub III – wartość przeliczona i zaokrąglona do liczby całkowitej.',
            unit: '–',
            reading: 'Różnica wobec CN zlewni pokazuje wpływ przyjętego uwilgotnienia (w przykładzie NEH 630 odpływ wynosi od 36 % do 165 % wartości dla AMC II). Zlewnia bez CN (bez pokrycia terenu albo grup glebowych) nie ma hydrogramu, dopóki nie podasz CN w trybie zaawansowanym.',
            sources: 'USDA-NRCS 2004 (NEH 630-10)',
        },
        retention_mm: {
            title: 'Retencja maksymalna',
            symbol: 'S',
            definition: 'Potencjalna maksymalna retencja zlewni po rozpoczęciu odpływu (metoda SCS-CN), liczona z CN użytego w obliczeniu; wyznacza $I_a$ i $P_e$.',
            formula: f`S = \frac{25400}{CN} - 254`,
            variables: [['CN', 'CN użyty w obliczeniu', '–']],
            unit: 'mm',
            reading: 'Opisuje zdolność kompleksu gleba–pokrycie do zatrzymania wody i w zasadzie nie zmienia się między opadami. Im większa, tym mniejszy opad efektywny: przy bardzo dużym opadzie łączne straty dążą do $S + I_a$, a przy $CN = 100$ jest $S = 0$ i cały opad odpływa.',
            sources: 'USDA-NRCS 2004 (NEH 630-10); USDA-SCS 1986 (TR-55)',
        },
        initial_abstraction_mm: {
            title: 'Straty początkowe',
            symbol: 'I_a',
            definition: 'Opad zatrzymany przed początkiem odpływu: intercepcja, retencja w zagłębieniach terenu, wsiąkanie i parowanie; odejmowany od sumy narastającej opadu.',
            formula: 'I_a = 0,2 · S',
            variables: [S],
            unit: 'mm',
            reading: 'Próg opadu, poniżej którego nie ma odpływu bezpośredniego – przy małym opadzie hydrogram może być zerowy; np. dla CN 78 $I_a$ ≈ 14 mm, przy AMC I (CN 61) ≈ 32 mm, przy AMC III (CN 89) ≈ 6 mm.',
            sources: 'USDA-NRCS 2004 (NEH 630-10); USDA-NRCS 2025 (NEH 630-H); USDA-SCS 1986 (TR-55); Hawkins i in. 2002; Woodward i in. 2003',
            guide: 'o-initial_abstraction_mm',
        },

        // ── Hydrogram: formularz ───────────────────────────────────────
        'hydro-uh-model': {
            title: 'Model hydrogramu jednostkowego',
            definition: 'Hydrogram jednostkowy to hydrogram odpływu bezpośredniego z 1 mm opadu efektywnego, równomiernego na całej zlewni, w jednym kroku $Δt$.',
            reading: 'Model ustala czas i wysokość szczytu, nie objętość odpływu.',
            sources: 'Sherman 1932 (za Chow i in. 1988); Chow i in. 1988; USDA-NRCS 2007 (NEH 630-16)',
            guide: 'o-hydro-uh-model',
        },
        'hydro-tc-method': {
            title: 'Czas koncentracji',
            symbol: 'T_c',
            definition: 'Czas dopływu wody do ujścia z hydraulicznie najdalszego punktu zlewni – o najdłuższym czasie dopływu.',
            unit: 'min',
            reading: 'Krótszy $T_c$ – szczyt wcześniejszy i wyższy; metoda zmienia hydrogram tylko w modelu SCS.',
            sources: 'USDA-NRCS 2010 (NEH 630-15); USDA-SCS 1986 (TR-55); Grimaldi i in. 2012',
            guide: 'o-hydro-tc-method',
        },
        'hydro-tc-runoff-coeff': {
            title: 'Współczynnik spływu (FAA)',
            symbol: 'C',
            definition: 'Współczynnik spływu metody racjonalnej ($Q = C i A$), wymagany w metodzie FAA: wyznacza w niej czas spływu po powierzchni, proporcjonalny do $1,1 - C$.',
            unit: '–',
            reading: 'Wybierz z tabeli I FAA (1970) wartość dla powierzchni, po której spływa woda, np. 0,75–0,95 dla szczelnych dachów, 0,10–0,30 dla gruntów słabo przepuszczalnych z darnią (spadek 1–2 %); przy kilku powierzchniach – średnią ważoną ich powierzchnią.',
            sources: 'FAA 1970; Chow i in. 1988',
            guide: 'o-hydro-tc-runoff-coeff',
        },
        'hydro-tc-retardance': {
            title: 'Współczynnik oporu (Kerby)',
            symbol: 'N',
            definition: 'Bezwymiarowy współczynnik oporu (retardance) Kerby’ego dla spływu po stoku – podobny w idei do współczynnika Manninga, ale znacznie większy; wymagany w metodach Kerby i Kerby-Kirpich.',
            unit: '–',
            reading: 'Wybierz z tabeli Kerby’ego, bez interpolacji, wartość dla powierzchni, po której spływa woda, np. 0,02 (asfalt, beton), 0,40 (pastwisko), 0,80 (gęsta trawa, las iglasty); czas spływu po stoku rośnie jak $N^{0,467}$.',
            sources: 'Kerby 1959 (za Fang i in. 2005, tab. 3.3); TxDOT 2019; Roussel i in. 2005',
            guide: 'o-hydro-tc-retardance',
        },
        'hydro-nash-estimation': {
            title: 'Estymacja parametrów Nasha',
            definition: 'Sposób wyznaczenia liczby zbiorników $N$ i stałej retencji $K$ kaskady Nasha z cech zlewni i opadu.',
            reading: 'Metody dają różne $N$ i $K$, a więc różne $Q_{max}$ i czas do szczytu – warto porównać wyniki.',
            sources: 'Nash 1957; Chow i in. 1988',
            guide: 'o-hydro-nash-estimation',
        },
        'hydro-snyder-ct': {
            title: 'Współczynnik czasu (Snyder)',
            symbol: 'C_t',
            definition: 'Współczynnik opóźnienia w modelu Snydera (domyślnie 1,5), w postaci metrycznej (długości w km); ujmuje wpływ spadku i retencji zlewni na opóźnienie.',
            formula: f`t_L = C_t (L_{max} L_c)^{0,3}`,
            variables: [L_MAX_DIVIDE, L_C, ['t_L', 'opóźnienie zlewni', 'h']],
            unit: '–',
            reading: 'Większy $C_t$ – dłuższe opóźnienie, szczyt później i niższy. Bez pomiarów $C_t$ przyjmuje się z kalibracji w zlewniach tego samego regionu; typowe 1,35–1,65 to przeliczone 1,8–2,2 z Appalachów.',
            sources: 'Snyder 1938 (za Chow i in. 1988); Chow i in. 1988; Young i in. 1986; USACE 2000 (HEC-HMS)',
            guide: 'o-hydro-snyder-ct',
        },
        'hydro-snyder-cp': {
            title: 'Współczynnik szczytu (Snyder)',
            symbol: 'C_p',
            definition: 'Współczynnik przepływu szczytowego w modelu Snydera (domyślnie 0,6); odzwierciedla retencję zlewni – mniejszy przy dużej retencji, większy przy małej.',
            formula: f`q_p = 0,275 · C_p \frac{A}{t_L}`,
            variables: [A, ['t_L', 'opóźnienie zlewni', 'h'], ['q_p', 'przepływ szczytowy hydrogramu jednostkowego', 'm³/s na 1 mm']],
            unit: '–',
            reading: 'Typowo 0,4–0,8. Szczyt hydrogramu jednostkowego jest proporcjonalny do $C_p$: przy objętości 1 mm większy $C_p$ (mniejsza retencja) daje hydrogram wyższy i węższy.',
            sources: 'Snyder 1938 (za Chow i in. 1988); Meier 1964; USACE 2000 (HEC-HMS); TxDOT 2019; Ponce 2013',
            guide: 'o-hydro-snyder-cp',
        },

        // ── Hydrogram: wyniki ──────────────────────────────────────────
        peak_discharge_m3s: {
            title: 'Przepływ maksymalny',
            symbol: 'Q_{max}',
            definition: 'Największa rzędna hydrogramu odpływu bezpośredniego w ujściu – bez przepływu bazowego.',
            formula: 'Q_{max} = max_k Q_k',
            variables: [['Q_k', 'przepływ w k-tym kroku hydrogramu', 'm³/s']],
            unit: 'm³/s',
            reading: 'Główny wynik projektowy – podstawa wymiarowania budowli wodnych. Rośnie z opadem efektywnym i powierzchnią; przy tej samej objętości jest wyższy w zlewniach o szybkiej odpowiedzi (krótki czas koncentracji, zwarty kształt), a w modelu maleje ze wzrostem $T_c$ (SCS), $K$ przy stałym $N$ (Nash) i $t_L$ (Snyder).',
            sources: 'USDA-NRCS 2007 (NEH 630-16); Chow i in. 1988',
        },
        time_to_peak_min: {
            title: 'Czas do szczytu',
            symbol: 't_p',
            definition: 'Czas od początku opadu do wystąpienia $Q_{max}$, odczytany z siatki czasu hydrogramu – z dokładnością do kroku $Δt$.',
            unit: 'min',
            reading: 'Zależy od rozkładu opadu w czasie i od czasu reakcji zlewni – w modelu od $T_c$ (SCS), $N$ i $K$ (Nash) albo $t_L$ (Snyder): zlewnie o dłuższym czasie koncentracji, np. wydłużone, osiągają szczyt później (w przykładzie NEH 630: 1,5 h wobec 4,0 h przy tej samej powierzchni).',
            sources: 'USDA-NRCS 2007 (NEH 630-16); USDA-SCS 1986 (TR-55)',
        },
        total_volume_m3: {
            title: 'Objętość odpływu',
            symbol: 'V',
            definition: 'Objętość wody odpływającej w czasie całego hydrogramu: pole pod hydrogramem.',
            formula: 'V = ∑_k Q_k · 60 Δt',
            variables: [['Q_k', 'przepływ w k-tym kroku', 'm³/s'], DT],
            unit: 'm³',
            reading: 'Objętość odpływu bezpośredniego jest równa $P_e·A$ (1 mm z 1 km² to 1000 m³), w obliczeniu z dokładnością do dyskretyzacji; model hydrogramu rozkłada ją tylko w czasie. Obok szczytu decyduje m.in. o potrzebnej pojemności retencji.',
            sources: 'Chow i in. 1988; USDA-SCS 1986 (TR-55)',
        },
        tc_method: {
            title: 'Metoda czasu koncentracji',
            definition: 'Metoda, którą policzono $T_c$ (wybór w polu „Metoda Tc”).',
            reading: 'Wybór metody może zmienić $T_c$ kilkukrotnie, a przez to czas i wysokość szczytu hydrogramu – ale tylko w modelu SCS; w modelu Snydera $T_c$ jest liczony, lecz nie zmienia hydrogramu.',
            sources: 'Grimaldi i in. 2012; Roussel i in. 2005',
        },
        tc_min: {
            title: 'Czas koncentracji',
            symbol: 'T_c',
            definition: 'Czas dopływu wody z hydraulicznie najdalszego punktu zlewni do ujścia, policzony wybraną metodą.',
            formula: 't_{lag} = 0,6 · T_c',
            variables: [['t_{lag}', 'opóźnienie zlewni: czas od środka ciężkości opadu efektywnego do szczytu odpływu (model SCS)', 'min']],
            unit: 'min',
            reading: 'Krótszy $T_c$ oznacza szybszą reakcję zlewni – wcześniejszy i wyższy szczyt. W modelu SCS czas do szczytu hydrogramu jednostkowego wynosi $Δt/2 + 0,6·T_c$; w modelu Snydera $T_c$ nie zmienia hydrogramu.',
            sources: 'USDA-NRCS 2010 (NEH 630-15); USDA-NRCS 2007 (NEH 630-16)',
        },
        uh_model: {
            title: 'Model hydrogramu jednostkowego',
            definition: 'Model użyty w obliczeniu (dla Nasha w nawiasie sposób estymacji $N$ i $K$). Hydrogram odpływu jest splotem przyrostów opadu efektywnego z hydrogramem jednostkowym $u$ – odpowiedzią zlewni na 1 mm opadu efektywnego w jednym kroku:',
            formula: 'Q_k = ∑_{i=0}^{k} P_{e,i} · u_{k-i}',
            variables: [
                ['Q_k', 'przepływ w chwili $k·Δt$ od początku opadu', 'm³/s'],
                ['P_{e,i}', 'opad efektywny w i-tym kroku (liczonym od 0)', 'mm'],
                ['u_j', 'rzędna hydrogramu jednostkowego po $j$ krokach', 'm³/s na 1 mm'],
            ],
            reading: 'Model ustala czas i wysokość szczytu, a objętość odpływu zależy od opadu efektywnego i powierzchni. Splot zakłada liniową i niezmienną w czasie odpowiedź zlewni.',
            sources: 'Chow i in. 1988; USDA-NRCS 2007 (NEH 630-16)',
            guide: 'o-hydro-uh-model',
        },
        nash_n: {
            title: 'Liczba zbiorników kaskady Nasha',
            symbol: 'N',
            definition: 'Liczba jednakowych zbiorników liniowych w kaskadzie Nasha (może być ułamkowa), wyznaczona wybraną estymacją.',
            formula: ['t_{lag} = N · K', 't_p = (N - 1) · K'],
            variables: [['K', 'stała retencji zbiornika', 'min'], ['t_{lag}', 'opóźnienie: środek ciężkości hydrogramu chwilowego', 'min'], ['t_p', 'czas do szczytu hydrogramu chwilowego (dla $N > 1$)', 'min']],
            unit: '–',
            reading: '$N$ decyduje o kształcie odpowiedzi zlewni – od natychmiastowej, wykładniczo malejącej ($N = 1$) po stopniowo narastającą (większe $N$); razem z $K$ ustala opóźnienie $N·K$, a przy stałym $K$ większe $N$ daje szczyt później i niższy.',
            sources: 'Nash 1957; Chow i in. 1988',
        },
        nash_k_min: {
            title: 'Stała retencji zbiornika',
            symbol: 'K',
            definition: 'Stała retencji każdego zbiornika kaskady Nasha, wyznaczona wybraną estymacją parametrów Nasha.',
            formula: f`u(t) = \frac{1}{K Γ(N)} (\frac{t}{K})^{N-1} e^{-t/K}`,
            variables: [['u(t)', 'rzędna hydrogramu chwilowego', '1/min'], ['N', 'liczba zbiorników', '–'], ['Γ', 'funkcja gamma', ''], ['t', 'czas od opadu', 'min']],
            unit: 'min',
            reading: '$K$ jest skalą czasu odpowiedzi zlewni (zbiornik liniowy: retencja $S = K·Q$): przy stałym $N$ hydrogram chwilowy rozciąga się proporcjonalnie do $K$ – opóźnienie $N·K$ rośnie, a szczyt maleje jak $1/K$.',
            sources: 'Nash 1957; Chow i in. 1988',
        },
        nash_forest_pct: {
            title: 'Udział lasów w zlewni',
            symbol: 'W',
            definition: 'Udział powierzchni leśnych w powierzchni zlewni według pokrycia terenu (klasa „las”, tereny leśne BDOT10k PTLZ), z dokładnością do 0,1 %; użyty jako $W$ w metodzie Lutza.',
            formula: f`W = 100 · \frac{A_{las}}{∑ A_j}`,
            variables: [['A_{las}', 'powierzchnia lasów w zlewni', 'm²'], ['A_j', 'powierzchnia j-tej klasy pokrycia terenu w zlewni', 'm²']],
            unit: '%',
            reading: 'Lasy wydłużają czas do szczytu hydrogramu chwilowego ($t_p ∝ e^{0,004 W}$; np. o 22 % przy 50 % lasów), więc szczyt jest późniejszy i niższy.',
            sources: 'Lutz 1984 (za KZGW 2017 i Assmann 1999); KZGW 2017',
        },
        nash_urban_pct: {
            title: 'Udział terenów zurbanizowanych w zlewni',
            symbol: 'U',
            definition: 'Udział terenów zabudowanych i komunikacyjnych (zabudowa, drogi i place utwardzone) w powierzchni zlewni według pokrycia terenu, z dokładnością do 0,1 %; użyty jako $U$ w metodzie Lutza.',
            formula: f`U = 100 · \frac{A_{zab} + A_{dr}}{∑ A_j}`,
            variables: [['A_{zab}', 'powierzchnia terenów zabudowanych w zlewni', 'm²'], ['A_{dr}', 'powierzchnia dróg i placów w zlewni', 'm²'], ['A_j', 'powierzchnia j-tej klasy pokrycia terenu w zlewni', 'm²']],
            unit: '%',
            reading: 'Zabudowa skraca czas do szczytu hydrogramu chwilowego ($t_p ∝ e^{-0,016 U}$; np. o 27 % przy 20 % terenów zurbanizowanych), więc szczyt jest wcześniejszy i wyższy. To inna wielkość niż $U$ regresji urbanizacyjnej.',
            sources: 'Lutz 1984 (za KZGW 2017 i Assmann 1999); KZGW 2017; Rozporządzenie EGiB 2021',
            guide: 'o-nash_urban_pct',
        },
        nash_urban_fraction: {
            title: 'Wskaźnik urbanizacji',
            symbol: 'U',
            definition: 'Średnia ważona powierzchnią nieprzepuszczalność pokrycia terenu zlewni (klasy BDOT10k), użyta jako $U$ tylko w regresji urbanizacyjnej.',
            formula: f`U = \frac{∑ A_j u_j}{∑ A_j}`,
            variables: [['A_j', 'powierzchnia j-tej klasy pokrycia terenu', 'm²'], ['u_j', 'nieprzepuszczalność tej klasy', '–']],
            unit: '– (w tabeli w %)',
            reading: 'Udział powierzchni nieprzepuszczalnych skraca reakcję zlewni ($t_L ∝ (1 + U)^{-1,66}$, $k ∝ (1 + U)^{-0,62}$): przy $U = 0,2$ opóźnienie maleje o ok. 26 %, a $k$ o ok. 11 % względem zlewni bez uszczelnień – hydrogram szybszy i wyższy.',
            sources: 'Sarma i in. 1969; KZGW 2017; USDA-SCS 1986 (TR-55)',
            guide: 'o-nash_urban_fraction',
        },
        nash_effective_precip_mm: {
            title: 'Opad efektywny w regresji Nasha',
            symbol: 'H',
            definition: 'Opad efektywny SCS-CN z całej sumy opadu (CN przeliczony według AMC), użyty jako $H$ w regresji urbanizacyjnej; gdy opad nie przekracza strat $I_a$, przyjmuje się $H$ = 1 mm.',
            formula: f`H = \frac{(P - I_a)^2}{P - I_a + S}`,
            variables: [['P', 'suma opadu', 'mm'], ['I_a', 'straty początkowe', 'mm'], S],
            unit: 'mm',
            reading: 'W regresji większy $H$ skraca opóźnienie ($t_L ∝ H^{-0,27}$; podwojenie $H$ – o ok. 17 %), więc parametry Nasha zależą też od opadu; to własność regresji – w pomiarach na Potoku Służewieckim opóźnienie rosło z sumą opadu.',
            sources: 'Rao i in. 1972 (za Sikorska i Banasik 2010); Sikorska i Banasik 2010',
        },
        nash_duration_h: {
            title: 'Czas trwania opadu efektywnego',
            symbol: 'D',
            definition: 'Czas, w którym przyrost opadu efektywnego jest dodatni: liczba takich kroków hietogramu razy krok $Δt$; przy opadzie z przerwami kroki bez opadu efektywnego są pomijane.',
            formula: 'D = n_e · Δt',
            variables: [['n_e', 'liczba kroków z dodatnim opadem efektywnym', '–'], DT],
            unit: 'h (pokazany też w min)',
            reading: 'Przy tej samej objętości dłuższy opad efektywny daje późniejszy i niższy szczyt: w regresji opóźnienie rośnie jak $D^{0,37}$, a $k$ jak $D^{0,22}$.',
            sources: 'Sarma i in. 1969; KZGW 2017',
        },

        // ── Zakres stosowalności: modele UH ────────────────────────────
        'hydro-uh-model:scs': {
            title: 'SCS (NRCS) – bezwymiarowy hydrogram jednostkowy',
            definition: 'Kształt z tablicy NRCS ($q/q_p$ od $t/t_p$, do $5 t_p$; Mockus 1957), skalowany czasem do szczytu $t_p$ i przepływem szczytowym $q_p$.',
            formula: [f`t_{lag} = 0,6 · T_c`, f`t_p = \frac{Δt}{2} + t_{lag}`, f`q_p = 0,208 · \frac{A}{t_p}`],
            variables: [
                TC, DT, A,
                ['t_p', 'czas do szczytu hydrogramu jednostkowego (we wzorze na $q_p$ w godzinach)', 'min'],
                ['q_p', 'przepływ szczytowy hydrogramu jednostkowego', 'm³/s na 1 mm'],
            ],
            reading: 'Szczyt rośnie jak $A/t_p$: przy tej samej powierzchni zlewnia o krótszym $T_c$ daje szczyt wyższy i wcześniejszy, więc wybór metody Tc zmienia $Q_{max}$. NEH 630 zaleca krok $Δt$ nie dłuższy niż $0,25 t_p$ – przy $Δt$ = 5 min oznacza to $T_c$ od ok. 29 min.',
            summary: 'Standardowy hydrogram NRCS (NEH 630); zalecany dla jednorodnych zlewni do ok. 52 km².',
            sources: 'Mockus 1957 (za NEH 630-16); USDA-NRCS 2007 (NEH 630-16); USDA-NRCS 2010 (NEH 630-15)',
            guide: 'o-hydro-uh-model-scs',
        },
        'hydro-uh-model:nash': {
            title: 'Nash – kaskada zbiorników liniowych',
            definition: 'Zlewnia jako $N$ jednakowych zbiorników liniowych połączonych szeregowo, każdy o stałej retencji $K$ (Nash 1957). Hydrogram chwilowy:',
            formula: [f`u(t) = \frac{1}{K Γ(N)} (\frac{t}{K})^{N-1} e^{-t/K}`, 't_{lag} = N · K', 't_p = (N - 1) · K'],
            variables: [
                ['N', 'liczba zbiorników', '–'],
                ['K', 'stała retencji zbiornika', 'min'],
                ['Γ', 'funkcja gamma', ''],
                ['t_{lag}', 'opóźnienie (środek ciężkości hydrogramu chwilowego)', 'min'],
                ['t_p', 'czas do szczytu hydrogramu chwilowego (dla $N > 1$)', 'min'],
            ],
            reading: 'Dwa parametry opisują opóźnienie ($N·K$) i rozmycie ($N·K^2$) odpowiedzi zlewni: przy stałym $N$ większe $K$, a przy stałym $K$ większe $N$ – hydrogram bardziej opóźniony i spłaszczony. Wartości $N$ i $K$ zależą od zlewni i od wybranej estymacji.',
            summary: 'Kaskada $N$ zbiorników liniowych (Nash 1957); zakres zależy od sposobu estymacji $N$ i $K$.',
            sources: 'Nash 1957; Chow i in. 1988',
            guide: 'o-hydro-uh-model-nash',
        },
        'hydro-uh-model:snyder': {
            title: 'Snyder – syntetyczny hydrogram jednostkowy',
            definition: 'Hydrogram z empirycznych zależności od długości cieku głównego do działu wodnego (tu: najdłuższej drogi spływu) i położenia środka ciężkości zlewni (Snyder 1938), przeliczony ze standardowego czasu trwania opadu $t_D$ na krok $Δt$:',
            formula: [
                f`t_L = C_t (L_{max} L_c)^{0,3}`,
                f`t_D = \frac{t_L}{5,5}`,
                f`t_{LR} = t_L + 0,25 (Δt - t_D)`,
                f`t_{pR} = t_{LR} + \frac{Δt}{2}`,
                f`q_{pR} = 0,275 · C_p \frac{A}{t_{LR}}`,
            ],
            variables: [
                ['C_t, C_p', 'współczynniki czasu (postać metryczna) i szczytu', '–'],
                L_MAX_DIVIDE, L_C,
                ['t_L', 'opóźnienie zlewni', 'h'],
                ['t_D', 'standardowy czas trwania opadu', 'h'],
                ['Δt', 'krok czasowy obliczeń – czas trwania opadu jednostkowego', 'h'],
                ['t_{LR}', 'opóźnienie dla czasu trwania opadu $Δt$', 'h'],
                ['t_{pR}', 'czas do szczytu hydrogramu jednostkowego', 'h'],
                A,
                ['q_{pR}', 'przepływ szczytowy hydrogramu jednostkowego', 'm³/s na 1 mm'],
            ],
            reading: 'Im dłuższa droga spływu i dalej od ujścia leży środek ciężkości zlewni, tym dłuższe opóźnienie i niższy szczyt, a większy $C_p$ daje hydrogram wyższy i węższy. $C_t$ i $C_p$ bierze się z kalibracji w zlewniach tego samego regionu.',
            summary: 'Hydrogram syntetyczny (Snyder 1938; zlewnie Appalachów 30–30 000 km²); $C_t$ i $C_p$ z kalibracji regionalnej.',
            sources: 'Snyder 1938 (za Chow i in. 1988); Chow i in. 1988; USACE 2000 (HEC-HMS); Ponce 2013',
            guide: 'o-hydro-uh-model-snyder',
        },

        // ── Zakres stosowalności: estymacja Nasha ──────────────────────
        'hydro-nash-estimation:from_lutz': {
            title: 'Metoda Lutza',
            definition: 'Parametry z cech fizjograficznych (Lutz 1984, w postaci z metodyki KZGW 2017): najpierw czas do szczytu $t_p$ i rzędna szczytu $u_p$ hydrogramu chwilowego, z nich $N$, a potem $K$.',
            formula: [
                f`t_p = P_1 (\frac{L_{max} L_c}{J_g^{1,5}})^{0,26} e^{-0,016 U} e^{0,004 W}`,
                'P_1 = 3,989 n + 0,028',
                f`u_p = \frac{0,66}{t_p^{1,04}}`,
                f`t_p u_p = \frac{(N - 1)^N e^{-(N - 1)}}{Γ(N)}`,
                f`K = \frac{t_p}{N - 1}`,
            ],
            variables: [
                L_MAX_DIVIDE, L_C,
                ['J_g', 'spadek wyrównany najdłuższej drogi spływu: prostej z ujścia, nad którą i pod którą pola profilu podłużnego są równe', '–'],
                ['n', 'współczynnik szorstkości Manninga koryta', 's·m^(−1/3)'],
                ['U, W', 'udział terenów zurbanizowanych i leśnych', '%'],
                ['t_p', 'czas do szczytu hydrogramu chwilowego', 'h'],
                ['u_p', 'rzędna szczytu hydrogramu chwilowego', '1/h'],
            ],
            reading: 'Czas do szczytu rośnie z długością drogi spływu i oddaleniem środka ciężkości zlewni od ujścia, maleje ze spadkiem; lasy go wydłużają, zabudowa skraca. Dłuższy czas do szczytu daje szczyt późniejszy i niższy.',
            summary: 'Zlewnie niekontrolowane quasi-naturalne (uszczelnienie < 5 %, do 236 km²) – KZGW 2017; wzór Lutza (1984) z 75 zlewni.',
            sources: 'Lutz 1984 (za KZGW 2017 i Assmann 1999); KZGW 2017; Rozporządzenie EGiB 2021',
            guide: 'o-hydro-nash-estimation-from_lutz',
        },
        'hydro-nash-estimation:from_urban_regression': {
            title: 'Regresja urbanizacyjna (Rao, Delleur, Sarma)',
            definition: 'Regresja dla zlewni zurbanizowanych i częściowo zurbanizowanych (Sarma i in. 1969; Rao i in. 1972), w postaci metrycznej jak w metodyce KZGW 2017.',
            formula: [
                f`t_L = 1,28 · A^{0,46} (1 + U)^{-1,66} H^{-0,27} D^{0,37}`,
                f`k = 0,56 · A^{0,39} (1 + U)^{-0,62} H^{-0,11} D^{0,22}`,
                f`N = \frac{t_L}{k}`,
            ],
            variables: [
                A,
                ['U', 'udział powierzchni nieprzepuszczalnych', '–'],
                ['H', 'opad efektywny', 'mm'],
                ['D', 'czas trwania opadu efektywnego', 'h'],
                ['t_L', 'opóźnienie środka ciężkości odpływu względem środka ciężkości opadu efektywnego', 'h'],
                ['k', 'stała retencji zbiornika ($K = 60 k$ min)', 'h'],
            ],
            reading: 'Większy udział powierzchni nieprzepuszczalnych skraca opóźnienie i zmniejsza $K$ oraz $N$ – szczyt hydrogramu chwilowego jest wyższy i wcześniejszy; parametry zależą też od opadu ($H$, $D$), więc nie są stałą cechą zlewni.',
            summary: 'Zlewnie zurbanizowane (KZGW 2017: do 52 km²); regresja z danych z 11 zlewni w Indianie i Teksasie (0,12–50 km²).',
            sources: 'Sarma i in. 1969; Rao i in. 1972; KZGW 2017',
            guide: 'o-hydro-nash-estimation-from_urban_regression',
        },

        // ── Zakres stosowalności: metody Tc ────────────────────────────
        'hydro-tc-method:nrcs': {
            title: 'NRCS – równanie opóźnienia (lag)',
            definition: 'Opóźnienie zlewni z równania NRCS (Mockus 1961; NEH 630, rozdz. 15) przeliczone na czas koncentracji, $T_c = t_{lag}/0,6$. Opór powierzchni zlewni ujmuje przez CN.',
            formula: f`T_c = 0,014147 · L_{max}^{0,8} (S + 25,4)^{0,7} I_{śr}^{-0,5}`,
            variables: [
                ['L_{max}', 'najdłuższa droga spływu od punktu zlewni najdalszego hydraulicznie do ujścia', 'm'],
                S,
                ['I_{śr}', 'średni spadek terenu zlewni (nie spadek drogi spływu)', '%'],
            ],
            unit: 'min',
            reading: 'Dłuższa droga spływu wydłuża $T_c$, a wyższy CN (gładsza, mniej retencyjna powierzchnia) i większy spadek terenu go skracają. Wg NEH 630 równania nie stosuje się dla CN poniżej 50 i powyżej 95.',
            summary: 'Równanie opóźnienia NRCS: CN 50–95; dane z 24 zlewni 0,005–24 km² (większość < 8 km²).',
            sources: 'Mockus 1961 (za NEH 630-15); USDA-NRCS 2010 (NEH 630-15); Fang i in. 2005',
            guide: 'o-hydro-tc-method-nrcs',
        },
        'hydro-tc-method:kirpich': {
            title: 'Kirpich (1940)',
            definition: 'Wzór empiryczny dla małych zlewni rolniczych z wyraźnymi korytami; opisuje głównie czas przepływu korytem. Długość i spadek mierzy się wzdłuż drogi wody od ujścia do punktu zlewni najdalszego hydraulicznie.',
            formula: f`T_c = 3,976 · L_{max}^{0,77} · I_{dr}^{-0,385}`,
            variables: [
                L_MAX,
                ['I_{dr}', 'spadek najdłuższej drogi spływu: wysokość jej początku nad ujściem podzielona przez jej długość', 'm/m'],
            ],
            unit: 'min',
            reading: 'Czas koncentracji zależy tylko od długości i spadku drogi wody – nie od CN ani pokrycia terenu. Wg autora wzór stosuje się do ok. 0,8 km² (200 akrów).',
            summary: 'Małe zlewnie rolnicze z wyraźnym korytem (dane: 6 zlewni w Tennessee, 0,005–0,45 km², drogi spływu 0,11–1,2 km, spadki 2,5–10 %).',
            sources: 'Kirpich 1940 (za Fang i in. 2005 i Roussel i in. 2005); Mota i Kobiyama 2015; USDA-NRCS 2010 (NEH 630-15)',
            guide: 'o-hydro-tc-method-kirpich',
        },
        'hydro-tc-method:giandotti': {
            title: 'Giandotti (1934)',
            definition: 'Wzór skalibrowany na dużych zlewniach włoskich; uwzględnia powierzchnię, długość cieku głównego i wyniesienie średniej wysokości zlewni nad ujście.',
            formula: f`T_c = 60 · \frac{4 \sqrt{A} + 1,5 L_g}{0,8 \sqrt{H_{śr} - H_{min}}}`,
            variables: [A, L_G, H_MEAN, H_MIN],
            unit: 'min',
            reading: '$T_c$ rośnie z powierzchnią i długością cieku, maleje ze wzrostem deniwelacji $H_{śr} - H_{min}$. Kalibracja objęła zlewnie 170–70 000 km², a hydrogram liczy się do 250 km², więc większość zlewni leży poniżej zakresu kalibracji.',
            summary: 'Duże zlewnie włoskie (kalibracja: 12 zlewni, 170–70 000 km²); mniejsze zlewnie leżą poza zakresem kalibracji.',
            sources: 'Giandotti 1934 (za Grimaldi i in. 2012)',
            guide: 'o-hydro-tc-method-giandotti',
        },
        'hydro-tc-method:faa': {
            title: 'FAA',
            definition: 'Wzór Federal Aviation Administration (FAA 1970, rys. 7) do projektowania odwodnienia lotnisk: czas spływu po powierzchni od najdalszego punktu do wpustu („inlet time”).',
            formula: f`T_c = 22,213 · (1,1 - C) \frac{L_{sp}^{0,5}}{I_{sp}^{1/3}}`,
            variables: [
                ['C', 'współczynnik spływu z tab. I FAA (pole „C (spływ)”)', '–'],
                L_SP,
                ['I_{sp}', 'spadek odcinka spływu powierzchniowego', 'm/m'],
            ],
            unit: 'min',
            reading: 'Liczy tylko czas spływu po powierzchni na długości $L_{sp}$ – przepływ korytem nie jest uwzględniany. Większy $C$ (powierzchnia szczelniejsza) i większy spadek skracają $T_c$.',
            summary: 'Spływ powierzchniowy do wpustu (lotniska, tereny zurbanizowane); nomogram FAA: L do 0,24 km, spadek 0,5–2,5 %.',
            sources: 'FAA 1970; Fang i in. 2005',
            guide: 'o-hydro-tc-method-faa',
        },
        'hydro-tc-method:kerby': {
            title: 'Kerby (1959)',
            definition: 'Wzór dla spływu po powierzchni stoku w bardzo małych, płaskich zlewniach.',
            formula: f`T_c = 36,37 · (L_{sp} N)^{0,467} I_{sp}^{-0,2335}`,
            variables: [
                L_SP,
                ['N', 'współczynnik oporu z tabeli Kerby’ego (pole „N (opór)”)', '–'],
                ['I_{sp}', 'spadek odcinka spływu powierzchniowego; poniżej 0,002 zwiększany o 0,0005', 'm/m'],
            ],
            unit: 'min',
            reading: 'Opisuje tylko spływ po stoku: $T_c$ rośnie z długością i szorstkością $N$, maleje ze spadkiem; w małych zlewniach ten spływ może dominować w czasie koncentracji.',
            summary: 'Spływ po stoku w bardzo małych, płaskich zlewniach (dane: < 0,04 km², spadek < 1 %, L do 0,366 km).',
            sources: 'Kerby 1959 (za Roussel i in. 2005); Fang i in. 2005; Cleveland i in. 2012 (TxDOT 0-6382-P1)',
            guide: 'o-hydro-tc-method-kerby',
        },
        'hydro-tc-method:kerby_kirpich': {
            title: 'Kerby-Kirpich',
            definition: 'Czas spływu po stoku (Kerby) plus czas przepływu korytem (Kirpich); koryto to najdłuższa droga spływu bez odcinka spływu po stoku, ze spadkiem liczonym na całej tej drodze.',
            formula: [
                'T_c = t_{sp} + t_k',
                f`t_{sp} = 36,37 · (L_{sp} N)^{0,467} I_{sp}^{-0,2335}`,
                f`t_k = 3,976 · (L_{max} - L_{sp})^{0,77} I_{dr}^{-0,385}`,
            ],
            variables: [
                L_SP,
                ['N', 'współczynnik oporu (pole „N (opór)”)', '–'],
                ['I_{sp}', 'spadek odcinka spływu powierzchniowego', 'm/m'],
                L_MAX,
                ['I_{dr}', 'spadek najdłuższej drogi spływu od punktu zlewni najdalszego hydraulicznie do ujścia', 'm/m'],
            ],
            unit: 'min',
            reading: 'Rozdziela wolny spływ po stoku i szybszy przepływ korytem – kilometr spływu po stoku trwa zwykle znacznie dłużej niż kilometr w korycie. Dla 92 zlewni w Teksasie dawała $T_c$ zgodne z czasami do szczytu obserwowanych wezbrań.',
            summary: 'Spływ po stoku (Kerby) + koryto (Kirpich); weryfikacja: 92 zlewnie w Teksasie, 0,65–388 km².',
            sources: 'Roussel i in. 2005; TxDOT 2019; Cleveland i in. 2012 (TxDOT 0-6382-P1); USDA-SCS 1986 (TR-55)',
            guide: 'o-hydro-tc-method-kerby_kirpich',
        },
    };
})();
