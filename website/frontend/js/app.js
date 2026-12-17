/*
 * The PubMed page: search for cancer terms, pick up to eight, and see
 * papers per year for each as a chart and a table.
 *
 * The measure turns the counts into something comparable across years:
 * a share of all papers or of cancer papers that year, or a growth index
 * against a base year. The denominators come from papers-per-year, which
 * is loaded once, since it does not depend on the terms.
 *
 * The chosen terms and options are kept in the address bar
 * (?term=D008175&term=D001943&narrower=0&major=1&from=2000&to=2020&measure=index&base=2000),
 * so a view can be bookmarked or shared and survives a reload.
 */

(function () {
	// Eight line colors (--series-1 to --series-8 in style.css).
	var MAX_TERMS = 8;
	var SEARCH_DELAY_MS = 250;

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
	};

	var REFERENCE_NAME = "All indexed papers";

	var elements = {
		apiDocs: document.getElementById("api-docs"),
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

	// Each chosen term keeps its color slot until it is removed, so removing
	// one term never repaints the others.
	var state = {
		terms: [], // [{ui, name, slot}]
		result: null, // the last publications-per-year response
		totals: null, // year -> {papers, indexed_papers, cancer_papers}, from papers-per-year, for the current major-topic setting
		totalsCache: {}, // "true" / "false" (major topics only) -> totals, so switching back needs no request
		totalsError: null, // why the totals could not be loaded
		provisionalFrom: null, // first provisional year in the database
	};

	var searchTimer = null;
	var searchNumber = 0;
	var loadNumber = 0;

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();
		bindEvents();
		checkStores();
		loadTotals(options().majorOnly);
		refresh();
	}

	function bindEvents() {
		elements.search.addEventListener("input", function () {
			clearTimeout(searchTimer);
			searchTimer = setTimeout(runSearch, SEARCH_DELAY_MS);
		});

		elements.search.addEventListener("focus", function () {
			if (elements.search.value.trim()) {
				runSearch();
			}
		});

		elements.search.addEventListener("keydown", function (event) {
			if (event.key === "Escape") {
				hideResults();
			} else if (event.key === "ArrowDown") {
				var first = elements.results.querySelector("button:not([disabled])");

				if (first) {
					event.preventDefault();
					first.focus();
				}
			}
		});

		elements.results.addEventListener("keydown", function (event) {
			var buttons = Array.from(elements.results.querySelectorAll("button:not([disabled])"));
			var index = buttons.indexOf(document.activeElement);

			if (event.key === "ArrowDown" && index < buttons.length - 1) {
				event.preventDefault();
				buttons[index + 1].focus();
			} else if (event.key === "ArrowUp") {
				event.preventDefault();
				(index > 0 ? buttons[index - 1] : elements.search).focus();
			} else if (event.key === "Escape") {
				hideResults();
				elements.search.focus();
			}
		});

		document.addEventListener("click", function (event) {
			if (!event.target.closest(".search")) {
				hideResults();
			}
		});

		elements.measure.addEventListener("change", redraw);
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

		// Redraw the chart when the window size or the light/dark setting changes.
		var resizeTimer = null;

		window.addEventListener("resize", function () {
			clearTimeout(resizeTimer);
			resizeTimer = setTimeout(render, 150);
		});

		window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
	}

	// ---- Check that the server has its data ----

	async function checkStores() {
		try {
			var status = await api.getStatus();
		} catch (error) {
			showMessage("Could not reach the server: " + error.message, true);
			return;
		}

		var stores = {};

		status.stores.forEach(function (store) {
			stores[store.name] = store;
		});

		var missing = ["pubmed", "mesh"].filter(function (name) {
			return !stores[name] || !stores[name].available;
		});

		if (missing.length) {
			showMessage(
				"The server is missing data: " +
				missing.map(function (name) {
					return stores[name] ? name : name + " (not configured)";
				}).join(", ") + ".",
				true
			);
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

	// ---- Search ----

	async function runSearch() {
		var text = elements.search.value.trim();

		if (!text) {
			hideResults();
			return;
		}

		var number = ++searchNumber;

		try {
			var body = await api.searchTerms(text, 20);
		} catch (error) {
			showMessage("Search failed: " + error.message, true);
			return;
		}

		// Ignore answers to older searches that arrive late.
		if (number !== searchNumber) {
			return;
		}

		showResults(body.terms);
	}

	function showResults(terms) {
		elements.results.innerHTML = "";

		if (!terms.length) {
			var empty = document.createElement("li");
			empty.className = "empty";
			empty.textContent = "No cancer terms match.";
			elements.results.appendChild(empty);
		}

		terms.forEach(function (term) {
			var item = document.createElement("li");
			var button = document.createElement("button");
			var name = document.createElement("span");
			var count = document.createElement("span");
			var chosen = isChosen(term.ui);

			button.type = "button";
			button.disabled = chosen;
			name.textContent = term.name + (chosen ? " (chosen)" : "");
			count.className = "count";
			count.textContent = formatNumber(term.papers) + " papers";

			button.appendChild(name);
			button.appendChild(count);
			button.addEventListener("click", function () {
				addTerm(term);
			});

			item.appendChild(button);
			elements.results.appendChild(item);
		});

		elements.results.hidden = false;
	}

	function hideResults() {
		elements.results.hidden = true;
	}

	// ---- Chosen terms ----

	function isChosen(ui) {
		return state.terms.some(function (term) { return term.ui === ui; });
	}

	function freeSlot() {
		for (var slot = 1; slot <= MAX_TERMS; slot++) {
			var used = state.terms.some(function (term) { return term.slot === slot; });

			if (!used) {
				return slot;
			}
		}

		return null;
	}

	function addTerm(term) {
		hideResults();
		elements.search.value = "";

		if (isChosen(term.ui)) {
			return;
		}

		var slot = freeSlot();

		if (slot === null) {
			showMessage("You can compare up to " + MAX_TERMS + " terms. Remove one to add another.", true);
			return;
		}

		state.terms.push({ui: term.ui, name: term.name, slot: slot});
		refresh();
	}

	function removeTerm(ui) {
		state.terms = state.terms.filter(function (term) { return term.ui !== ui; });
		refresh();
	}

	function colorFor(slot) {
		return getComputedStyle(document.documentElement).getPropertyValue("--series-" + slot).trim();
	}

	function renderChips() {
		elements.selected.innerHTML = "";

		state.terms.forEach(function (term) {
			var item = document.createElement("li");
			var swatch = document.createElement("span");
			var name = document.createElement("span");
			var remove = document.createElement("button");

			item.className = "chip";
			swatch.className = "swatch";
			swatch.style.background = colorFor(term.slot);
			name.textContent = term.name;
			remove.type = "button";
			remove.textContent = "×";
			remove.title = "Remove " + term.name;
			remove.setAttribute("aria-label", "Remove " + term.name);
			remove.addEventListener("click", function () {
				removeTerm(term.ui);
			});

			item.appendChild(swatch);
			item.appendChild(name);
			item.appendChild(remove);
			elements.selected.appendChild(item);
		});
	}

	// ---- Loading counts ----

	function options() {
		return {
			measure: MEASURES[elements.measure.value] ? elements.measure.value : "papers",
			baseYear: parseYear(elements.baseYear.value),
			includeNarrower: elements.includeNarrower.checked,
			majorOnly: elements.majorOnly.checked,
			startYear: parseYear(elements.startYear.value),
			endYear: parseYear(elements.endYear.value),
		};
	}

	async function refresh() {
		writeAddress();
		renderChips();

		if (!state.terms.length) {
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
				state.terms.map(function (term) { return term.ui; }),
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
		body.series.forEach(function (series) {
			state.terms.forEach(function (term) {
				if (term.ui === series.ui) {
					term.name = series.name;
				}
			});
		});

		state.result = body;
		renderChips();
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

		chart.draw(elements.chart, view.series, {
			yLabel: measure.label,
			formatAxis: view.formatAxis,
			formatValue: view.formatValue,
			provisionalFrom: state.provisionalFrom,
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
			view.formatValue = formatPercent;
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
			var term = state.terms.find(function (t) { return t.ui === s.ui; });

			return {
				ui: s.ui,
				name: s.name,
				total: s.total,
				color: colorFor(term ? term.slot : 1),
				counts: s.counts,
				values: s.counts.map(function (d) {
					return {year: d.year, value: valueOf(d, s)};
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

		var notes = [measure.note];

		if (options().majorOnly) {
			notes.push(
				"Major topic only: a paper counts only when the term, or a narrower one, is one of its main subjects as marked by NLM's indexers, " +
				"not when it is only mentioned. The totals behind the shares and the growth index are counted the same way."
			);
		}

		if (view.baseYear !== null) {
			notes[0] = notes[0].replace("the base year", "the base year (" + view.baseYear + ")");
		}

		var years = view.series.length ? view.series[0].values.map(function (d) { return d.year; }) : [];

		if (state.provisionalFrom !== null && years.length && state.provisionalFrom <= years[years.length - 1]) {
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

		addCell(head, "th", "Year");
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

			addCell(row, "td", year + (provisional ? " (provisional)" : ""));

			series.forEach(function (s) {
				addCell(row, "td", formatCell(s.values[i].value, view));
			});

			if (view.reference) {
				addCell(row, "td", formatCell(view.reference.values[i].value, view));
			}
		}

		// Totals: papers over the range, or the share over the whole range.
		if (measure === "papers" || measure === "share-all" || measure === "share-cancer") {
			var total = table.createTFoot().insertRow();
			addCell(total, "td", measure === "papers" ? "Total" : "All years");

			series.forEach(function (s) {
				if (measure === "papers") {
					addCell(total, "td", formatNumber(s.total));
					return;
				}

				var field = measure === "share-all" ? "indexed_papers" : "cancer_papers";
				var denominator = d3.sum(s.counts, function (d) {
					return state.totals[d.year] ? state.totals[d.year][field] : 0;
				});

				addCell(total, "td", denominator ? formatPercent((100 * s.total) / denominator) : "–");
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

		params.getAll("term").slice(0, MAX_TERMS).forEach(function (ui, index) {
			if (/^D\d+$/.test(ui) && !isChosen(ui)) {
				state.terms.push({ui: ui, name: ui, slot: index + 1});
			}
		});

		elements.measure.value = MEASURES[params.get("measure")] ? params.get("measure") : "papers";
		elements.baseYear.value = params.get("base") || "";
		elements.includeNarrower.checked = params.get("narrower") !== "0";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
	}

	function writeAddress() {
		var params = new URLSearchParams();

		state.terms.forEach(function (term) {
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
	}

	// ---- Helpers ----

	function showMessage(text, isError) {
		elements.message.textContent = text;
		elements.message.classList.toggle("error", Boolean(isError));
	}

	function parseYear(text) {
		var year = parseInt(text, 10);
		return year >= 1000 && year <= 9999 ? year : null;
	}

	// Shares can be small (a rare cancer is a tiny part of PubMed): three significant digits.
	function formatPercent(value) {
		return (value === 0 ? "0" : d3.format(".3r")(value)) + "%";
	}

	function formatNumber(value) {
		return Number(value).toLocaleString("en-US");
	}

	start();
})();
