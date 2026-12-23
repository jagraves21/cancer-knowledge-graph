/*
 * The Trends page: search for cancer terms, pick up to eight, and see
 * papers per year for each as a chart and a table.
 *
 * The measure turns the counts into something comparable across years:
 * a share of all papers or of cancer papers that year, or a growth index
 * against a base year. The denominators come from papers-per-year, which
 * is loaded once, since it does not depend on the terms.
 *
 * NIH dollars and % of NIH dollars show each term's NIH dollars per
 * fiscal year instead, traced through papers (term-dollars, one request
 * per term), and their share of all of NIH's dollars (dollars-per-year,
 * loaded once).
 *
 * Trials and % of Cancer Trials show the clinical trials started on each
 * term per year (trials-per-year, one request for every term), and their
 * share of all cancer trials. Trials have no major topics, so Major Topic
 * Only is turned off for them.
 *
 * Without a term, the page starts with Neoplasms, as Breakdown and Profile
 * do. Opened with only that, the first term chosen replaces it. With every
 * term removed, the page says how to start instead of a chart.
 *
 * The chosen terms and options are kept in the address bar
 * (?term=D008175&term=D001943&narrower=0&major=1&from=2000&to=2020&measure=index&base=2000),
 * so a view can be bookmarked or shared and survives a reload.
 */

