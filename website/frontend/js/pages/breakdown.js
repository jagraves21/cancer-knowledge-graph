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
 * "What drove the change" compares two periods: how much each part's
 * yearly papers (or share of the term) changed, in fractional counts, so
 * the bars add up exactly to the term's own change.
 *
 * The view is kept in the address bar
 * (breakdown.html?term=D009371&counting=full&measure=share&major=1&from=2000&to=2020&earlier=2010-2014&recent=2020-2024).
 * Without a term, the page starts at the top of the cancer tree. With
 * several, it shows the marked one, and a subterm that is broken down becomes the
 * temporary one (term-picker.js). A link can end with a section to open there,
 * such as #drivers-panel.
 */

(function () {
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
		title: document.getElementById("page-title"),
		message: document.getElementById("message"),
		yearError: document.getElementById("year-error"),
		driversYearError: document.getElementById("drivers-year-error"),
		legend: document.getElementById("legend"),
		chart: document.getElementById("chart"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		tableTitle: document.getElementById("table-title"),
		driversSection: document.getElementById("drivers-panel"),
		earlierStart: document.getElementById("earlier-start"),
		earlierEnd: document.getElementById("earlier-end"),
		recentStart: document.getElementById("recent-start"),
		recentEnd: document.getElementById("recent-end"),
		driversSummary: document.getElementById("drivers-summary"),
		driversChart: document.getElementById("drivers-chart"),
		driversNotes: document.getElementById("drivers-notes"),
	};

	// Years in each default period.
	var PERIOD_YEARS = 5;

	var state = {
		term: nav.topTerm, // {ui, name}
		result: null, // the last subterm-counts response
		provisionalFrom: null,
	};

	// One term at a time: the marked one is broken down.
	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		marks: true,
		onChange: function (moved) {
			if (moved) {
				state.term = picker.current();
				refresh();
			} else {
				writeAddress();
			}
		},
	});

	// Both sections draw the same answer.
	var breakdown = panel.create(document.getElementById("breakdown-panel"), {
		label: "Papers by Subterm",
		data: "PubMed Data",
		render: render,
		onError: nameUnknown,
	});
	var drivers = panel.create(elements.driversSection, {
		label: "What Drove the Change",
		data: "PubMed Data",
		render: renderDrivers,
	});
	var updateFilters = layout.filters();

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();
		bindEvents();
		util.onRedraw(redrawAll);
		util.checkStores(elements.message);
		loadProvisional();
		cautions.loadTerms(redrawAll);
		var anchor = window.location.hash.slice(1); // Before writeAddress drops it.
		refresh();
		layout.scrollToSection(anchor);
	}

	function bindEvents() {
		elements.counting.addEventListener("change", redraw);
		elements.measure.addEventListener("change", redraw);
		elements.majorOnly.addEventListener("change", refresh);
		elements.startYear.addEventListener("change", refresh);
		elements.endYear.addEventListener("change", refresh);

		[elements.earlierStart, elements.earlierEnd, elements.recentStart, elements.recentEnd].forEach(function (input) {
			input.addEventListener("change", function () {
				writeAddress();
				drivers.redraw();
			});
		});
	}

	// Which years are provisional does not depend on the term.
	async function loadProvisional() {
		try {
			var body = await api.papersPerYear(false);
		} catch (error) {
			return; // The breakdown still works; the newest years are just not marked.
		}

		state.provisionalFrom = body.provisional_from;
		redrawAll();
	}

	// ---- Loading ----

	function setTerm(term) {
		picker.show(term);
		state.term = picker.current();
		refresh();
	}

	function options() {
		return {
			counting: COUNTING[elements.counting.value] ? elements.counting.value : "fractional",
			measure: elements.measure.value === "share" ? "share" : "papers",
			majorOnly: elements.majorOnly.checked,
			startYear: util.parseYear(elements.startYear.value),
			endYear: util.parseYear(elements.endYear.value),
			earlier: [util.parseYear(elements.earlierStart.value), util.parseYear(elements.earlierEnd.value)],
			recent: [util.parseYear(elements.recentStart.value), util.parseYear(elements.recentEnd.value)],
		};
	}

	function refresh() {
		writeAddress();
		renderBreadcrumb();
		showTerm();
		panel.show(elements.message, null);

		if (!util.checkYears(elements.yearError, [[elements.startYear, elements.endYear]])) {
			return;
		}

		var ui = state.term.ui;
		var chosen = options();

		breakdown.load(function () {
			var answer = api.subtermCounts(ui, chosen);

			elements.driversSection.hidden = false;
			drivers.load(function () { return answer; }, keep);

			return answer;
		}, keep);
	}

	function keep(body) {
		state.term = body.term;
		state.result = body;
		picker.setNames([body.term]);
		showTerm();
		renderBreadcrumb();
	}

	// The first section says what went wrong, for both. A term that could not be loaded is shown by its ID.
	function nameUnknown() {
		elements.driversSection.hidden = true;

		if (!state.term.name) {
			state.term = {ui: state.term.ui, name: state.term.ui};
			picker.setNames([state.term]);
			showTerm();
			renderBreadcrumb();
		}
	}

	// The counting or measure changed: the counts are the same, only the view changes.
	function redraw() {
		writeAddress();
		redrawAll();
	}

	function redrawAll() {
		breakdown.redraw();
		drivers.redraw();
	}

	// The page title.
	function showTerm() {
		util.showTerm(elements.title, state.term, "Breakdown");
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
		current.textContent = state.term.name || "Loading Term…";
		list.appendChild(current);

		elements.breadcrumb.innerHTML = "";
		elements.breadcrumb.appendChild(list);
	}

	// A button that shows a term, broken down if it has subterms.
	function termButton(term, text) {
		var button = document.createElement("button");
		button.type = "button";
		button.className = "link";
		button.textContent = text;
		button.title = (term.has_subterms === false ? "Show " : "Break Down ") + term.name;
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
		var chosen = options();

		elements.driversSection.hidden = !result.counts.length;

		if (!result.counts.length) {
			breakdown.empty("No papers for " + result.term.name + " in this range.");
			return;
		}

		if (!result.subterm_count) {
			panel.show(elements.message, {
				kind: "info",
				text: result.term.name + " has no subterms in MeSH, so all its papers are shown as Unspecified.",
			});
		} else {
			panel.show(elements.message, null);
		}

		var termCounts = result.counts;
		var share = chosen.measure === "share";
		var list = parts(result);
		var years = termCounts.map(function (item) { return item.year; });
		var found = cautions.find([
			cautions.added([result.term].concat(result.subterms), years, {narrower: true}),
			cautions.indexing(years),
		]);

		function valueOf(item, index) {
			var value = chosen.counting === "full" ? item.papers : item.fractional;

			if (!share) {
				return value;
			}

			return termCounts[index].papers ? (100 * value) / termCounts[index].papers : null;
		}

		var formatAxis = share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g");
		var formatValue = share ? util.formatPercent : (chosen.counting === "full" ? d3.format(",d") : d3.format(",.1~f"));
		var yLabel = share ? "% of " + result.term.name + " Papers" : "Papers per Year";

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
				marks: cautions.marks(found),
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
				marks: cautions.marks(found),
				reference: share ? null : {
					name: "All " + result.term.name,
					values: termCounts.map(function (item) { return {year: item.year, value: item.papers}; }),
				},
			});
		}

		renderLegend(list, chosen);
		renderNotes(result, chosen, found);
		renderTable(result);
	}

	// ---- What drove the change: two periods compared ----

	// The default periods: the newest PERIOD_YEARS settled (not provisional)
	// years, and the PERIOD_YEARS before them, within the years shown.
	function defaultPeriods(years) {
		var first = years[0];
		var last = years[years.length - 1];

		if (state.provisionalFrom !== null && state.provisionalFrom - 1 >= first) {
			last = Math.min(last, state.provisionalFrom - 1);
		}

		var span = last - first + 1;

		if (span < 2) {
			return null;
		}

		// With fewer than two full periods of years, split what there is in two.
		var size = Math.min(PERIOD_YEARS, Math.floor(span / 2));

		return {
			earlier: [last - 2 * size + 1, last - size],
			recent: [last - size + 1, last],
		};
	}

	// The periods to compare: the ones typed in, or else the defaults.
	function choosePeriods(years, chosen) {
		var defaults = defaultPeriods(years);
		var earlier = [chosen.earlier[0], chosen.earlier[1]];
		var recent = [chosen.recent[0], chosen.recent[1]];

		if (!defaults && (earlier.indexOf(null) !== -1 || recent.indexOf(null) !== -1)) {
			return {message: "There are too few years shown to compare two periods."};
		}

		[0, 1].forEach(function (i) {
			earlier[i] = earlier[i] !== null ? earlier[i] : defaults.earlier[i];
			recent[i] = recent[i] !== null ? recent[i] : defaults.recent[i];
		});

		var first = years[0];
		var last = years[years.length - 1];
		var all = earlier.concat(recent);

		if (all.some(function (year) { return year < first || year > last; })) {
			return {message: "Choose periods within the years shown, " + first + " to " + last + ".", wrongYears: true};
		}

		if (earlier[0] > earlier[1] || recent[0] > recent[1]) {
			return {message: "Each period's first year must come before its last year.", wrongYears: true};
		}

		return {earlier: earlier, recent: recent};
	}

	function renderDrivers() {
		var result = state.result;

		if (!result.counts.length) {
			return; // The section is hidden.
		}

		var chosen = options();
		var years = result.counts.map(function (item) { return item.year; });
		var periods = choosePeriods(years, chosen);
		var share = chosen.measure === "share";

		elements.driversYearError.textContent = periods.wrongYears ? periods.message : "";

		[["earlierStart", 0, "earlier"], ["earlierEnd", 1, "earlier"], ["recentStart", 0, "recent"], ["recentEnd", 1, "recent"]].forEach(function (field) {
			elements[field[0]].placeholder = periods[field[2]] ? String(periods[field[2]][field[1]]) : "auto";
		});

		if (periods.message) {
			drivers.empty(periods.wrongYears ? "Change the years above to compare two periods." : periods.message);
			return;
		}

		function inPeriod(period) {
			return function (item) { return item.year >= period[0] && item.year <= period[1]; };
		}

		function sum(counts, period, field) {
			return d3.sum(counts.filter(inPeriod(period)), function (item) { return item[field]; });
		}

		var earlierYears = periods.earlier[1] - periods.earlier[0] + 1;
		var recentYears = periods.recent[1] - periods.recent[0] + 1;
		var termEarlier = sum(result.counts, periods.earlier, "papers");
		var termRecent = sum(result.counts, periods.recent, "papers");
		var termChange = termRecent / recentYears - termEarlier / earlierYears;
		var label = function (period) { return period[0] === period[1] ? String(period[0]) : period[0] + "–" + period[1]; };
		var name = result.term.name;

		if (share && (!termEarlier || !termRecent)) {
			drivers.empty(name + " has no papers in one of the periods, so there are no shares to compare.");
			return;
		}

		var rows = parts(result).map(function (part) {
			var earlier = sum(part.series.counts, periods.earlier, "fractional");
			var recent = sum(part.series.counts, periods.recent, "fractional");
			var value = share
				? 100 * (recent / termRecent - earlier / termEarlier)
				: recent / recentYears - earlier / earlierYears;
			var text = Math.abs(value) < 0.05
				? "0"
				: (share ? d3.format("+.2~f")(value) + " pts" : d3.format("+,.1~f")(value));

			// A part's piece of the term's change, when there is a change to share out.
			if (!share && Math.abs(termChange) >= 0.5 && text !== "0") {
				text += " (" + d3.format(".0%")(value / termChange) + ")";
			}

			return {name: part.series.name, color: part.color, value: value, label: text};
		});

		rows.sort(function (a, b) { return b.value - a.value; });

		if (share) {
			elements.driversSummary.textContent =
				"How each part's share of " + name + " papers changed from " + label(periods.earlier) +
				" to " + label(periods.recent) + ", in percentage points. The changes add up to zero: one part's gain is another's loss.";
		} else {
			var averageEarlier = termEarlier / earlierYears;
			var averageRecent = termRecent / recentYears;
			var percent = averageEarlier ? " (" + d3.format("+.0%")(termChange / averageEarlier) + ")" : "";

			elements.driversSummary.textContent =
				name + " averaged " + d3.format(",.0f")(averageEarlier) + " papers a year in " + label(periods.earlier) +
				" and " + d3.format(",.0f")(averageRecent) + " in " + label(periods.recent) + ", a change of " +
				d3.format("+,.0f")(termChange) + " a year" + percent + ". Each bar is one part's change; together they add up to it.";
		}

		barChart.draw(elements.driversChart, rows, {
			formatAxis: share ? function (v) { return d3.format("+~g")(v) + " pts"; } : d3.format("+,~g"),
			label: "Change by subterm of " + name + " from " + label(periods.earlier) + " to " + label(periods.recent),
		});

		var notes = [
			"The bars use fractional counting whichever counting is chosen above, so a paper in several subterms is split between them and the bars add up exactly to the change in " + name + ".",
			share
				? "Shares are of all " + name + " papers in each period."
				: "Changes are in average papers a year, so periods of different lengths compare fairly. The percentage is each part's piece of the total change; a part that moved against the total has a negative piece.",
		];

		if (!chosen.earlier.concat(chosen.recent).some(function (year) { return year !== null; })) {
			notes.push("By default the periods are the newest " + PERIOD_YEARS + " years that are not provisional, and the " + PERIOD_YEARS + " before them. Type years above to compare others.");
		}

		cautions.show(drivers, cautions.find([
			cautions.added([result.term].concat(result.subterms), [periods.earlier[0], periods.recent[1]], {narrower: true}),
		]), notes);
		panel.notes(elements.driversNotes, notes);
	}

	// One entry per part; clicking a subterm shows it.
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

			if (part.series.ui) {
				item.appendChild(termButton(part.series, part.series.name));
			} else {
				var name = document.createElement("span");
				name.textContent = part.series.name;
				item.appendChild(name);
			}

			elements.legend.appendChild(item);
		});
	}

	function renderNotes(result, chosen, found) {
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
			notes.push("Major Topic Only: a paper counts only through terms that are among its main subjects, as marked by NLM's indexers.");
		}

		var years = result.counts.map(function (item) { return item.year; });

		if (state.provisionalFrom !== null && years.length && state.provisionalFrom <= years[years.length - 1]) {
			notes.push(
				"From " + state.provisionalFrom + " on, the numbers are provisional (shaded): " +
				"many recent papers are not indexed with MeSH terms yet, so their counts will still rise."
			);
		}

		cautions.show(breakdown, found, notes);
		panel.notes(elements.notes, notes);
	}

	// One row per part, over the whole range, with a button to go further.
	function renderTable(result) {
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
			name.append(" ", series.ui ? termButton(series, series.name) : series.name);
			row.appendChild(name);

			addCell(row, "td", util.formatNumber(series.total));
			addCell(row, "td", d3.format(",.1~f")(series.fractional_total));
			addCell(row, "td", result.total ? util.formatPercent((100 * series.fractional_total) / result.total) : "–");

			var actions = document.createElement("td");
			actions.className = "actions";

			if (series.ui && series.has_subterms) {
				actions.appendChild(termButton(series, "Break Down"));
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

		// The name arrives with the first answer.
		picker.read();
		state.term = picker.current();

		elements.counting.value = COUNTING[params.get("counting")] ? params.get("counting") : "fractional";
		elements.measure.value = params.get("measure") === "share" ? "share" : "papers";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";

		[["earlier", elements.earlierStart, elements.earlierEnd], ["recent", elements.recentStart, elements.recentEnd]].forEach(function (period) {
			var match = /^(\d{4})-(\d{4})$/.exec(params.get(period[0]) || "");
			period[1].value = match ? match[1] : "";
			period[2].value = match ? match[2] : "";
		});

		updateFilters();
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		picker.write(params);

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

		// A period goes in the address only when both its years were typed.
		[["earlier", chosen.earlier], ["recent", chosen.recent]].forEach(function (period) {
			if (period[1][0] !== null && period[1][1] !== null) {
				params.set(period[0], period[1][0] + "-" + period[1][1]);
			}
		});

		nav.writeAddress(params);

		// The navigation links carry the term to the other pages.
		nav.render(elements.nav, "breakdown");
	}

	addressTerms.check(elements.message, start);
})();
