/*
 * The Profile page: what kind of research one cancer term has.
 *
 * The evidence pipeline: the term's papers per year by kind of research,
 * from MeSH publication types (publication-types-per-year). A paper with
 * several types counts once, in its strongest group, so the groups never
 * overlap and are drawn as a stacked area: meta-analyses on top of
 * trials by phase, randomized trials, other trials, reviews, and case
 * reports. "Other papers", most original research, is left out unless
 * Include other papers is checked, since it would dwarf the rest.
 *
 * The view is kept in the address bar
 * (profile.html?term=D008175&measure=share&other=1&narrower=0&major=1&from=2000&to=2020).
 * Without a term, the page shows Neoplasms.
 */

(function () {
	var TOP_TERM = {ui: "D009369", name: "Neoplasms"};

	// Group colors, by group id. The four trial phases share one hue, darkest
	// for phase IV, so they read as one family; the others take series slots.
	var SLOTS = {
		"meta-analyses": 7,
		"randomized": 3,
		"other-trials": 4,
		"reviews": 5,
		"case-reports": 2,
	};

	var PHASES = {"phase-4": -0.7, "phase-3": 0, "phase-2": 0.6, "phase-1": 1.2};

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		includeNarrower: document.getElementById("include-narrower"),
		majorOnly: document.getElementById("major-only"),
		startYear: document.getElementById("start-year"),
		endYear: document.getElementById("end-year"),
		measure: document.getElementById("measure"),
		includeOther: document.getElementById("include-other"),
		message: document.getElementById("message"),
		section: document.querySelector(".evidence-section"),
		legend: document.getElementById("legend"),
		chart: document.getElementById("chart"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		tableTitle: document.getElementById("table-title"),
	};

	var state = {
		term: TOP_TERM, // {ui, name}
		result: null, // the last publication-types-per-year response
		provisionalFrom: null,
	};

	var loadNumber = 0;

	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		max: 1,
		onChange: function (terms) {
			if (terms.length) {
				state.term = {ui: terms[0].ui, name: terms[0].name};
				refresh();
			} else {
				// One term is always shown: removing the chip keeps it until another is chosen.
				picker.setTerms([state.term]);
			}
		},
		onError: function (text) { showMessage(text, true); },
	});

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();

		elements.includeNarrower.addEventListener("change", refresh);
		elements.majorOnly.addEventListener("change", refresh);
		elements.startYear.addEventListener("change", refresh);
		elements.endYear.addEventListener("change", refresh);
		elements.measure.addEventListener("change", redraw);
		elements.includeOther.addEventListener("change", redraw);

		util.onRedraw(render);
		checkStores();
		loadProvisional();
		refresh();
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
			return; // The chart still works; the newest years are just not marked.
		}

		state.provisionalFrom = body.provisional_from;
		render();
	}

	// ---- Loading ----

	function options() {
		return {
			includeNarrower: elements.includeNarrower.checked,
			majorOnly: elements.majorOnly.checked,
			startYear: util.parseYear(elements.startYear.value),
			endYear: util.parseYear(elements.endYear.value),
			measure: elements.measure.value === "share" ? "share" : "papers",
			includeOther: elements.includeOther.checked,
		};
	}

	async function refresh() {
		writeAddress();

		var chosen = options();
		var number = ++loadNumber;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			showMessage("The From year is after the To year.", true);
			return;
		}

		showMessage("Loading…");

		try {
			var body = await api.publicationTypesPerYear(state.term.ui, chosen);
		} catch (error) {
			if (number === loadNumber) {
				showMessage("Could not load the kinds of research: " + error.message, true);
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
		render();
	}

	// The measure or Include other papers changed: same counts, another view.
	function redraw() {
		writeAddress();
		render();
	}

	// ---- Chart, legend, notes and table ----

	function colorOf(group) {
		if (PHASES[group.id] !== undefined) {
			var shift = PHASES[group.id];
			var base = d3.hsl(util.colorFor(1));
			return (shift < 0 ? base.darker(-shift) : base.brighter(shift)).formatHex();
		}

		return SLOTS[group.id] ? util.colorFor(SLOTS[group.id]) : null;
	}

	// The groups drawn, bottom to top: other papers (when shown) at the bottom,
	// then from the weakest evidence up, so meta-analyses sit on top.
	function drawn(result, chosen) {
		return result.groups
			.filter(function (group) { return group.id !== "other" || chosen.includeOther; })
			.slice()
			.reverse();
	}

	function render() {
		var result = state.result;
		var empty = !result || !result.total;

		elements.section.hidden = empty;

		if (!result) {
			return;
		}

		if (empty) {
			showMessage("No papers for " + result.term.name + " in this range.");
			return;
		}

		showMessage("");

		var chosen = options();
		var share = chosen.measure === "share";
		var groups = drawn(result, chosen);

		function valueOf(item, index) {
			if (!share) {
				return item.papers;
			}

			var whole = result.counts[index].papers;
			return whole ? (100 * item.papers) / whole : null;
		}

		stackedChart.draw(elements.chart, groups.map(function (group) {
			return {
				name: group.name,
				color: colorOf(group),
				values: group.counts.map(function (item, index) {
					return {year: item.year, value: valueOf(item, index)};
				}),
			};
		}), {
			yLabel: share ? "% of " + result.term.name + " papers" : "Papers per year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			totalName: chosen.includeOther ? "All " + result.term.name + " papers" : "These kinds together",
			provisionalFrom: state.provisionalFrom,
		});

		renderLegend(groups.slice().reverse());
		renderNotes(result, chosen);
		renderTable(result);
	}

	// Strongest evidence first, as in the table.
	function renderLegend(groups) {
		elements.legend.innerHTML = "";

		groups.forEach(function (group) {
			var item = document.createElement("li");
			item.appendChild(swatch(group));

			var name = document.createElement("span");
			name.textContent = group.name;
			name.title = group.types.length ? "MeSH publication types: " + group.types.join("; ") : "";
			item.appendChild(name);

			elements.legend.appendChild(item);
		});
	}

	function renderNotes(result, chosen) {
		var name = result.term.name;
		var other = result.groups.filter(function (group) { return group.id === "other"; })[0];
		var notes = [
			"Each paper counts once, in the strongest group it belongs to, in the order of the table: a randomized phase III trial counts as a phase III trial, and a meta-analysis that is also a review counts as a meta-analysis. So the groups never overlap and add up to the term's papers.",
			"The groups come from the MeSH publication types NLM's indexers give each paper. A trial reported without a phase counts under Other randomized controlled trials or Other clinical trials.",
		];

		if (!chosen.includeOther && other && result.total) {
			notes.push(
				"Other papers are hidden: " + util.formatPercent((100 * other.total) / result.total) + " of " + name +
				" papers (" + util.formatNumber(other.total) + ") have none of these types, mostly original research. " +
				"Check Include other papers to stack them under the rest."
			);
		}

		if (chosen.measure === "share") {
			notes.push(
				"Shares are of all " + name + " papers each year, other papers included, so a group's share does not change when other papers are hidden" +
				(chosen.includeOther ? "." : ", and the stack stops short of 100%.")
			);
		}

		if (!chosen.includeNarrower) {
			notes.push("Narrower terms are left out: only papers indexed with " + name + " itself count.");
		}

		if (chosen.majorOnly) {
			notes.push("Major topic only: a paper counts only when the term, or a narrower one, is one of its main subjects, as marked by NLM's indexers.");
		}

		var years = result.counts.map(function (item) { return item.year; });

		if (state.provisionalFrom !== null && state.provisionalFrom <= years[years.length - 1]) {
			notes.push(
				"From " + state.provisionalFrom + " on, the numbers are provisional (shaded): " +
				"many recent papers are not indexed with MeSH terms or publication types yet, so their counts will still rise."
			);
		}

		elements.notes.innerHTML = "";

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.notes.appendChild(item);
		});
	}

	// One row per group, strongest evidence first, over the whole range.
	function renderTable(result) {
		elements.tableTitle.textContent = "Kinds of research in " + result.term.name +
			(result.start_year !== null ? ", " + result.start_year + " to " + result.end_year : "");
		elements.table.innerHTML = "";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Group", "MeSH Publication Types", "Papers", "Share of the Term"].forEach(function (text, index) {
			addCell(head, "th", text, index === 1 ? "text" : "");
		});

		var body = table.createTBody();

		result.groups.forEach(function (group) {
			var row = body.insertRow();
			var name = document.createElement("td");

			name.appendChild(swatch(group));
			name.appendChild(document.createTextNode(" " + group.name));
			row.appendChild(name);

			addCell(row, "td", group.types.length ? group.types.join("; ") : "None of these", "text");
			addCell(row, "td", util.formatNumber(group.total));
			addCell(row, "td", result.total ? util.formatPercent((100 * group.total) / result.total) : "–");
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", "");
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", result.total ? "100%" : "–");

		elements.table.appendChild(table);
	}

	function swatch(group) {
		var element = document.createElement("span");
		var color = colorOf(group);

		element.className = color ? "swatch" : "swatch reference";
		element.style.background = color || null;

		return element;
	}

	function addCell(row, tag, text, className) {
		var cell = document.createElement(tag);
		cell.textContent = text;
		cell.className = className || "";
		row.appendChild(cell);
	}

	// ---- Address bar ----

	function readAddress() {
		var params = new URLSearchParams(window.location.search);
		var ui = params.getAll("term").filter(function (value) { return /^D\d+$/.test(value); })[0];

		// The name arrives with the first answer.
		state.term = ui ? {ui: ui, name: ui} : TOP_TERM;
		picker.setTerms([state.term]);

		elements.measure.value = params.get("measure") === "share" ? "share" : "papers";
		elements.includeOther.checked = params.get("other") === "1";
		elements.includeNarrower.checked = params.get("narrower") !== "0";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		params.set("term", state.term.ui);

		if (chosen.measure !== "papers") {
			params.set("measure", chosen.measure);
		}

		if (chosen.includeOther) {
			params.set("other", "1");
		}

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

		history.replaceState(null, "", window.location.pathname + "?" + params.toString());

		// The navigation links carry the term to the other pages.
		nav.render(elements.nav, "profile");
	}

	function showMessage(text, isError) {
		util.showMessage(elements.message, text, isError);
	}

	start();
})();
