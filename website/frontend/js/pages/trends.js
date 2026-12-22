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
 * The chosen terms and options are kept in the address bar
 * (?term=D008175&term=D001943&narrower=0&major=1&from=2000&to=2020&measure=index&base=2000),
 * so a view can be bookmarked or shared and survives a reload.
 */

(function () {
	// Eight line colors (--series-1 to --series-8 in style.css).
	var MAX_TERMS = 8;

	// What each measure shows, and how to read it.
	var MEASURES = {
		"papers": {
			label: "Papers per year",
			note: "Papers indexed with each term per year. PubMed itself grows every year, so a rising count alone does not mean a term is gaining attention: compare it with % of all papers or the growth index.",
		},
		"share-all": {
			label: "% of all papers",
			note: "Each term's papers as a percentage of all papers indexed with MeSH terms that year. A count that rises while its share falls is growing more slowly than PubMed as a whole.",
		},
		"share-cancer": {
			label: "% of cancer papers",
			note: "Each term's papers as a percentage of all cancer papers that year: papers indexed with any term under Neoplasms, or a narrower one. This shows whether a term is gaining ground within cancer research.",
		},
		"index": {
			label: "Growth index (base year = 100)",
			note: "Each term's papers relative to the base year, which is 100: 250 means two and a half times as many papers as in the base year. The gray line is all papers indexed with MeSH terms on the same scale, so a term above it is growing faster than PubMed as a whole.",
		},
		"dollars": {
			label: "NIH dollars per fiscal year",
			dollars: true,
			note: "Each term's NIH dollars per fiscal year, traced through papers: a project's dollars each year are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. A term gets the part that falls on it" ,
		},
		"share-nih": {
			label: "% of NIH dollars",
			dollars: true,
			note: "Each term's NIH dollars as a percentage of all of NIH's dollars that fiscal year, traced through papers: a project's dollars each year are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. A term gets the part that falls on it",
		},
	};

	var DOLLARS_NOTE = "Dollars reach a term only through papers, so projects that have not published yet add nothing, and the newest fiscal years show less than they will. Dollars are NIH's alone, not adjusted for inflation. Years are NIH fiscal years, October to September: FY2024 began in October 2023.";

	var REFERENCE_NAME = "All indexed papers";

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
		chartSection: document.querySelector(".chart-section"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		tableTitle: document.getElementById("table-title"),
		tableSection: document.querySelector(".table-section"),
	};

	var state = {
		result: null, // the last publications-per-year response
		totals: null, // year -> {papers, indexed_papers, cancer_papers}, from papers-per-year, for the current major-topic setting
		totalsCache: {}, // "true" / "false" (major topics only) -> totals, so switching back needs no request
		totalsError: null, // why the totals could not be loaded
		provisionalFrom: null, // first provisional year in the database
		dollars: {}, // "ui|narrower|major|from|to" -> term-dollars response
		dollarsError: null, // why the dollars could not be loaded
		nihDollars: null, // fiscal year -> NIH's dollars, from dollars-per-year
		nihDollarsError: null,
	};

	var loadNumber = 0;
	var dollarsLoad = 0;

	// The search box and the chosen terms, which keep their colors (term-picker.js).
	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		max: MAX_TERMS,
		onChange: refresh,
		onError: function (text) { showMessage(text, true); },
	});

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();
		bindEvents();
		util.onRedraw(render);
		checkStores();
		loadTotals(options().majorOnly);
		refresh();
	}

	function bindEvents() {
		elements.measure.addEventListener("change", function () {
			redraw();
			loadDollars();
		});
		elements.baseYear.addEventListener("change", redraw);
		elements.includeNarrower.addEventListener("change", refresh);
		elements.majorOnly.addEventListener("change", function () {
			// The totals must be counted the same way as the terms.
			state.totals = state.totalsCache[elements.majorOnly.checked] || null;

			if (!state.totals) {
				loadTotals(elements.majorOnly.checked);
			}

			refresh();
		});
		elements.startYear.addEventListener("change", refresh);
		elements.endYear.addEventListener("change", refresh);
	}

	// ---- Check that the server has its data ----

	async function checkStores() {
		var problem = await util.checkStores(["pubmed", "mesh"]);

		if (problem) {
			showMessage(problem, true);
			return;
		}

		render();
	}

	// ---- Totals per year: the denominators for shares and the index ----

	async function loadTotals(majorOnly) {
		state.totalsError = null;

		try {
			var body = await api.papersPerYear(majorOnly);
		} catch (error) {
			if (majorOnly === options().majorOnly) {
				state.totalsError = error.message;
				render();
			}

			return;
		}

		var totals = {};
		body.counts.forEach(function (item) {
			totals[item.year] = item;
		});

		state.totalsCache[majorOnly] = totals;
		state.provisionalFrom = body.provisional_from;

		// The switch may have changed while this was loading.
		if (majorOnly === options().majorOnly) {
			state.totals = totals;
		}

		render();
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

	async function refresh() {
		writeAddress();

		var terms = picker.terms();

		if (!terms.length) {
			loadNumber++;
			state.result = null;
			render();
			showMessage("Search for a cancer term above to start.");
			return;
		}

		var chosen = options();

		// Counting every refresh means an older request that is still loading
		// can never overwrite what this one shows.
		var number = ++loadNumber;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			showMessage("The From year is after the To year.", true);
			return;
		}

		showMessage("Loading…");

		try {
			var body = await api.publicationsPerYear(
				terms.map(function (term) { return term.ui; }),
				chosen
			);
		} catch (error) {
			if (number === loadNumber) {
				showMessage("Could not load counts: " + error.message, true);
			}

			return;
		}

		// Ignore answers to older requests that arrive late.
		if (number !== loadNumber) {
			return;
		}

		// Names come from the server, which matters for terms read from the address bar.
		picker.setNames(body.series);

		state.result = body;
		render();
		loadDollars();
	}

	// ---- NIH dollars, for the dollar measures ----

	function dollarsKey(ui, chosen) {
		return [ui, chosen.includeNarrower, chosen.majorOnly, chosen.startYear || "", chosen.endYear || ""].join("|");
	}

	// Load the dollars of every chosen term not loaded yet, when a dollar measure is shown.
	async function loadDollars() {
		var chosen = options();

		if (!MEASURES[chosen.measure].dollars) {
			return;
		}

		if (chosen.measure === "share-nih" && state.nihDollars === null) {
			loadNihDollars();
		}

		var missing = picker.terms().filter(function (term) { return !state.dollars[dollarsKey(term.ui, chosen)]; });

		if (!missing.length) {
			return;
		}

		var number = ++dollarsLoad;
		state.dollarsError = null;

		try {
			var answers = await Promise.all(missing.map(function (term) { return api.termDollars(term.ui, chosen); }));
		} catch (error) {
			if (number === dollarsLoad) {
				state.dollarsError = error.message;
				render();
			}

			return;
		}

		answers.forEach(function (body, index) {
			state.dollars[dollarsKey(missing[index].ui, chosen)] = body;
		});

		render();
	}

	async function loadNihDollars() {
		state.nihDollarsError = null;

		try {
			var body = await api.dollarsPerYear({limit: 1});
		} catch (error) {
			state.nihDollarsError = error.message;
			render();
			return;
		}

		state.nihDollars = {};
		body.dollars.forEach(function (item) { state.nihDollars[item.fiscal_year] = item.dollars; });
		render();
	}

	// The measure or base year changed: the counts are the same, only the view changes.
	function redraw() {
		writeAddress();
		render();
	}

	// ---- Chart and table ----

	function render() {
		var chosen = options();
		var measure = MEASURES[chosen.measure];
		var view = buildView(chosen);

		elements.baseYearLabel.hidden = chosen.measure !== "index";
		elements.tableTitle.textContent = measure.label;

		// Nothing to show yet: hide the empty chart and table.
		var empty = !view.series.length || !view.series[0].values.length;
		elements.chartSection.hidden = empty;
		elements.tableSection.hidden = empty;

		if (state.result) {
			var noCounts = !state.result.series.length || !state.result.series[0].counts.length;

			if (noCounts) {
				showMessage("No papers for these terms in this range.");
			} else {
				showMessage(view.message || "", view.isError);
			}
		}

		lineChart.draw(elements.chart, view.series, {
			yLabel: measure.label,
			formatAxis: view.formatAxis,
			formatValue: view.formatValue,
			provisionalFrom: view.fiscal ? null : state.provisionalFrom, // provisional years are about papers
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
			formatAxis: d3.format(",d"),
			formatValue: d3.format(",d"),
			message: "",
			isError: false,
		};

		if (!state.result) {
			return view;
		}

		if (MEASURES[chosen.measure].dollars) {
			return buildDollarsView(chosen, view);
		}

		var needsTotals = chosen.measure !== "papers";

		if (needsTotals && !state.totals) {
			view.message = state.totalsError
				? "Could not load the totals this measure needs: " + state.totalsError
				: "Loading totals…";
			view.isError = Boolean(state.totalsError);
			return view;
		}

		var valueOf = function (d) { return d.papers; };

		if (chosen.measure === "share-all" || chosen.measure === "share-cancer") {
			var field = chosen.measure === "share-all" ? "indexed_papers" : "cancer_papers";

			valueOf = function (d) {
				var total = state.totals[d.year] ? state.totals[d.year][field] : 0;
				return total ? (100 * d.papers) / total : null;
			};
			view.formatAxis = function (v) { return d3.format("~g")(v) + "%"; };
			view.formatValue = util.formatPercent;
		} else if (chosen.measure === "index") {
			var base = chooseBaseYear(chosen.baseYear);

			if (base.message) {
				view.message = base.message;
				view.isError = true;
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
				view.isError = true;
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

		if (state.dollarsError || (share && state.nihDollarsError)) {
			view.message = "Could not load NIH dollars: " + (state.dollarsError || state.nihDollarsError);
			view.isError = true;
			return view;
		}

		if (answers.some(function (body) { return !body; }) || (share && state.nihDollars === null)) {
			view.message = "Loading NIH dollars…";
			return view;
		}

		var years = [];

		answers.forEach(function (body) {
			body.dollars.forEach(function (item) { years.push(item.fiscal_year); });
		});

		if (!years.length) {
			view.message = "No NIH project lists a paper on these terms in these years.";
			return view;
		}

		var span = d3.range(chosen.startYear || d3.min(years), (chosen.endYear || d3.max(years)) + 1);

		view.formatAxis = share ? function (v) { return d3.format("~g")(v) + "%"; } : util.formatDollars;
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
		elements.notes.innerHTML = "";

		var notes = [measure.dollars ? measure.note + (options().includeNarrower ? " and its narrower terms." : ", not on its narrower terms.") : measure.note];

		if (measure.dollars) {
			notes.push(DOLLARS_NOTE);
		}

		if (options().majorOnly) {
			notes.push(
				"Major topic only: a paper counts only when the term, or a narrower one, is one of its main subjects as marked by NLM's indexers, " +
				(measure.dollars
					? "not when it is only mentioned. For dollars, a paper's cancer terms are only its major topics, for the term and for the split alike."
					: "not when it is only mentioned. The totals behind the shares and the growth index are counted the same way.")
			);
		}

		if (view.baseYear !== null) {
			notes[0] = notes[0].replace("the base year", "the base year (" + view.baseYear + ")");
		}

		var years = view.series.length ? view.series[0].values.map(function (d) { return d.year; }) : [];

		if (!measure.dollars && state.provisionalFrom !== null && years.length && state.provisionalFrom <= years[years.length - 1]) {
			notes.push(
				"From " + state.provisionalFrom + " on, the numbers are provisional (dashed lines): " +
				"many recent papers are not indexed with MeSH terms yet, so their counts will still rise. " +
				"Shares are affected less, since they are taken of indexed papers only."
			);
		}

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.notes.appendChild(item);
		});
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
			var provisional = state.provisionalFrom !== null && year >= state.provisionalFrom;

			addCell(row, "td", view.fiscal ? "FY" + year : year + (provisional ? " (provisional)" : ""));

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
			addCell(footer, "td", measure === "dollars" ? "Total" : "All years");

			series.forEach(function (s) {
				if (measure === "dollars") {
					addCell(footer, "td", util.formatDollars(s.total));
					return;
				}

				var whole = d3.sum(s.counts, function (d) { return state.nihDollars[d.year] || 0; });
				addCell(footer, "td", whole ? util.formatPercent((100 * s.total) / whole) : "–");
			});
		}

		// Totals: papers over the range, or the share over the whole range.
		if (measure === "papers" || measure === "share-all" || measure === "share-cancer") {
			var total = table.createTFoot().insertRow();
			addCell(total, "td", measure === "papers" ? "Total" : "All years");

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

		picker.setTerms(
			params.getAll("term")
				.filter(function (ui) { return /^D\d+$/.test(ui); })
				.map(function (ui) { return {ui: ui, name: ui}; })
		);

		elements.measure.value = MEASURES[params.get("measure")] ? params.get("measure") : "papers";
		elements.baseYear.value = params.get("base") || "";
		elements.includeNarrower.checked = params.get("narrower") !== "0";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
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

	// ---- Helpers ----

	function showMessage(text, isError) {
		util.showMessage(elements.message, text, isError);
	}

	start();
})();
