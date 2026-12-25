/**
 * Hydrograf export of the rainfall of a hydrograph (Hietogram section).
 *
 * "Hietogram CSV" and "Hietogram JSON" download the steps of the hietogram the
 * hydrograph used (depth, effective rainfall, cumulative depth); the JSON adds the
 * scenario: the user's design depth and its duration with the storm's shape, or the
 * own series. With the user's areal reduction factor the depths are the reduced
 * ones; the JSON gives the factor and the depth before it, and every file name ends
 * in "_arf<factor>". The provider lines the response carries (attribution.js: those
 * of the watershed's data and of an own series' file) go into every file: the
 * trailing CSV columns `attribution` and `terms_notice` and the JSON fields of the
 * same names; without lines nothing is added.
 */
(function () {
    'use strict';

    window.Hydrograf = window.Hydrograf || {};

    var _current = null; // { result, context } of the hietogram shown
    var els = {};

    /**
     * The qualifiers of a file name of a hydrograph `result` (Nogat DEV-19.21): a design
     * depth of 50 mm in 60 min is "60min_50mm", with a factor "60min_50mm_arf0.9" (a
     * decimal point, a comma is not allowed); a custom series "custom". The PNGs of the
     * hietogram and the hydrograph share them.
     */
    function fileStem(result) {
        var p = result.precipitation;
        if (p.source === 'custom') return 'custom';
        var stem = String(p.duration_min) + 'min_' + String(p.design_depth_mm) + 'mm';
        if (p.areal_reduction_factor != null) stem += '_arf' + String(p.areal_reduction_factor);
        return stem;
    }

    function round(x, digits) {
        var f = Math.pow(10, digits);
        return Math.round(x * f) / f;
    }

    /** The steps of the hietogram: times_min are the ends of the steps. */
    function steps(p) {
        var cumulative = 0;
        return p.times_min.map(function (end, i) {
            var depth = p.intensities_mm[i];
            cumulative += depth;
            return {
                step: i + 1,
                start_min: round(end - p.timestep_min, 3),
                end_min: end,
                precipitation_mm: depth,
                effective_mm: p.effective_mm[i] != null ? p.effective_mm[i] : null,
                cumulative_mm: round(cumulative, 3),
            };
        });
    }

    function save(name, text, type) {
        Hydrograf.api.saveFile(name, new Blob([text], { type: type }));
    }

    function csv() {
        var header = ['krok', 'czas_od_min', 'czas_do_min', 'opad_mm', 'opad_efektywny_mm', 'opad_narastajacy_mm'];
        var rows = steps(_current.result.precipitation).map(function (s) {
            return [s.step, s.start_min, s.end_min, s.precipitation_mm,
                s.effective_mm == null ? '' : s.effective_mm, s.cumulative_mm];
        });
        var table = Hydrograf.attribution.csvTable(header, rows, _current.result);
        var text = table.map(function (row) { return row.join(','); }).join('\r\n') + '\r\n';
        save('hydrograf_hyetograph_' + fileStem(_current.result) + '.csv', text, 'text/csv');
    }

    function json() {
        var p = _current.result.precipitation;
        var c = _current.context;
        var doc = Object.assign({
            created_at: new Date().toISOString(),
            producer: 'Hydrograf',
        }, Hydrograf.attribution.fields(_current.result), {
            point: c.point,
            rainfall: {
                source: p.source,
                duration_min: p.duration_min,
                // total_mm and the steps are the depth used: design_depth_mm × the factor
                total_mm: p.total_mm,
                design_depth_mm: p.design_depth_mm != null ? p.design_depth_mm : null,
                areal_reduction_factor: p.areal_reduction_factor != null ? p.areal_reduction_factor : null,
                timestep_min: p.timestep_min,
                hyetograph_type: c.hyetograph,
                hyetograph_alpha: c.hyetograph === 'beta' ? c.alpha : null,
                hyetograph_beta: c.hyetograph === 'beta' ? c.beta : null,
            },
            steps: steps(p),
        });
        save('hydrograf_hyetograph_' + fileStem(_current.result) + '.json', JSON.stringify(doc, null, 2) + '\n', 'application/json');
    }

    /** A new hietogram of a hydrograph response; context: hyetograph, alpha, beta, point. */
    function show(result, context) {
        _current = { result: result, context: context };
        els.box.classList.remove('d-none');
    }

    /** No hietogram: the export is hidden. */
    function clear() {
        _current = null;
        if (els.box) els.box.classList.add('d-none');
    }

    function init() {
        els = { box: document.getElementById('rain-export') };
        if (!els.box) return;
        document.getElementById('rain-export-csv').addEventListener('click', function () { if (_current) csv(); });
        document.getElementById('rain-export-json').addEventListener('click', function () { if (_current) json(); });
    }

    window.Hydrograf.rainExport = {
        init: init,
        show: show,
        clear: clear,
        stem: fileStem,
    };
})();
