/*
 * The PubMed page: search for cancer terms, pick up to eight, and see
 * papers per year for each as a chart and a table.
 *
 * The chosen terms and options are kept in the address bar
 * (?term=D008175&term=D001943&narrower=0&from=2000&to=2020), so a view
 * can be bookmarked or shared and survives a reload.
 */

(function () {
	// Eight line colors (--series-1 to --series-8 in style.css).
	var MAX_TERMS = 8;
	var SEARCH_DELAY_MS = 250;

	var elements = {
		dataNote: document.getElementById("data-note"),
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		selected: document.getElementById("selected-terms"),
		includeNarrower: document.getElementById("include-narrower"),
		startYear: document.getElementById("start-year"),
		endYear: document.getElementById("end-year"),
		message: document.getElementById("message"),
		chart: document.getElementById("chart"),
		chartSection: document.querySelector(".chart-section"),
		table: document.getElementById("table"),
		tableSection: document.querySelector(".table-section"),
	};

	// Each chosen term keeps its color slot until it is removed, so removing
	// one term never repaints the others.
	var state = {
		terms: [], // [{ui, name, slot}]
		result: null, // the last publications-per-year response
		sampleRate: null,
	};

	var searchTimer = null;
	var searchNumber = 0;
	var loadNumber = 0;

	// ---- Start up ----

	function start() {
		readAddress();
		bindEvents();
		showDataNote();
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

		elements.includeNarrower.addEventListener("change", refresh);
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

	// ---- Data note: what the numbers come from ----

	async function showDataNote() {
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
					return stores[name] ? name + " (" + stores[name].error + ")" : name + " (not configured)";
				}).join("; "),
				true
			);
			return;
		}

		var pubmed = stores.pubmed.info || {};
		var mesh = stores.mesh.info || {};
		var parts = [];

		if (pubmed.sample_rate) {
			state.sampleRate = pubmed.sample_rate;
			parts.push(
				"A " + formatPercent(pubmed.sample_rate) + " sample of PubMed: counts are sample counts, " +
				"so multiply by about " + formatNumber(Math.round(1 / pubmed.sample_rate)) + " for all of PubMed."
			);
		} else {
			parts.push("All of PubMed.");
		}

		if (pubmed.articles) {
			parts.push(formatNumber(pubmed.articles) + " papers" +
				(pubmed.min_year ? ", " + pubmed.min_year + " to " + pubmed.max_year : "") + ".");
		}

		if (mesh.mesh_year) {
			parts.push("MeSH " + mesh.mesh_year + ".");
		}

		elements.dataNote.textContent = parts.join(" ");
		elements.dataNote.hidden = false;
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
			includeNarrower: elements.includeNarrower.checked,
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

		if (body.start_year === null) {
			showMessage("No papers for these terms in this range.");
		} else {
			showMessage("");
		}
	}

	// ---- Chart and table ----

	function render() {
		var series = [];

		if (state.result) {
			series = state.result.series.map(function (s) {
				var term = state.terms.find(function (t) { return t.ui === s.ui; });

				return {
					ui: s.ui,
					name: s.name,
					total: s.total,
					color: colorFor(term ? term.slot : 1),
					counts: s.counts,
				};
			});
		}

		// Nothing to show yet: hide the empty chart and table.
		var empty = !series.length || !series[0].counts.length;
		elements.chartSection.hidden = empty;
		elements.tableSection.hidden = empty;

		var yLabel = state.sampleRate ? "Papers per year (sample)" : "Papers per year";
		chart.draw(elements.chart, series, {yLabel: yLabel});
		renderTable(series);
	}

	function renderTable(series) {
		elements.table.innerHTML = "";

		if (!series.length || !series[0].counts.length) {
			return;
		}

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		addCell(head, "th", "Year");
		series.forEach(function (s) {
			addCell(head, "th", s.name);
		});

		var body = table.createTBody();

		// Newest year first.
		for (var i = series[0].counts.length - 1; i >= 0; i--) {
			var row = body.insertRow();
			addCell(row, "td", String(series[0].counts[i].year));

			series.forEach(function (s) {
				addCell(row, "td", formatNumber(s.counts[i].papers));
			});
		}

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "Total");
		series.forEach(function (s) {
			addCell(total, "td", formatNumber(s.total));
		});

		elements.table.appendChild(table);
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

		elements.includeNarrower.checked = params.get("narrower") !== "0";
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

		if (chosen.startYear) {
			params.set("from", String(chosen.startYear));
		}

		if (chosen.endYear) {
			params.set("to", String(chosen.endYear));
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

	function formatNumber(value) {
		return Number(value).toLocaleString("en-US");
	}

	function formatPercent(rate) {
		return Number((rate * 100).toPrecision(3)) + "%";
	}

	start();
})();
