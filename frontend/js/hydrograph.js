/**
 * Hydrograf Hydrograph module.
 *
 * The design storm is PMAXTP's for a duration and a probability, or the depth P the
 * user types for the duration ("Źródło opadu", custom-rain.js); the hint under the
 * field says where a depth may come from.
 * Hietogram form (precipitation), hydrograph form (UH model),
 * charts, water balance table. Auto-regenerates on parameter change.
 * The number fields are checked against the limits of the API before a
 * request; an invalid field (or a server error at it) shows its message under
 * it, and the result of an earlier calculation is hidden until it is fixed.
 * The hydrograph is a job of the API (`hydrograph generate`): a newer request
 * and another or no watershed (cancel, js/app.js) cancel the job on its way.
 * The lines of the rainfall's provider that a result carries (PMAXTP) go to the
 * view's strip while the result is shown (attribution.js), and Hydrolog's
 * warnings about it (`notices`) stand under the section Hydrogram.
 */
(function () {
    'use strict';

    window.Hydrograf = window.Hydrograf || {};

    var _debounceTimer = null;
    var _DEBOUNCE_MS = 300;
    var _requestId = 0;
    var _source = 'pmaxtp';     // the rainfall the form shows (custom-rain.js)
    var _run = null;    // AbortController of the job of the latest request on its way

    // ── Number fields ──────────────────────────────────────────────────

    // The limits of the API (HydrographRequest): gt is an exclusive lower
    // bound, min and max are inclusive. `key` is the request field, which is
    // also the JSON Pointer /body/options/<key> of a server validation error (the
    // options of the job); `part` is the element whose choice (hydrographParts)
    // puts the field in use.
    var NUMBER_FIELDS = [
        // The design depth: the user's, no default; the API refuses a depth above the
        // world's greatest observed rainfalls for the duration with its own message
        { id: 'hydro-depth', key: 'precipitation_mm', label: 'Opad projektowy P', section: 'Hietogram', part: 'depth', gt: 0 },
        { id: 'hydro-alpha', key: 'hyetograph_alpha', label: '\u03b1', section: 'Hietogram', part: 'beta-params', gt: 0, max: 20 },
        { id: 'hydro-beta', key: 'hyetograph_beta', label: '\u03b2', section: 'Hietogram', part: 'beta-params', gt: 0, max: 20 },
        { id: 'hydro-arf', key: 'areal_reduction_factor', label: 'Wsp. redukcji obszarowej', section: 'Hietogram', part: 'design', gt: 0, max: 1, optional: true },
        // FAA's C and Kerby's N: the user's choice from the source's table, no default
        { id: 'hydro-tc-runoff-coeff', key: 'tc_runoff_coeff', label: 'C (sp\u0142yw)', section: 'Hydrogram', part: 'tc-runoff-coeff-col', gt: 0, max: 1 },
        { id: 'hydro-tc-retardance', key: 'tc_retardance', label: 'N (op\u00f3r)', section: 'Hydrogram', part: 'tc-retardance-col', min: 0.02, max: 0.8 },
        { id: 'hydro-snyder-ct', key: 'snyder_ct', label: 'Ct', section: 'Hydrogram', part: 'snyder-ct-col', gt: 0 },
        { id: 'hydro-snyder-cp', key: 'snyder_cp', label: 'Cp', section: 'Hydrogram', part: 'snyder-cp-col', gt: 0, max: 1 },
    ];
    var FIELD_BY_KEY = {};
    NUMBER_FIELDS.forEach(function (field) { FIELD_BY_KEY[field.key] = field; });

    /** A number as Polish text shows it: 0.8 -> "0,8". */
    function plNumber(n) {
        return String(n).replace('.', ',');
    }

    /** Choices of the forms that decide which fields a request uses. */
    function choices() {
        var model = document.getElementById('hydro-uh-model').value;
        return {
            hyetograph: document.getElementById('hydro-hyetograph-type').value,
            model: model,
            estimation: document.getElementById('hydro-nash-estimation').value,
            // Tc shapes the SCS unit hydrograph alone: Snyder computes its own
            // lag from L and Lc, and the estimations of Nash do not use it
            needsTc: model === 'scs',
            tc: document.getElementById('hydro-tc-method').value,
        };
    }

    /** The parts of the Hydrogram form the choices use, by element id. */
    function hydrographParts(c) {
        var kerby = c.tc === 'kerby' || c.tc === 'kerby_kirpich';
        return {
            'nash-params': c.model === 'nash',
            // Snyder keeps the method in view, disabled (updateHydrographFields)
            'tc-method-params': c.model !== 'nash',
            'tc-runoff-coeff-col': c.needsTc && c.tc === 'faa',
            'tc-retardance-col': c.needsTc && kerby,
            'snyder-ct-col': c.model === 'snyder',
            'snyder-cp-col': c.model === 'snyder',
        };
    }

    /** Whether the request sends the field: α and β only with a Beta design storm. */
    function inUse(field, c, customRain) {
        if (field.part === 'beta-params') return !customRain && c.hyetograph === 'beta';
        if (field.part === 'depth') return _source === 'design';
        // The user's own areal reduction of the design depth; empty = none
        if (field.part === 'design') return !customRain;
        return hydrographParts(c)[field.part];
    }

    /**
     * Check a field the request uses against the API limits:
     * { value, error }; value is null for an empty optional field.
     */
    function checkNumber(field) {
        var input = document.getElementById(field.id);
        var raw = input.value.trim();
        if (raw === '') {
            // type=number reports '' for text it cannot parse as well
            if (input.validity && input.validity.badInput) return { value: null, error: 'Podaj liczb\u0119.' };
            if (field.optional) return { value: null, error: '' };
            return { value: null, error: 'Podaj warto\u015b\u0107.' };
        }
        var v = Number(raw.replace(',', '.'));
        var error = '';
        if (!isFinite(v)) error = 'Podaj liczb\u0119.';
        else if (field.gt !== undefined && !(v > field.gt)) error = 'Warto\u015b\u0107 musi by\u0107 wi\u0119ksza od ' + plNumber(field.gt) + '.';
        else if (field.min !== undefined && v < field.min) error = 'Warto\u015b\u0107 nie mo\u017ce by\u0107 mniejsza ni\u017c ' + plNumber(field.min) + '.';
        else if (field.max !== undefined && v > field.max) error = 'Warto\u015b\u0107 nie mo\u017ce by\u0107 wi\u0119ksza ni\u017c ' + plNumber(field.max) + '.';
        return { value: error ? null : v, error: error };
    }

    /** Show the message of a field under it, or clear it (''). */
    function setFieldError(field, message) {
        var input = document.getElementById(field.id);
        var wrap = input.closest('.field');
        var err = document.getElementById(field.id + '-err');
        if (!err && message) {
            err = document.createElement('div');
            err.id = field.id + '-err';
            err.className = 'field-err';
            wrap.appendChild(err);
            // Before the field's own description (the hint under the design depth)
            var described = input.getAttribute('aria-describedby');
            input.setAttribute('aria-describedby', described ? err.id + ' ' + described : err.id);
        }
        wrap.classList.toggle('is-invalid', !!message);
        input.setAttribute('aria-invalid', message ? 'true' : 'false');
        if (err) {
            err.textContent = message;
            err.classList.toggle('d-none', !message);
        }
    }

    /**
     * Read the fields the request uses and mark each one; the fields out of
     * use lose their marks. Returns { values: { key: number|null }, invalid }.
     */
    function readNumberFields(c, customRain) {
        var values = {};
        var invalid = [];
        NUMBER_FIELDS.forEach(function (field) {
            var used = inUse(field, c, customRain);
            var checked = used ? checkNumber(field) : { value: null, error: '' };
            setFieldError(field, checked.error);
            if (checked.error) invalid.push(field);
            else if (used) values[field.key] = checked.value;
        });
        return { values: values, invalid: invalid };
    }

    function fieldName(field) {
        return field.label + ' (' + field.section + ')';
    }

    // ── Errors and stale results ───────────────────────────────────────

    /** Messages of the calculation in the Hietogram and Hydrogram sections; '' hides one. */
    function showCalcErrors(hyetograph, hydrograph) {
        [['hyetograph-error', hyetograph], ['hydro-error', hydrograph]].forEach(function (pair) {
            var el = document.getElementById(pair[0]);
            el.querySelector('.calc-error-text').textContent = pair[1];
            el.classList.toggle('d-none', !pair[1]);
        });
    }

    /** Why no calculation runs: the invalid fields by name, '' for none. */
    function blockedMessage(names) {
        if (!names.length) return '';
        return 'Popraw zaznaczone pola: ' + names.join(', ') +
            '. Do tego czasu hietogram i hydrogram nie s\u0105 przeliczane.';
    }

    /**
     * The provider lines of the result shown to the view's strip, while the
     * Hietogram or Hydrogram section is laid out; null takes them away.
     */
    function showProviderLines(result) {
        Hydrograf.attribution.show('hydrograph', result,
            [document.getElementById('acc-hyetograph'), document.getElementById('acc-hydrograph')]);
    }

    var NOTICE_ICONS = {
        warning: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2l6.5 11.5h-13z"/>' +
            '<path d="M8 6.5v3M8 11.5v.01"/></svg>',
        info: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5"/>' +
            '<path d="M8 7.5v4M8 5v.01"/></svg>',
    };

    /**
     * Hydrolog's warnings about the hydrograph shown, under the section
     * Hydrogram: the `notices` of the answer, worded in Polish by the API
     * (e.g. a catchment outside the typical range of the unit hydrograph);
     * [] takes them away.
     */
    function showNotices(notices) {
        var box = document.getElementById('hydrograph-notices');
        if (!box) return;
        box.textContent = '';
        notices.forEach(function (notice) {
            var warning = notice.level === 'warning';
            var p = document.createElement('p');
            p.className = warning ? 'notice warn' : 'notice';
            p.innerHTML = warning ? NOTICE_ICONS.warning : NOTICE_ICONS.info;
            var text = document.createElement('span');
            text.textContent = notice.message;
            p.appendChild(text);
            box.appendChild(p);
        });
        box.classList.toggle('d-none', !notices.length);
    }

    /** Hide the result of an earlier calculation: it no longer matches the form. */
    function hideResults() {
        document.getElementById('hyetograph-results').classList.add('d-none');
        document.getElementById('hydrograph-results').classList.add('d-none');
        document.getElementById('hydrograph-info').textContent = '';
        showNotices([]);
        showProviderLines(null);
        if (Hydrograf.rainExport) Hydrograf.rainExport.clear();
        // The hand-off to Hydrolog keeps the watershed without the hidden result
        if (Hydrograf.handoff) Hydrograf.handoff.showHydrograph(Hydrograf.app.getCurrentWatershed(), null);
    }

    /**
     * Place the invalid values of a server validation error at their fields;
     * return the message for the sections.
     */
    function serverErrorMessage(err) {
        var problem = err && err.problem;
        var errors = problem && Array.isArray(problem.errors) ? problem.errors : [];
        if (!errors.length) return err.message;
        var fields = [];
        var other = [];
        errors.forEach(function (e) {
            var field = FIELD_BY_KEY[String(e.pointer || '').replace(/^\/body\/options\//, '')];
            if (field) {
                setFieldError(field, e.message);
                fields.push(fieldName(field));
            } else {
                other.push(e.message);
            }
        });
        return (fields.length ? 'Popraw zaznaczone pola: ' + fields.join(', ') + '. ' : '') + other.join(' ');
    }

    // ── Scenarios ──────────────────────────────────────────────────────

    async function initScenarioForm() {
        try {
            var scenarios = (await Hydrograf.api.getScenarios()).result;

            var durSelect = document.getElementById('hydro-duration');
            var probSelect = document.getElementById('hydro-probability');

            durSelect.innerHTML = '';
            scenarios.durations.forEach(function (d) {
                var opt = document.createElement('option');
                opt.value = d;
                opt.textContent = d;
                durSelect.appendChild(opt);
            });
            durSelect.value = '24h';

            probSelect.innerHTML = '';
            scenarios.probabilities.forEach(function (p) {
                var opt = document.createElement('option');
                opt.value = String(p);
                opt.textContent = p + '%';
                probSelect.appendChild(opt);
            });
            probSelect.value = '1';

            if (Hydrograf.customRain) {
                Hydrograf.customRain.setMaxSteps(scenarios.custom_precipitation_max_steps);
            }
            if (Hydrograf.advanced) {
                Hydrograf.advanced.setAreaLimit(scenarios.area_limit_km2);
            }
        } catch (err) {
            console.warn('Failed to load scenarios:', err.message);
        }
    }

    /**
     * Fill the hint under the design depth from Hydrograf.depthSource
     * (js/info-texts.js): each target's name is a link in a new tab where the
     * entry gives an address (for a GUI target: when the deployment's GUI
     * table names it and a point is clicked), otherwise plain text.
     */
    function updateDepthHint(click) {
        var hint = document.getElementById('hydro-depth-hint');
        var source = Hydrograf.depthSource;
        if (!hint || !source) return;
        hint.textContent = '';
        // split() with a group alternates text and the keys of the {key} marks
        source.pl.split(/\{(\w+)\}/).forEach(function (part, i) {
            if (i % 2 === 0) {
                hint.appendChild(document.createTextNode(part));
                return;
            }
            var target = source.links[part];
            var base = target.gui && Hydrograf.nogat ? Hydrograf.nogat.address(target.gui) : null;
            var href = target.link(base, click);
            if (!href) {
                hint.appendChild(document.createTextNode(target.name));
                return;
            }
            var link = document.createElement('a');
            link.href = href;
            link.target = '_blank';
            link.rel = 'noopener';
            link.textContent = target.name;
            hint.appendChild(link);
        });
    }

    /** Minutes of a duration of the form: "45min" -> 45, "1.5h" -> 90. */
    function minutesOf(duration) {
        return parseFloat(duration) * (/h$/.test(duration) ? 60 : 1);
    }

    /**
     * Show the fields of the rainfall chosen: the user's depth with its hint, or
     * PMAXTP's probability. Euler II needs a depth for every duration, which one
     * depth does not give.
     */
    function setRainSource(source) {
        _source = source;
        var form = document.getElementById('design-form');
        form.querySelectorAll('.design-depth').forEach(function (el) {
            el.classList.toggle('d-none', source !== 'design');
        });
        form.querySelectorAll('.design-pmaxtp').forEach(function (el) {
            el.classList.toggle('d-none', source === 'design');
        });
        var type = document.getElementById('hydro-hyetograph-type');
        type.querySelector('option[value="euler_ii"]').disabled = source === 'design';
        if (source === 'design' && type.value === 'euler_ii') {
            type.value = 'beta';
            updateHyetographVisibility();
        }
    }

    // ── Auto-regeneration ──────────────────────────────────────────────

    function scheduleRegenerate() {
        if (_debounceTimer) clearTimeout(_debounceTimer);
        _debounceTimer = setTimeout(generateHydrograph, _DEBOUNCE_MS);
    }

    /** Cancel the job of the latest request, if it is on its way. */
    function abortRun() {
        if (_run) {
            _run.abort();
            _run = null;
        }
    }

    /**
     * Drop the hydrograph due or on its way: the watershed it is for was replaced or
     * cleared. Its job is cancelled, so that it no longer counts against the two jobs
     * a client may run, and a late answer is ignored.
     */
    function cancel() {
        if (_debounceTimer) {
            clearTimeout(_debounceTimer);
            _debounceTimer = null;
        }
        _requestId++;
        abortRun();
    }

    async function generateHydrograph() {
        var data = Hydrograf.app.getCurrentWatershed();
        if (!data) return;
        if (!data.watershed.hydrograph_available) return;

        var click = Hydrograf.app.getClickCoords();
        // Advanced mode may replace the morphometry and an own rainfall series
        // the design storm; no request while a form is invalid, and the
        // earlier result is hidden because it no longer matches the form
        var morph = Hydrograf.advanced
            ? Hydrograf.advanced.requestMorphometry(data)
            : { valid: true, morphometry: data.watershed.morphometry || null, changed: [] };
        var rain = Hydrograf.customRain
            ? Hydrograf.customRain.request(data)
            : { active: false, valid: true, series: null };
        var c = choices();
        var fields = readNumberFields(c, rain.active);
        updateDepthHint(click);

        var myId = ++_requestId;
        // A newer request replaces the one on its way
        abortRun();
        var invalid = fields.invalid.map(fieldName);
        if (invalid.length || !rain.valid || !morph.valid) {
            hideResults();
            // The own series and the advanced mode name their errors in their own section
            showCalcErrors(
                blockedMessage(invalid.concat(morph.valid ? [] : [morph.blocked || 'tryb zaawansowany (Hydrogram)'])),
                blockedMessage(invalid.concat(rain.valid ? [] : ['w\u0142asna seria opadu (Hietogram)']))
            );
            return;
        }

        var duration = null;
        var probability = null;
        var values = fields.values;
        var run = new AbortController();
        _run = run;

        try {
            var opts = {
                morphometry: morph.morphometry,
                amc: document.getElementById('hydro-amc').value,
                uh_model: c.model,
            };
            if (morph.morphometry) {
                // Where the morphometry came from: the hand-off of the response names it
                opts.morphometry_origin = {
                    latitude: data.watershed.outlet.latitude,
                    longitude: data.watershed.outlet.longitude,
                    changed: morph.changed,
                };
                // The Thiessen weights of the PMAXTP grid: the depth is the watershed mean
                if (_source === 'pmaxtp') opts.pmaxtp_grid = data.watershed.pmaxtp_grid || null;
            }
            if (rain.active) {
                opts.custom_precipitation = rain.series;
            } else {
                duration = document.getElementById('hydro-duration').value;
                if (_source === 'design') {
                    opts.precipitation_mm = values.precipitation_mm;
                    opts.duration_min = minutesOf(duration);
                } else {
                    probability = parseFloat(document.getElementById('hydro-probability').value);
                }
                opts.hyetograph_type = c.hyetograph;
                if (c.hyetograph === 'beta') {
                    opts.hyetograph_alpha = values.hyetograph_alpha;
                    opts.hyetograph_beta = values.hyetograph_beta;
                }
                if (values.areal_reduction_factor != null) {
                    opts.areal_reduction_factor = values.areal_reduction_factor;
                }
            }
            if (c.needsTc) {
                opts.tc_method = c.tc;
                // FAA's C and Kerby's N, for the methods that read them
                ['tc_runoff_coeff', 'tc_retardance'].forEach(function (key) {
                    if (values[key] != null) opts[key] = values[key];
                });
            }
            if (c.model === 'nash') opts.nash_estimation = c.estimation;
            if (c.model === 'snyder') {
                opts.snyder_ct = values.snyder_ct;
                opts.snyder_cp = values.snyder_cp;
            }

            var answer = await Hydrograf.api.generateHydrograph(
                click.lat, click.lng, probability == null ? null : duration, probability, opts, run.signal
            );

            if (myId !== _requestId) return;
            var result = answer.result;

            showCalcErrors('', '');
            document.getElementById('hyetograph-results').classList.remove('d-none');
            document.getElementById('hydrograph-results').classList.remove('d-none');

            // Hietogram (bars per step) and hydrograph, each on its own time range; their
            // PNGs are named as the hietogram's files and carry the result's lines
            var precip = result.precipitation;
            var stem = Hydrograf.rainExport.stem(result, duration);
            if (Hydrograf.customRain) Hydrograf.customRain.noteResult(data, result);
            Hydrograf.charts.renderHyetographChart(
                'chart-hyetograph', precip.times_min,
                precip.intensities_mm, precip.effective_mm || [],
                {
                    step: precip.timestep_min,
                    origin: precip.source === 'custom'
                        ? 'w\u0142asna seria'
                        : precip.source === 'depth'
                        ? 'opad projektowy ' + plNumber(precip.design_depth_mm) + ' mm, ' + duration
                        : 'PMAXTP ' + duration + ', p = ' + precip.probability_percent + '%' +
                          (precip.interpolation === 'thiessen' ? ', \u015brednia w zlewni' : ', w punkcie'),
                    file: 'hydrograf_hyetograph_' + stem + '.png',
                    lines: result,
                }
            );
            Hydrograf.charts.renderHydrographChart(
                'chart-hydrograph', result.hydrograph.times_min,
                result.hydrograph.discharge_m3s,
                { file: 'hydrograf_hydrograph_' + stem + '.png', lines: result }
            );

            // Summary: Qmax | tp | V, each with its (i)
            var summary = document.getElementById('hydro-summary');
            summary.textContent = '';
            [
                ['Qmax', result.hydrograph.peak_discharge_m3s.toFixed(2) + ' m\u00b3/s', 'peak_discharge_m3s'],
                ['tp', result.hydrograph.time_to_peak_min.toFixed(0) + ' min', 'time_to_peak_min'],
                ['V', result.hydrograph.total_volume_m3.toFixed(0) + ' m\u00b3', 'total_volume_m3'],
            ].forEach(function (stat) {
                var item = document.createElement('span');
                item.className = 'hydro-stat';
                item.textContent = stat[0] + ': ' + stat[1];
                Hydrograf.info.attach(item, stat[2], stat[0]);
                summary.appendChild(item);
            });

            displayPrecipBalance(result.water_balance, result.metadata, precip);
            showProviderLines(result);
            if (Hydrograf.rainExport) {
                Hydrograf.rainExport.show(result, {
                    duration: duration,
                    hyetograph: rain.active ? null : c.hyetograph,
                    alpha: values.hyetograph_alpha,
                    beta: values.hyetograph_beta,
                    point: { latitude: click.lat, longitude: click.lng },
                    boundary: data.watershed.boundary_geojson || null,
                });
            }
            displayMetadata(result.metadata);
            // Under the sections, which hide with another watershed: only while the
            // watershed of the result is the current one
            showNotices(Hydrograf.app.getCurrentWatershed() === data ? answer.notices : []);
            if (Hydrograf.handoff) Hydrograf.handoff.showHydrograph(data, result.handoff);
        } catch (err) {
            if (myId !== _requestId) return;
            console.warn('Hydrograph error:', err.message);
            hideResults();
            var message = serverErrorMessage(err);
            showCalcErrors(message, message);
        } finally {
            if (_run === run) _run = null;
        }
    }

    // ── Water balance & metadata tables ────────────────────────────────

    /** How the PMAXTP depth came from the grid, for the balance table. */
    function interpolationText(precip) {
        var n = (precip.pmaxtp_points || []).length;
        if (precip.interpolation === 'thiessen') return '\u015brednia w zlewni, ' + n + ' pkt';
        return 'w punkcie (IDW), ' + n + ' pkt';
    }

    function displayPrecipBalance(wb, meta, precip) {
        var container = document.getElementById('hyetograph-balance');
        container.innerHTML = '';

        var table = document.createElement('table');
        table.className = 'balance-table';

        var rows = [
            ['Opad ca\u0142kowity', wb.total_precip_mm.toFixed(1) + ' mm', 'total_precip_mm'],
        ];
        if (precip.interpolation) {
            rows.push(['Opad PMAXTP', interpolationText(precip), 'pmaxtp_interpolation']);
        }
        if (precip.areal_reduction_factor != null) {
            rows.push(['Redukcja obszarowa', '\u00d7 ' + plNumber(precip.areal_reduction_factor) +
                ' (z ' + (precip.design_depth_mm != null ? precip.design_depth_mm : precip.pmaxtp_depth_mm).toFixed(1) + ' mm)', 'hydro-arf']);
        }
        rows = rows.concat([
            ['Opad efektywny', wb.total_effective_mm.toFixed(1) + ' mm', 'total_effective_mm'],
            ['Wsp. odp\u0142ywu', wb.runoff_coefficient.toFixed(3), 'runoff_coefficient'],
            ['CN u\u017cyty', wb.cn_used.toFixed(1) + (meta.amc ? ' (AMC ' + meta.amc + ')' : ''), 'cn_used'],
            ['Retencja S', wb.retention_mm.toFixed(1) + ' mm', 'retention_mm'],
            ['Straty pocz\u0105tkowe Ia', wb.initial_abstraction_mm.toFixed(1) + ' mm', 'initial_abstraction_mm'],
        ]);

        rows.forEach(function (row) {
            var tr = document.createElement('tr');
            var td1 = document.createElement('td');
            td1.textContent = row[0];
            Hydrograf.info.attach(td1, row[2]);
            var td2 = document.createElement('td');
            td2.textContent = row[1];
            tr.appendChild(td1);
            tr.appendChild(td2);
            table.appendChild(tr);
        });

        container.appendChild(table);
    }

    var TC_METHOD_LABELS = {
        'kirpich': 'Kirpich',
        'nrcs': 'NRCS',
        'giandotti': 'Giandotti',
        'faa': 'FAA',
        'kerby': 'Kerby',
        'kerby_kirpich': 'Kerby-Kirpich',
    };
    var UH_MODEL_LABELS = {
        'scs': 'SCS',
        'nash': 'Nash',
        'snyder': 'Snyder',
    };
    var NASH_EST_LABELS = {
        'from_lutz': 'Lutz',
        'from_urban_regression': 'Regresja urban.',
    };

    function displayMetadata(meta) {
        var container = document.getElementById('hydrograph-info');
        container.innerHTML = '';

        var table = document.createElement('table');
        table.className = 'balance-table';

        var uhLabel = UH_MODEL_LABELS[meta.uh_model] || meta.uh_model;
        if (meta.nash_estimation) {
            uhLabel += ' (' + (NASH_EST_LABELS[meta.nash_estimation] || meta.nash_estimation) + ')';
        }

        var rows = [];
        // Snyder's lag does not use the Tc the API reports beside it
        if (meta.tc_method != null && meta.uh_model !== 'snyder') {
            rows.push(['Metoda Tc', TC_METHOD_LABELS[meta.tc_method] || meta.tc_method, 'tc_method']);
        }
        if (meta.tc_min != null && meta.uh_model !== 'snyder') {
            rows.push(['Tc', meta.tc_min.toFixed(1) + ' min', 'tc_min']);
        }
        rows.push(['Hydrogram jedn.', uhLabel, 'uh_model']);

        if (meta.nash_n != null) {
            rows.push(['Nash N', meta.nash_n.toFixed(2), 'nash_n']);
            rows.push(['Nash K', meta.nash_k_min.toFixed(1) + ' min', 'nash_k_min']);
        }
        if (meta.nash_forest_pct != null) {
            rows.push(['Lasy W', meta.nash_forest_pct.toFixed(1) + '%', 'nash_forest_pct']);
        }
        if (meta.nash_urban_pct != null) {
            rows.push(['Tereny zurbanizowane U', meta.nash_urban_pct.toFixed(1) + '%', 'nash_urban_pct']);
        }
        if (meta.nash_urban_fraction != null) {
            rows.push(['Urbanizacja U', (meta.nash_urban_fraction * 100).toFixed(1) + '%', 'nash_urban_fraction']);
        }
        if (meta.nash_effective_precip_mm != null) {
            rows.push(['Pe (Nash)', meta.nash_effective_precip_mm.toFixed(1) + ' mm', 'nash_effective_precip_mm']);
        }
        if (meta.nash_duration_h != null) {
            var dMin = Math.round(meta.nash_duration_h * 60);
            rows.push(['D efektywny', dMin + ' min (' + meta.nash_duration_h.toFixed(2) + ' h)', 'nash_duration_h']);
        }

        rows.forEach(function (row) {
            var tr = document.createElement('tr');
            var td1 = document.createElement('td');
            td1.textContent = row[0];
            Hydrograf.info.attach(td1, row[2]);
            var td2 = document.createElement('td');
            td2.textContent = row[1];
            tr.appendChild(td1);
            tr.appendChild(td2);
            table.appendChild(tr);
        });

        container.appendChild(table);
    }

    // ── Visibility toggles ─────────────────────────────────────────────

    function updateHyetographVisibility() {
        var htype = document.getElementById('hydro-hyetograph-type').value;
        var betaParams = document.getElementById('beta-params');
        betaParams.classList.toggle('d-none', htype !== 'beta');
    }

    /**
     * Show the fields the selected model uses. The form is one 2-column grid,
     * so the visible fields close up: for Nash its estimation sits next to
     * "Model UH". Snyder keeps "Metoda Tc" in view, disabled with a note, as
     * it ignores Tc, and its Lc joins Ct and Cp (advanced.js).
     */
    function updateHydrographFields() {
        var c = choices();
        var parts = hydrographParts(c);
        Object.keys(parts).forEach(function (id) {
            document.getElementById(id).classList.toggle('d-none', !parts[id]);
        });
        var snyder = c.model === 'snyder';
        var tc = document.getElementById('hydro-tc-method');
        var note = document.getElementById('tc-snyder-note');
        tc.disabled = snyder;
        if (note) {
            note.hidden = !snyder;
            // The applicability note of the method (info.js) is hidden meanwhile
            var described = snyder ? note : document.getElementById('hydro-tc-method-note');
            if (described) tc.setAttribute('aria-describedby', described.id);
            else tc.removeAttribute('aria-describedby');
        }
        if (Hydrograf.advanced) Hydrograf.advanced.setSnyder(snyder);
    }

    // ── Init ───────────────────────────────────────────────────────────

    var _INPUT_IDS = [
        'hydro-depth', 'hydro-duration', 'hydro-probability', 'hydro-hyetograph-type',
        'hydro-alpha', 'hydro-beta', 'hydro-arf', 'hydro-amc',
        'hydro-uh-model', 'hydro-tc-method',
        'hydro-nash-estimation',
        'hydro-snyder-ct', 'hydro-snyder-cp',
        'hydro-tc-runoff-coeff', 'hydro-tc-retardance',
    ];

    function init() {
        initScenarioForm();
        updateDepthHint(null);

        var hyetographType = document.getElementById('hydro-hyetograph-type');
        if (hyetographType) {
            hyetographType.addEventListener('change', updateHyetographVisibility);
        }

        ['hydro-uh-model', 'hydro-tc-method'].forEach(function (id) {
            var select = document.getElementById(id);
            if (select) select.addEventListener('change', updateHydrographFields);
        });
        updateHyetographVisibility();
        updateHydrographFields();

        // Auto-regenerate on any parameter change
        _INPUT_IDS.forEach(function (id) {
            var el = document.getElementById(id);
            if (!el) return;
            var evt = (el.tagName === 'SELECT') ? 'change' : 'input';
            el.addEventListener(evt, scheduleRegenerate);
        });
    }

    window.Hydrograf.hydrograph = {
        init: init,
        generateHydrograph: generateHydrograph,
        cancel: cancel,
        setRainSource: setRainSource,
        showNotices: showNotices,
    };
})();
