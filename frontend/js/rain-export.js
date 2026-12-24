/**
 * Hydrograf export of the rainfall of a hydrograph (Hietogram section).
 *
 * "Hietogram CSV" and "Hietogram JSON" download the steps of the hietogram the
 * hydrograph used (depth, effective rainfall, cumulative depth); the JSON adds the
 * scenario and the PMAXTP grid points of the depth. "Punkty PMAXTP (GeoJSON)"
 * downloads those points (WGS84, RFC 7946) with their depths and weights: the
 * Thiessen polygon areas of a watershed mean with its boundary, or the distances
 * of the interpolation at a point with that point. A custom series has no points.
 * With the user's areal reduction factor the depths are the reduced ones; the JSON
 * and GeoJSON give the factor and the unreduced depth, and every file name ends in
 * "_arf<factor>". The lines of the rainfall's provider that the response carries
 * (attribution.js: PMAXTP, or an own series copied from it) go into every file: the
 * trailing CSV columns `attribution` and `terms_notice`, the JSON fields and the
 * GeoJSON foreign members of the same names; without lines nothing is added.
 */
(function () {
    'use strict';

    window.Hydrograf = window.Hydrograf || {};

    var _current = null; // { result, context } of the hietogram shown
    var els = {};

    /**
     * The qualifiers of a file name of a hydrograph `result` (Nogat DEV-19.21): "1h, p = 10%"
     * is "1h_p10", the user's depth of 50 mm in 60 min "60min_50mm", with a factor
     * "1h_p10_arf0.9" (a decimal point, a comma is not allowed); a custom series "custom". The PNGs of the hietogram and the hydrograph share them.
     */
    function fileStem(result, duration) {
        var p = result.precipitation;
        if (p.source === 'custom') return 'custom';
        var stem = p.source === 'depth'
            ? String(p.duration_min) + 'min_' + String(p.design_depth_mm) + 'mm'
            : duration + '_p' + String(p.probability_percent);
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
        save('hydrograf_hyetograph_' + fileStem(_current.result, _current.context.duration) + '.csv', text, 'text/csv');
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
                duration: p.source === 'pmaxtp' ? c.duration : null,
                duration_min: p.duration_min,
                probability_percent: p.probability_percent,
                // total_mm and the steps are the depth used: the depth × the factor
                total_mm: p.total_mm,
                pmaxtp_depth_mm: p.pmaxtp_depth_mm != null ? p.pmaxtp_depth_mm : null,
                design_depth_mm: p.design_depth_mm != null ? p.design_depth_mm : null,
                areal_reduction_factor: p.areal_reduction_factor != null ? p.areal_reduction_factor : null,
                timestep_min: p.timestep_min,
                hyetograph_type: c.hyetograph,
                hyetograph_alpha: c.hyetograph === 'beta' ? c.alpha : null,
                hyetograph_beta: c.hyetograph === 'beta' ? c.beta : null,
                interpolation: p.interpolation || null,
            },
            steps: steps(p),
            pmaxtp_points: p.pmaxtp_points || [],
        });
        save('hydrograf_hyetograph_' + fileStem(_current.result, c.duration) + '.json', JSON.stringify(doc, null, 2) + '\n', 'application/json');
    }

    function geojson() {
        var p = _current.result.precipitation;
        var c = _current.context;
        var features = (p.pmaxtp_points || []).map(function (pt) {
            return {
                type: 'Feature',
                geometry: { type: 'Point', coordinates: [pt.longitude, pt.latitude] },
                properties: {
                    role: 'pmaxtp_grid_point',
                    precipitation_mm: pt.precipitation_mm,
                    weight: pt.weight,
                    area_km2: pt.area_km2,
                    distance_m: pt.distance_m,
                    easting_m_epsg2180: pt.easting_m,
                    northing_m_epsg2180: pt.northing_m,
                },
            };
        });
        if (p.interpolation === 'thiessen' && c.boundary && c.boundary.geometry) {
            features.push({ type: 'Feature', geometry: c.boundary.geometry, properties: { role: 'watershed' } });
        } else if (p.interpolation === 'idw') {
            features.push({
                type: 'Feature',
                geometry: { type: 'Point', coordinates: [c.point.longitude, c.point.latitude] },
                properties: { role: 'interpolation_point' },
            });
        }
        // Foreign members (RFC 7946, 6.1): the provider's lines and the scenario of the depths
        var doc = Object.assign({ type: 'FeatureCollection' }, Hydrograf.attribution.fields(_current.result), {
            rainfall: {
                duration: c.duration,
                probability_percent: p.probability_percent,
                total_mm: p.total_mm,
                pmaxtp_depth_mm: p.pmaxtp_depth_mm,
                areal_reduction_factor: p.areal_reduction_factor,
                interpolation: p.interpolation,
            },
            features: features,
        });
        save('hydrograf_pmaxtp-points_' + fileStem(_current.result, c.duration) + '.geojson', JSON.stringify(doc) + '\n', 'application/geo+json');
    }

    /** A new hietogram of a hydrograph response; context: duration, hyetograph, alpha, beta, point, boundary. */
    function show(result, context) {
        _current = { result: result, context: context };
        els.box.classList.remove('d-none');
        var points = (result.precipitation.pmaxtp_points || []).length;
        els.geojson.classList.toggle('d-none', !points);
    }

    /** No hietogram: the export is hidden. */
    function clear() {
        _current = null;
        if (els.box) els.box.classList.add('d-none');
    }

    function init() {
        els = {
            box: document.getElementById('rain-export'),
            geojson: document.getElementById('rain-export-geojson'),
        };
        if (!els.box) return;
        document.getElementById('rain-export-csv').addEventListener('click', function () { if (_current) csv(); });
        document.getElementById('rain-export-json').addEventListener('click', function () { if (_current) json(); });
        els.geojson.addEventListener('click', function () { if (_current) geojson(); });
    }

    window.Hydrograf.rainExport = {
        init: init,
        show: show,
        clear: clear,
        stem: fileStem,
    };
})();
