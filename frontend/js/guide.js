/**
 * The guide's former anchors (Nogat DEV-2.6, ECO-101; ADR-093).
 *
 * Hydrograf 0.8.1 gave the guide's Polish anchors English ids. An address with a
 * former anchor (a published link, a bookmark, or /instrukcja/#…, which nginx answers
 * with 308 to /guide/, the browser keeping the fragment) still opens the part it
 * opened: the anchor is rewritten to the current id with history.replaceState, which
 * adds no entry to the history, and the part is scrolled into view. An alias is
 * permanent: never written, never linked, never removed; the page's own links and the
 * app's (i) name the current ids (tests/contract/test_guide_anchors.py). The anchors of
 * a withdrawn part open the part that held it: the SFINCS result's open „Warstwy”.
 */
(function () {
    'use strict';

    // Former anchor -> the id of the page, one alias a line (ADR-093)
    var ALIASES = {
        'tresc': 'content',
        'spis': 'toc',
        'na-start': 'getting-started',
        'na-start-title': 'getting-started-title',
        'czym-jest': 'what-it-is',
        'czego-oczekiwac': 'what-to-expect',
        'zastosowania': 'uses',
        'pytania': 'questions',
        'kto': 'who',
        'jak-zaczac': 'how-to-start',
        'trzy-kroki': 'three-steps',
        'slowniczek': 'glossary',
        'zanim-zaczniesz': 'before-you-start',
        'ekran': 'screen',
        'tryby': 'modes',
        'warstwy': 'layers',
        'podklady': 'basemaps',
        'linie-splywu': 'flow-lines',
        'wyznaczanie': 'delineation',
        'wynik': 'result',
        'parametry': 'parameters',
        'rzezba': 'relief',
        'objasnienia': 'explanations',
        'hietogram': 'hyetograph',
        'wlasna-seria': 'custom-series',
        'krok-opad': 'step-rainfall',
        'hydrogram': 'hydrograph',
        'krok-amc': 'step-amc',
        'zaawansowany': 'advanced',
        'przekazanie': 'handoff',
        'siec': 'network',
        'siec-wynik': 'network-result',
        'krok-sfincs': 'layers',
        'hydrogram-sfincs': 'layers',
        'sfincs': 'layers',
        'step-sfincs': 'layers',
        'hydrograph-sfincs': 'layers',
        'profil': 'profile',
        'telefon': 'phone',
        'uwagi': 'feedback',
        'problemy': 'troubleshooting',
        'objasnienia-wielkosci': 'quantities-explained',
        'objasnienia-wielkosci-title': 'quantities-explained-title',
        'o-parametry': 'o-parameters',
        'o-ksztalt': 'o-shape',
        'o-rzezba': 'o-relief',
        'o-siec-rzeczna': 'o-river-network',
        'o-siec-zlewni': 'o-catchment-network',
        'o-opad': 'o-rainfall',
        'o-hydro-hietogram-type': 'o-hydro-hyetograph-type',
        'o-pmaxtp_interpolation': 'o-design-depth',
        'o-hydrogram': 'o-hydrograph',
        'o-modele-hj': 'o-uh-models',
        'o-metody-tc': 'o-tc-methods',
    };

    /** Rewrite a former anchor of the address to its id and show that part. */
    function follow() {
        var anchor;
        try {
            anchor = decodeURIComponent(location.hash.slice(1));
        } catch (e) {
            return;
        }
        if (!Object.prototype.hasOwnProperty.call(ALIASES, anchor)) return;
        var id = ALIASES[anchor];
        history.replaceState(history.state, '', '#' + id);
        var part = document.getElementById(id);
        if (part) part.scrollIntoView();
    }

    follow();
    window.addEventListener('hashchange', follow);
})();