(function () {
	// Eight line colors (--series-1 to --series-8 in style.css).
	var MAX_TERMS = 8;
	var TOP_TERM = {ui: "D009369", name: "Neoplasms"};

	// Shares of cancer trials start in the first year with this many: before the
	// 1990s only a few trials are registered, and one alone could be 100%.
	var MIN_CANCER_TRIALS = 100;

	// What each measure shows, and how to read it.
	var MEASURES = {
		"papers": {
			label: "Papers per Year",
			note: "Papers indexed with each term per year. PubMed itself grows every year, so a rising count alone does not mean a term is gaining attention: compare it with % of All Papers or the Growth Index.",
		},
		"share-all": {
			label: "% of All Papers",
			note: "Each term's papers as a percentage of all papers indexed with MeSH terms that year. A count that rises while its share falls is growing more slowly than PubMed as a whole.",
		},
		"share-cancer": {
			label: "% of Cancer Papers",
			note: "Each term's papers as a percentage of all cancer papers that year: papers indexed with any term under Neoplasms, or a narrower one. This shows whether a term is gaining ground within cancer research.",
		},
		"index": {
			label: "Growth Index (Base Year = 100)",
			note: "Each term's papers relative to the base year, which is 100: 250 means two and a half times as many papers as in the base year. The gray line is all papers indexed with MeSH terms on the same scale, so a term above it is growing faster than PubMed as a whole.",
		},
		"dollars": {
			label: "NIH Dollars per Fiscal Year",
			dollars: true,
			note: "Each term's NIH dollars per fiscal year, traced through papers: a project's dollars each year are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. A term gets the part that falls on it" ,
		},
		"share-nih": {
			label: "% of NIH Dollars",
			dollars: true,
			note: "Each term's NIH dollars as a percentage of all of NIH's dollars that fiscal year, traced through papers: a project's dollars each year are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. A term gets the part that falls on it",
		},
		"trials": {
			label: "Trials Started per Year",
			trials: true,
			note: "Clinical trials on each term, by the year they started. A trial counts for a term when the term, or a narrower one if those are included, is among the conditions it studies, and once however many of its conditions match.",
		},
		"share-trials": {
			label: "% of Cancer Trials",
			trials: true,
			note: "Each term's trials as a percentage of all cancer trials started that year: trials of any term under Neoplasms. This shows whether a term is gaining ground within cancer trials. A trial of several cancers counts for each, so shares can add up to more than 100%. Shares start in the first year with " + MIN_CANCER_TRIALS + " cancer trials, since few older trials are registered.",
		},
	};

	var TRIALS_NOTE = "Trials come from ClinicalTrials.gov. Only interventional trials are counted, the ones that assign a treatment or other intervention to people. Trials whose conditions have no MeSH term are left out, and so are those with no start date or one still to come.";

	var DOLLARS_NOTE = "Dollars reach a term only through papers, so projects that have not published yet add nothing, and the newest fiscal years show less than they will. Dollars are NIH's alone, not adjusted for inflation. Years are NIH fiscal years, October to September: FY2024 began in October 2023.";

	var REFERENCE_NAME = "All Indexed Papers";

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		selected: document.getElementById("selected-terms"),
		measure: document.getElementById("measure"),
		baseYear: document.getElementById("base-year"),
		baseYearLabel: document.getElementById("base-year-label"),
		includeNarrower: document.getElementById("include-narrower"),
		majorOnly: document.getElementById("major-only"),
		startYear: document.getElementById("start-year"),
		endYear: document.getElementById("end-year"),
		message: document.getElementById("message"),
		chart: document.getElementById("chart"),
		start: document.getElementById("start"),
		section: document.getElementById("trends-panel"),
		yearError: document.getElementById("year-error"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		title: document.getElementById("panel-title"),
	};

	var state = {
		isDefault: false, // whether the page opened with only TOP_TERM, and no term was chosen since
		result: null, // the last publications-per-year response
		counts: null, // {key, body}: the last counts loaded, and the terms and options they are for
		totals: null, // year -> {papers, indexed_papers, cancer_papers}, from papers-per-year, for the current major-topic setting
		totalsCache: {}, // "true" / "false" (major topics only) -> totals, so switching back needs no request
		provisionalFrom: null, // first provisional year in the database
		trials: null, // {key, body}: the last trials-per-year response, and the terms and options it is for
		dollars: {}, // "ui|narrower|major|from|to" -> term-dollars response
		nihDollars: null, // fiscal year -> NIH's dollars, from dollars-per-year
	};

	// The search box and the chosen terms, which keep their colors (term-picker.js).
	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		max: MAX_TERMS,
		menu: {except: ["trends"]},
		onChange: changeTerms,
		onError: function (text) { panel.show(elements.message, {kind: "warning", text: text}); },
	});

	// What the panel loads depends on the measure: NIH dollars and trials come from other databases.
	var sources = {
		papers: {label: "Papers", data: "PubMed Data"},
		dollars: {label: "NIH Dollars", data: "NIH Funding Data"},
		trials: {label: "Clinical Trials", data: "Clinical Trial Data"},
	};
	var source = {render: render, onError: showFailure};
	var chart = panel.create(elements.section, source);
	var updateFilters = layout.filters();

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();
		bindEvents();
		util.onRedraw(chart.redraw);
		util.checkStores(elements.message);
		refresh();
	}

	function bindEvents() {
		[elements.measure, elements.includeNarrower, elements.majorOnly, elements.startYear, elements.endYear].forEach(function (input) {
			input.addEventListener("change", refresh);
		});
		elements.baseYear.addEventListener("change", function () {
			writeAddress();
			chart.redraw();
		});
	}

	// ---- Totals per year: the denominators for shares and the index ----

	// Counted the same way as the terms: major topics only, or all.
	async function loadTotals(majorOnly) {
		if (!state.totalsCache[majorOnly]) {
			var body = await api.papersPerYear(majorOnly);
			var totals = {};

			body.counts.forEach(function (item) { totals[item.year] = item; });
			state.totalsCache[majorOnly] = totals;
			state.provisionalFrom = body.provisional_from;
		}

		return state.totalsCache[majorOnly];
	}

	// ---- Loading counts ----

	function options() {
		return {
			measure: MEASURES[elements.measure.value] ? elements.measure.value : "papers",
			baseYear: util.parseYear(elements.baseYear.value),
			includeNarrower: elements.includeNarrower.checked,
			majorOnly: elements.majorOnly.checked,
			startYear: util.parseYear(elements.startYear.value),
			endYear: util.parseYear(elements.endYear.value),
		};
	}

	// After a term is added or removed: the first one chosen takes the place of the default.
	function changeTerms(terms) {
		if (state.isDefault && terms.length > 1) {
			picker.setTerms(terms.filter(function (term) { return term.ui !== TOP_TERM.ui; }));
		}

		state.isDefault = false;
		refresh();
	}

	// Loads what the terms and options need: anything already loaded is kept, so
	// going from one measure to another is quick.
	function refresh() {
		writeAddress();
		updateMajorOnly();
		panel.show(elements.message, null);

		var terms = picker.terms();

		elements.start.hidden = terms.length > 0;
		elements.section.hidden = terms.length === 0;

		if (!terms.length || !util.checkYears(elements.yearError, [[elements.startYear, elements.endYear]])) {
			return;
		}

		var chosen = options();
		var measure = MEASURES[chosen.measure];

		elements.baseYearLabel.hidden = chosen.measure !== "index";
		Object.assign(source, measure.dollars ? sources.dollars : measure.trials ? sources.trials : sources.papers);

		if (measure.dollars) {
			chart.load(function () { return loadDollars(terms, chosen); }, function () {});
			return;
		}

		if (measure.trials) {
			chart.load(function () { return loadTrials(terms, chosen); }, function (answer) {
				picker.setNames(answer.body.series);
				state.trials = answer;
			});
			return;
		}

		chart.load(function () { return loadPapers(terms, chosen); }, function (answers) {
			// Names come from the server, which matters for terms read from the address bar.
			picker.setNames(answers[0].series);
			state.result = answers[0];
			state.totals = answers[1];
		});
	}

	// Major Topic Only keeps its setting while a trial measure has no use for it.
	function updateMajorOnly() {
		layout.turnOff(elements.majorOnly, MEASURES[options().measure].trials ? "Trials have no major topics, so this does not apply to them." : "");
		updateFilters();
	}

	function papersKey(terms, chosen) {
		return terms.map(function (term) { return dollarsKey(term.ui, chosen); }).join(" ");
	}

	// The last counts are kept, since a change of measure needs the same ones.
	function loadPapers(terms, chosen) {
		var key = papersKey(terms, chosen);
		var counts = state.counts && state.counts.key === key ? state.counts.body : api.publicationsPerYear(
			terms.map(function (term) { return term.ui; }),
			chosen
		).then(function (body) {
			state.counts = {key: key, body: body};
			return body;
		});

		return Promise.all([counts, loadTotals(chosen.majorOnly)]);
	}

	// What could not be loaded keeps its title, and a term without a name is shown by its ID.
	function showFailure() {
		elements.title.textContent = MEASURES[options().measure].label;
		picker.setNames(picker.terms().filter(function (term) { return !term.name; }).map(function (term) {
			return {ui: term.ui, name: term.ui};
		}));
	}

	// ---- NIH dollars, for the dollar measures ----

	function dollarsKey(ui, chosen) {
		return [ui, chosen.includeNarrower, chosen.majorOnly, chosen.startYear || "", chosen.endYear || ""].join("|");
	}

	// The dollars of every chosen term, and all of NIH's when a share is shown.
	async function loadDollars(terms, chosen) {
		var missing = terms.filter(function (term) { return !state.dollars[dollarsKey(term.ui, chosen)]; });

		await Promise.all(missing.map(async function (term) {
			state.dollars[dollarsKey(term.ui, chosen)] = await api.termDollars(term.ui, chosen);
		}));

		picker.setNames(terms.map(function (term) { return state.dollars[dollarsKey(term.ui, chosen)].term; }));

		if (chosen.measure === "share-nih" && !state.nihDollars) {
			var body = await api.dollarsPerYear({limit: 1});

			state.nihDollars = {};
			body.dollars.forEach(function (item) { state.nihDollars[item.fiscal_year] = item.dollars; });
		}
	}

	// ---- Trials, for the trial measures ----

	// One answer has the counts of every term and of all cancer trials, so it serves both measures.
	async function loadTrials(terms, chosen) {
		var uis = terms.map(function (term) { return term.ui; });
		var key = [uis.join(" "), chosen.includeNarrower, chosen.startYear || "", chosen.endYear || ""].join("|");

		if (state.trials && state.trials.key === key) {
			return state.trials;
		}

		return {key: key, body: await api.trialsPerYear(uis, chosen)};
	}

	// ---- Chart and table ----

	function render() {
		var chosen = options();
		var measure = MEASURES[chosen.measure];
		var view = buildView(chosen);

		elements.title.textContent = measure.label;

		if (view.message && !view.series.length) {
			chart.empty(view.message);
			return;
		}

		if (view.message) {
			chart.warn(view.message);
		}

		lineChart.draw(elements.chart, view.series, {
			yLabel: measure.label,
			formatAxis: view.formatAxis,
			formatValue: view.formatValue,
			provisionalFrom: view.provisionalFrom,
			reference: view.reference,
		});
		renderNotes(measure, view);
		renderTable(view);
	}

	// The chosen measure, worked out for every term and year.
	function buildView(chosen) {
		var view = {
			series: [],
			reference: null,
			baseYear: null,
			provisionalFrom: state.provisionalFrom,
			formatAxis: d3.format(",d"),
			formatValue: d3.format(",d"),
			message: "", // why there is nothing to show, or what is missing from it
		};

		if (MEASURES[chosen.measure].dollars) {
			return buildDollarsView(chosen, view);
		}

		if (MEASURES[chosen.measure].trials) {
			return buildTrialsView(chosen, view);
		}

		if (!state.result.series.length || !state.result.series[0].counts.length) {
			view.message = "No papers for these terms in this range.";
			return view;
		}

		var valueOf = function (d) { return d.papers; };

		if (chosen.measure === "share-all" || chosen.measure === "share-cancer") {
			var field = chosen.measure === "share-all" ? "indexed_papers" : "cancer_papers";

			valueOf = function (d) {
				var total = state.totals[d.year] ? state.totals[d.year][field] : 0;
				return total ? (100 * d.papers) / total : null;
			};
			view.formatAxis = formatPercentAxis;
			view.formatValue = util.formatPercent;
		} else if (chosen.measure === "index") {
			var base = chooseBaseYear(chosen.baseYear);

			if (base.message) {
				view.message = base.message;
				return view;
			}

			view.baseYear = base.year;
			valueOf = function (d, s) {
				var start = s.counts.find(function (c) { return c.year === base.year; });
				return start && start.papers ? (100 * d.papers) / start.papers : null;
			};
			view.formatAxis = d3.format(",~g");
			view.formatValue = d3.format(",.0f");

			var baseTotal = state.totals[base.year].indexed_papers;
			view.reference = {
				name: REFERENCE_NAME,
				values: state.result.series[0].counts.map(function (d) {
					var total = state.totals[d.year] ? state.totals[d.year].indexed_papers : 0;
					return {year: d.year, value: (100 * total) / baseTotal};
				}),
			};

			var missing = state.result.series.filter(function (s) {
				var start = s.counts.find(function (c) { return c.year === base.year; });
				return !start || !start.papers;
			});

			if (missing.length) {
				view.message = "No papers in " + base.year + " for " +
					missing.map(function (s) { return s.name; }).join(", ") +
					", so there is no index for them. Choose another base year.";
			}
		}

		view.series = state.result.series.map(function (s) {
			var term = picker.terms().find(function (t) { return t.ui === s.ui; });

			return {
				ui: s.ui,
				name: s.name,
				total: s.total,
				color: util.colorFor(term ? term.slot : 1),
				counts: s.counts,
				values: s.counts.map(function (d) {
					return {year: d.year, value: valueOf(d, s)};
				}),
			};
		});

		return view;
	}

	// Each term's NIH dollars (or share of NIH's) per fiscal year, all over the same years.
	function buildDollarsView(chosen, view) {
		var share = chosen.measure === "share-nih";
		var answers = picker.terms().map(function (term) { return state.dollars[dollarsKey(term.ui, chosen)]; });

		view.fiscal = true;
		view.provisionalFrom = null; // provisional years are about papers and trials

		var years = [];

		answers.forEach(function (body) {
			body.dollars.forEach(function (item) { years.push(item.fiscal_year); });
		});

		if (!years.length) {
			view.message = "No NIH project lists a paper on these terms in these years.";
			return view;
		}

		var span = d3.range(chosen.startYear || d3.min(years), (chosen.endYear || d3.max(years)) + 1);

		view.formatAxis = share ? formatPercentAxis : util.formatDollars;
		view.formatValue = share ? util.formatPercent : util.formatDollars;

		view.series = answers.map(function (body) {
			var term = picker.terms().find(function (t) { return t.ui === body.term.ui; });
			var byYear = {};

			body.dollars.forEach(function (item) { byYear[item.fiscal_year] = item.dollars; });

			return {
				ui: body.term.ui,
				name: body.term.name,
				total: body.total,
				color: util.colorFor(term ? term.slot : 1),
				counts: span.map(function (year) { return {year: year, dollars: byYear[year] || 0}; }),
				values: span.map(function (year) {
					var dollars = byYear[year] || 0;
					var whole = share ? state.nihDollars[year] : null;
					return {year: year, value: share ? (whole ? (100 * dollars) / whole : null) : dollars};
				}),
			};
		});

		return view;
	}

	// Each term's trials started per year, or their share of all cancer trials.
	function buildTrialsView(chosen, view) {
		var body = state.trials.body;
		var share = chosen.measure === "share-trials";

		view.provisionalFrom = body.provisional_from;

		if (!body.cancer_trials.length) {
			view.message = "No clinical trials for these terms in this range.";
			return view;
		}

		var first = 0;

		if (share) {
			first = body.cancer_trials.findIndex(function (d) { return d.trials >= MIN_CANCER_TRIALS; });

			if (first === -1) {
				view.message = "No year in this range has " + MIN_CANCER_TRIALS + " cancer trials or more, too few for a share to mean much.";
				return view;
			}

			view.formatAxis = formatPercentAxis;
			view.formatValue = util.formatPercent;
		}

		var totals = body.cancer_trials.slice(first);

		view.cancerTrials = d3.sum(totals, function (d) { return d.trials; });

		view.series = body.series.map(function (s) {
			var term = picker.terms().find(function (t) { return t.ui === s.ui; });
			var counts = s.counts.slice(first);

			return {
				ui: s.ui,
				name: s.name,
				total: d3.sum(counts, function (d) { return d.trials; }),
				color: util.colorFor(term ? term.slot : 1),
				counts: counts,
				values: counts.map(function (d, i) {
					var whole = totals[i].trials; // the same years, in the same order
					return {year: d.year, value: share ? (whole ? (100 * d.trials) / whole : null) : d.trials};
				}),
			};
		});

		return view;
	}

	function formatPercentAxis(value) {
		return d3.format("~g")(value) + "%";
	}

	// The base year for the growth index: the one chosen, or else the
	// first year in the range when every term has papers.
	function chooseBaseYear(chosenYear) {
		var series = state.result.series;
		var years = series.length ? series[0].counts.map(function (d) { return d.year; }) : [];

		if (chosenYear !== null) {
			if (years.indexOf(chosenYear) === -1) {
				return {message: "The base year " + chosenYear + " is outside the years shown."};
			}

			if (!state.totals[chosenYear] || !state.totals[chosenYear].indexed_papers) {
				return {message: "There are no indexed papers in " + chosenYear + ". Choose another base year."};
			}

			return {year: chosenYear};
		}

		for (var i = 0; i < years.length; i++) {
			var everyTerm = series.every(function (s) { return s.counts[i].papers > 0; });
			var totals = state.totals[years[i]];

			if (everyTerm && totals && totals.indexed_papers) {
				return {year: years[i]};
			}
		}

		return {message: "No year in this range has papers for every term, so there is no common base year. Remove a term or change the years."};
	}

	function renderNotes(measure, view) {
		var notes = [measure.dollars ? measure.note + (options().includeNarrower ? " and its narrower terms." : ", not on its narrower terms.") : measure.note];

		if (measure.dollars) {
			notes.unshift(DOLLARS_NOTE);
		}

		if (measure.trials) {
			notes.push(TRIALS_NOTE);
		}

		if (options().majorOnly && !measure.trials) {
			notes.push(
				"Major Topic Only: a paper counts only when the term, or a narrower one, is one of its main subjects as marked by NLM's indexers, " +
				(measure.dollars
					? "not when it is only mentioned. For dollars, a paper's cancer terms are only its major topics, for the term and for the split alike."
					: "not when it is only mentioned. The totals behind the shares and the growth index are counted the same way.")
			);
		}

		if (view.baseYear !== null) {
			notes[0] = notes[0].replace("the base year", "the base year (" + view.baseYear + ")");
		}

		var years = view.series.length ? view.series[0].values.map(function (d) { return d.year; }) : [];

		if (view.provisionalFrom !== null && years.length && view.provisionalFrom <= years[years.length - 1]) {
			// The drop at the end of every line is the easiest thing to misread.
			notes.unshift(
				"From " + view.provisionalFrom + " on, the numbers are provisional (dashed lines): " +
				(measure.trials
					? "the newest year is not over, and many trials are registered after they start, so their counts will still rise. " +
						"Shares are affected less, since they are taken of the trials registered so far."
					: "many recent papers are not indexed with MeSH terms yet, so their counts will still rise. " +
						"Shares are affected less, since they are taken of indexed papers only.")
			);
		}

		panel.notes(elements.notes, notes);
	}

	function renderTable(view) {
		var series = view.series;
		elements.table.innerHTML = "";

		if (!series.length || !series[0].values.length) {
			return;
		}

		var measure = options().measure;
		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		addCell(head, "th", view.fiscal ? "Fiscal Year" : "Year");
		series.forEach(function (s) {
			addCell(head, "th", s.name);
		});

		if (view.reference) {
			addCell(head, "th", view.reference.name);
		}

		var body = table.createTBody();

		// Newest year first.
		for (var i = series[0].values.length - 1; i >= 0; i--) {
			var row = body.insertRow();
			var year = series[0].values[i].year;
			var provisional = view.provisionalFrom !== null && year >= view.provisionalFrom;

			addCell(row, "td", view.fiscal ? "FY" + year : year + (provisional ? " (Provisional)" : ""));

			series.forEach(function (s) {
				addCell(row, "td", formatCell(s.values[i].value, view));
			});

			if (view.reference) {
				addCell(row, "td", formatCell(view.reference.values[i].value, view));
			}
		}

		// Totals: dollars over the range, or their share of NIH's.
		if (measure === "dollars" || measure === "share-nih") {
			var footer = table.createTFoot().insertRow();
			addCell(footer, "td", measure === "dollars" ? "Total" : "All Years");

			series.forEach(function (s) {
				if (measure === "dollars") {
					addCell(footer, "td", util.formatDollars(s.total));
					return;
				}

				var whole = d3.sum(s.counts, function (d) { return state.nihDollars[d.year] || 0; });
				addCell(footer, "td", whole ? util.formatPercent((100 * s.total) / whole) : "–");
			});
		}

		// Totals: trials over the range, or their share of all cancer trials.
		if (measure === "trials" || measure === "share-trials") {
			var trials = table.createTFoot().insertRow();
			addCell(trials, "td", measure === "trials" ? "Total" : "All Years");

			series.forEach(function (s) {
				if (measure === "trials") {
					addCell(trials, "td", util.formatNumber(s.total));
					return;
				}

				addCell(trials, "td", view.cancerTrials ? util.formatPercent((100 * s.total) / view.cancerTrials) : "–");
			});
		}

		// Totals: papers over the range, or the share over the whole range.
		if (measure === "papers" || measure === "share-all" || measure === "share-cancer") {
			var total = table.createTFoot().insertRow();
			addCell(total, "td", measure === "papers" ? "Total" : "All Years");

			series.forEach(function (s) {
				if (measure === "papers") {
					addCell(total, "td", util.formatNumber(s.total));
					return;
				}

				var field = measure === "share-all" ? "indexed_papers" : "cancer_papers";
				var denominator = d3.sum(s.counts, function (d) {
					return state.totals[d.year] ? state.totals[d.year][field] : 0;
				});

				addCell(total, "td", denominator ? util.formatPercent((100 * s.total) / denominator) : "–");
			});
		}

		elements.table.appendChild(table);
	}

	function formatCell(value, view) {
		return value === null || value === undefined ? "–" : view.formatValue(value);
	}

	function addCell(row, tag, text) {
		var cell = document.createElement(tag);
		cell.textContent = text;
		row.appendChild(cell);
	}

	// ---- Address bar ----

	function readAddress() {
		var params = new URLSearchParams(window.location.search);

		var terms = params.getAll("term")
			.filter(function (ui) { return /^D\d+$/.test(ui); })
			.map(function (ui) { return {ui: ui, name: null}; });

		// Links from Breakdown and Profile carry Neoplasms when nothing was chosen
		// there, so an address with only that is not a choice either.
		state.isDefault = terms.every(function (term) { return term.ui === TOP_TERM.ui; });
		picker.setTerms(state.isDefault ? [TOP_TERM] : terms);

		elements.measure.value = MEASURES[params.get("measure")] ? params.get("measure") : "papers";
		elements.baseYear.value = params.get("base") || "";
		elements.includeNarrower.checked = params.get("narrower") !== "0";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
		updateFilters();
	}

	function writeAddress() {
		var params = new URLSearchParams();

		picker.terms().forEach(function (term) {
			params.append("term", term.ui);
		});

		var chosen = options();

		if (!chosen.includeNarrower) {
			params.set("narrower", "0");
		}

		if (chosen.majorOnly) {
			params.set("major", "1");
		}

		if (chosen.startYear) {
			params.set("from", String(chosen.startYear));
		}

		if (chosen.endYear) {
			params.set("to", String(chosen.endYear));
		}

		if (chosen.measure !== "papers") {
			params.set("measure", chosen.measure);
		}

		if (chosen.measure === "index" && chosen.baseYear) {
			params.set("base", String(chosen.baseYear));
		}

		var query = params.toString();
		history.replaceState(null, "", window.location.pathname + (query ? "?" + query : ""));

		// The navigation links carry the chosen terms to the other pages.
		nav.render(elements.nav, "trends");
	}

	addressTerms.check(elements.message, start, {max: MAX_TERMS, instead: "Neoplasms is shown instead."});
})();
