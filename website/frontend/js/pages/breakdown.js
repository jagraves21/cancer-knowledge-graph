/*
 * The Breakdown page: pick a cancer term and see its papers per year
 * split by its direct subterms in the MeSH tree. Clicking a subterm
 * breaks it down in turn; the breadcrumb goes back up.
 *
 * Two ways to count (subterm-counts returns both):
 *   fractional  a paper in k subterms counts 1/k toward each, so the
 *               subterms and "Unspecified" add up to the term: drawn as a
 *               stacked area.
 *   full        a paper counts in every subterm it is in, so subterms add
 *               up to more than the term: drawn as lines, never stacked,
 *               with the term as a gray line.
 *
 * The view is kept in the address bar
 * (breakdown.html?term=D009371&counting=full&measure=share&major=1&from=2000&to=2020).
 * Without a term, the page starts at the top of the cancer tree.
 */

(function () {
	var TOP_TERM = {ui: "D009369", name: "Neoplasms"};

	var COUNTING = {
		"fractional": "Fractional counting: a paper in several subterms is split evenly between them, so the subterms and Unspecified add up to the term. This shows which part of the term is growing.",
		"full": "Full counting: a paper counts once in every subterm it is in, so each line is that subterm's real count within this term, and together they add up to more than the term (the gray line). The lines are therefore never stacked.",
	};

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		breadcrumb: document.getElementById("breadcrumb"),
		counting: document.getElementById("counting"),
		measure: document.getElementById("measure"),
		majorOnly: document.getElementById("major-only"),
		startYear: document.getElementById("start-year"),
		endYear: document.getElementById("end-year"),
		message: document.getElementById("message"),
		legend: document.getElementById("legend"),
		chart: document.getElementById("chart"),
		chartSection: document.querySelector(".chart-section"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		tableTitle: document.getElementById("table-title"),
		tableSection: document.querySelector(".table-section"),
	};

	var state = {
		term: TOP_TERM, // {ui, name}
		result: null, // the last subterm-counts response
		provisionalFrom: null,
	};

	var loadNumber = 0;

	// One term at a time: choosing a term breaks it down.
	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		max: 1,
		onChange: function (terms) {
			if (terms.length) {
				setTerm(terms[0]);
			}
		},
		onError: function (text) { showMessage(text, true); },
	});

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();
		bindEvents();
		util.onRedraw(render);
		checkStores();
		loadProvisional();
		refresh();
	}

	function bindEvents() {
		elements.counting.addEventListener("change", redraw);
		elements.measure.addEventListener("change", redraw);
		elements.majorOnly.addEventListener("change", refresh);
		elements.startYear.addEventListener("change", refresh);
		elements.endYear.addEventListener("change", refresh);
	}

	async function checkStores() {
		var problem = await util.checkStores(["pubmed", "mesh"]);

		if (problem) {
			showMessage(problem, true);
		}
	}

	// Which years are provisional does not depend on the term.
	async function loadProvisional() {
		try {
			var body = await api.papersPerYear(false);
		} catch (error) {
			return; // The breakdown still works; the newest years are just not marked.
		}

		state.provisionalFrom = body.provisional_from;
		render();
	}

	// ---- Loading ----

	function setTerm(term) {
		state.term = {ui: term.ui, name: term.name};
		refresh();
	}

	function options() {
		return {
			counting: COUNTING[elements.counting.value] ? elements.counting.value : "fractional",
			measure: elements.measure.value === "share" ? "share" : "papers",
			majorOnly: elements.majorOnly.checked,
			startYear: util.parseYear(elements.startYear.value),
			endYear: util.parseYear(elements.endYear.value),
		};
	}

	async function refresh() {
		writeAddress();
		renderBreadcrumb();

		var chosen = options();
		var number = ++loadNumber;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			showMessage("The From year is after the To year.", true);
			return;
		}

		showMessage("Loading…");

		try {
			var body = await api.subtermCounts(state.term.ui, chosen);
		} catch (error) {
			if (number === loadNumber) {
				showMessage("Could not load the breakdown: " + error.message, true);
			}

			return;
		}

		// Ignore answers to older requests that arrive late.
		if (number !== loadNumber) {
			return;
		}

		state.term = body.term;
		state.result = body;
		picker.setNames([body.term]);
		renderBreadcrumb();
		render();
	}

	// The counting or measure changed: the counts are the same, only the view changes.
	function redraw() {
		writeAddress();
		render();
	}

	// ---- Breadcrumb: the term's place in the tree ----

	function renderBreadcrumb() {
		var list = document.createElement("ol");
		var ancestors = state.result && state.result.term.ui === state.term.ui ? state.result.ancestors : [];

		ancestors.forEach(function (term) {
			var item = document.createElement("li");
			item.appendChild(termButton(term, term.name));
			list.appendChild(item);
		});

		var current = document.createElement("li");
		current.setAttribute("aria-current", "page");
		current.textContent = state.term.name;
		list.appendChild(current);

		elements.breadcrumb.innerHTML = "";
		elements.breadcrumb.appendChild(list);
	}

	// A button that breaks a term down.
	function termButton(term, text) {
		var button = document.createElement("button");
		button.type = "button";
		button.className = "link";
		button.textContent = text;
		button.title = "Break down " + term.name;
		button.addEventListener("click", function () {
			setTerm(term);
		});

		return button;
	}

	// ---- Chart, legend, notes and table ----

	// The parts drawn, bottom to top: each subterm, the grouped rest, and Unspecified.
	function parts(result) {
		var list = result.subterms.map(function (series, index) {
			return {series: series, color: util.colorFor(index + 1)};
		});

		if (result.other) {
			list.push({series: result.other, color: util.colorFor(8)});
		}

		list.push({series: result.unspecified, color: null});

		return list;
	}

	function render() {
		var result = state.result;
		var empty = !result || !result.counts.length;

		elements.chartSection.hidden = empty;
		elements.tableSection.hidden = !result;

		if (!result) {
			return;
		}

		var chosen = options();

		if (empty) {
			showMessage("No papers for " + result.term.name + " in this range.");
			lineChart.draw(elements.chart, [], {});
			renderTable(result, chosen);
			return;
		}

		showMessage(
			result.subterm_count
				? ""
				: result.term.name + " has no subterms in MeSH, so all its papers are shown as Unspecified."
		);

		var termCounts = result.counts;
		var share = chosen.measure === "share";
		var list = parts(result);

		function valueOf(item, index) {
			var value = chosen.counting === "full" ? item.papers : item.fractional;

			if (!share) {
				return value;
			}

			return termCounts[index].papers ? (100 * value) / termCounts[index].papers : null;
		}

		var formatAxis = share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g");
		var formatValue = share ? util.formatPercent : (chosen.counting === "full" ? d3.format(",d") : d3.format(",.1~f"));
		var yLabel = share ? "% of " + result.term.name + " papers" : "Papers per year";

		if (chosen.counting === "fractional") {
			stackedChart.draw(elements.chart, list.map(function (part) {
				return {
					name: part.series.name,
					color: part.color,
					values: part.series.counts.map(function (item, index) {
						return {year: item.year, value: valueOf(item, index)};
					}),
				};
			}), {
				yLabel: yLabel,
				formatAxis: formatAxis,
				formatValue: formatValue,
				totalName: result.term.name,
				provisionalFrom: state.provisionalFrom,
			});
		} else {
			// Unspecified is left out of the lines: in full counting the term's own line
			// already shows the whole, and Unspecified is in the table.
			var lines = list.filter(function (part) { return part.color; }).map(function (part) {
				return {
					name: part.series.name,
					color: part.color,
					values: part.series.counts.map(function (item, index) {
						return {year: item.year, value: valueOf(item, index)};
					}),
				};
			});

			lineChart.draw(elements.chart, lines, {
				yLabel: yLabel,
				formatAxis: formatAxis,
				formatValue: formatValue,
				provisionalFrom: state.provisionalFrom,
				reference: share ? null : {
					name: "All " + result.term.name,
					values: termCounts.map(function (item) { return {year: item.year, value: item.papers}; }),
				},
			});
		}

		renderLegend(list, chosen);
		renderNotes(result, chosen);
		renderTable(result, chosen);
	}

	// One entry per part; a subterm with subterms of its own can be broken down.
	function renderLegend(list, chosen) {
		elements.legend.innerHTML = "";

		list.forEach(function (part) {
			// Unspecified is not drawn in full counting.
			if (!part.color && chosen.counting === "full") {
				return;
			}

			var item = document.createElement("li");
			var swatch = document.createElement("span");
			swatch.className = part.color ? "swatch" : "swatch reference";
			swatch.style.background = part.color || null;
			item.appendChild(swatch);

			if (part.series.ui && part.series.has_subterms) {
				item.appendChild(termButton(part.series, part.series.name));
			} else {
				var name = document.createElement("span");
				name.textContent = part.series.name;
				item.appendChild(name);
			}

			elements.legend.appendChild(item);
		});
	}

	function renderNotes(result, chosen) {
		var notes = [COUNTING[chosen.counting]];
		var overlap = result.overlap;

		if (overlap.in_subterms) {
			notes.push(
				util.formatPercent((100 * overlap.in_several) / overlap.in_subterms) +
				" of the papers in a subterm (" + util.formatNumber(overlap.in_several) + " of " +
				util.formatNumber(overlap.in_subterms) + ") are in more than one."
			);
		}

		notes.push(
			"Unspecified papers are indexed with " + result.term.name + " itself but none of its subterms. " +
			"A subterm counts only its papers within " + result.term.name + ": a subterm that also sits elsewhere in MeSH can have more papers on the Trends page."
		);

		if (result.other) {
			notes.push(result.other.name + " are grouped so the chart stays readable; the table lists every subterm drawn.");
		}

		if (chosen.majorOnly) {
			notes.push("Major topic only: a paper counts only through terms that are among its main subjects, as marked by NLM's indexers.");
		}

		var years = result.counts.map(function (item) { return item.year; });

		if (state.provisionalFrom !== null && years.length && state.provisionalFrom <= years[years.length - 1]) {
			notes.push(
				"From " + state.provisionalFrom + " on, the numbers are provisional (shaded): " +
				"many recent papers are not indexed with MeSH terms yet, so their counts will still rise."
			);
		}

		elements.notes.innerHTML = "";

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.notes.appendChild(item);
		});
	}

	// One row per part, over the whole range, with links to go further.
	function renderTable(result, chosen) {
		elements.tableTitle.textContent = "Subterms of " + result.term.name +
			(result.start_year !== null ? ", " + result.start_year + " to " + result.end_year : "");
		elements.table.innerHTML = "";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Subterm", "Papers (Full)", "Papers (Fractional)", "Share of the Term", ""].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		parts(result).forEach(function (part) {
			var series = part.series;
			var row = body.insertRow();
			var name = document.createElement("td");
			var swatch = document.createElement("span");

			swatch.className = part.color ? "swatch" : "swatch reference";
			swatch.style.background = part.color || null;
			name.appendChild(swatch);
			name.appendChild(document.createTextNode(" " + series.name));
			row.appendChild(name);

			addCell(row, "td", util.formatNumber(series.total));
			addCell(row, "td", d3.format(",.1~f")(series.fractional_total));
			addCell(row, "td", result.total ? util.formatPercent((100 * series.fractional_total) / result.total) : "–");

			var actions = document.createElement("td");
			actions.className = "actions";

			if (series.ui) {
				if (series.has_subterms) {
					actions.appendChild(termButton(series, "Break down"));
				}

				var trends = document.createElement("a");
				trends.href = "./?term=" + encodeURIComponent(series.ui);
				trends.textContent = "Trends";
				actions.appendChild(trends);
			}

			row.appendChild(actions);
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", result.total ? "100%" : "–");
		addCell(total, "td", "");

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
		var ui = params.getAll("term").filter(function (value) { return /^D\d+$/.test(value); })[0];

		// The name arrives with the first answer.
		state.term = ui ? {ui: ui, name: ui} : TOP_TERM;
		picker.setTerms([state.term]);

		elements.counting.value = COUNTING[params.get("counting")] ? params.get("counting") : "fractional";
		elements.measure.value = params.get("measure") === "share" ? "share" : "papers";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		params.set("term", state.term.ui);

		if (chosen.counting !== "fractional") {
			params.set("counting", chosen.counting);
		}

		if (chosen.measure !== "papers") {
			params.set("measure", chosen.measure);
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

		history.replaceState(null, "", window.location.pathname + "?" + params.toString());

		// The navigation links carry the term to the other pages.
		nav.render(elements.nav, "breakdown");
	}

	function showMessage(text, isError) {
		util.showMessage(elements.message, text, isError);
	}

	start();
})();
