/*
 * The Landscape page: where cancer research is moving, with no term to
 * pick first.
 *
 * Rising and falling (term-growth): every cancer term as a dot, by its
 * recent papers a year (across) and its growth from an earlier period to
 * a recent one (up). By default growth is the change in the term's share
 * of cancer papers, so a term that only keeps pace with cancer research
 * sits on the "keeps pace" line; Show switches to the change in papers.
 * The chosen terms are ringed. Clicking a dot, or a name in a table, marks
 * its term, as the temporary one when it was not in the list.
 *
 * Dollars and papers (cancer-term-dollars): every cancer term as a dot,
 * by its NIH dollars over a span of fiscal years (across) and its papers
 * per $1M against cancer research as a whole (up), so well-funded terms
 * with few papers for their money sit low on the right. Center grants
 * are left out unless Include center grants is checked.
 *
 * Trials and papers (cancer-term-trials): every cancer term as a dot, by
 * its papers over a span of years (across) and the trials started in them
 * (up). A dashed line has the rate of cancer research as a whole, so terms
 * that are studied a lot but tested little sit well below it.
 *
 * Cancer map (the same term-growth answer): the cancer tree, each term
 * sized by its recent papers a year and colored by the change in its share
 * of cancer papers, as a sunburst of a few levels or a treemap of one.
 * Clicking a term with subterms zooms in; the breadcrumb, or the middle of
 * the sunburst, goes back up.
 *
 * Ranks by decade (subterm-counts): the subterms of one term, ranked by
 * papers in each decade, as a bump chart. Clicking a name ranks that
 * subterm's own subterms; the breadcrumb goes back up.
 *
 * NIH's cancer categories (reporter/cancer-categories): the dollars in
 * NIH's own cancer spending categories over a span of fiscal years, as a
 * table; clicking one marks the MeSH term it matches. Without typed years
 * the span is the recent period of Rising and Falling.
 *
 * The scatters show every chosen term (term-picker.js): they ring its dot,
 * or say why it has none. The map and the ranks show the marked one: the
 * map zooms to it, and the ranks are of its subterms. A place clicked on
 * the map, or a name in the ranks, becomes the marked term, as the temporary
 * one when it was not in the list. A term with no
 * subterms is marked among those of the term above it. The terms are also
 * carried to and from the other pages.
 *
 * Each is a tab, loaded when it is first opened, and again only after an
 * option it depends on changes. Rising and falling and the map share one
 * request, and the categories use its recent period.
 *
 * The view is kept in the address bar
 * (landscape.html?tab=growth&earlier=2010-2014&recent=2018-2022&measure=papers&min=50&major=1&dyears=2015-2019&centers=1&tyears=2015-2019&tmin=50&term=D009371&map=C04.588&shape=boxes&cyears=2015-2019).
 * map is the one place of the term that the map shows, when it was chosen there.
 * An older link can have ranks in place of term. A link can end with the section
 * of its tab to open there, such as #trials-panel.
 */

(function () {
	// The most subterms subterm-counts lists one by one.
	var MAX_SUBTERMS = 20;

	// The newest decades the bump chart shows.
	var MAX_DECADES = 6;

	// Dots with names: the highest and lowest among the bigger terms, and the biggest terms.
	var LABEL_EXTREMES = 6;
	var LABEL_BIGGEST = 3;

	// The most terms with no trials to name in a note.
	var MAX_UNTESTED = 10;

	// The tree number of Neoplasms, where the map starts.
	var MAP_ROOT = "C04";

	var MEASURES = {
		share: {
			field: "share_growth",
			axis: "Change in Share of Cancer Papers",
			note: "Up is a term gaining ground: its share of cancer papers grew from the earlier period to the recent one. A term on the dashed line kept pace with cancer research as a whole, so it grew only as much as all cancer papers did.",
		},
		papers: {
			field: "growth",
			axis: "Change in Papers a Year",
			note: "Up is more papers a year in the recent period than in the earlier one. This includes the growth of PubMed itself: the dashed line is all cancer papers, so a term above it gained ground and a term below it lost ground, even if its own count grew.",
		},
	};

	// The ways to draw the cancer map, and how many levels of the tree each needs.
	var MAP_SHAPES = {
		sunburst: {
			className: "sunburst",
			levels: 3,
			draw: drawMapSunburst,
			note: function (recent) {
				return "The middle is one term, and each ring outward is one level further down the tree. Slices that share the same term inside them are sized against each other by papers a year in " + recent + ", with narrower terms, as on Trends. A paper can be in several subterms, so compare slices within one term, not across the chart, and hover over a slice for its count. A blank gap is papers in none of the subterms shown.";
			},
			zoomNote: "Terms marked › have subterms: click one to zoom in, and click the middle to go back up. Slices too thin for a name show it when you hover over them.",
		},
		boxes: {
			className: "treemap",
			levels: 1,
			draw: drawMapBoxes,
			note: function (recent) {
				return "Each box is one term, sized by its papers a year in " + recent + " with narrower terms, as on Trends. A paper can be in several boxes, so the boxes at one level can add up to more than the term above them, and a term's own papers that are in none of its subterms have no box.";
			},
			zoomNote: "Boxes marked › have subterms: click one to zoom in, and use the path above the map to go back up.",
		},
	};

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		majorOnly: document.getElementById("major-only"),
		message: document.getElementById("message"),
		yearError: document.getElementById("year-error"),
		trialsYearError: document.getElementById("trials-year-error"),
		dollarsYearError: document.getElementById("dollars-year-error"),
		categoriesYearError: document.getElementById("categories-year-error"),
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		tabOptions: document.querySelectorAll("[data-tabs]"),
		earlierStart: document.getElementById("earlier-start"),
		earlierEnd: document.getElementById("earlier-end"),
		recentStart: document.getElementById("recent-start"),
		recentEnd: document.getElementById("recent-end"),
		measure: document.getElementById("measure"),
		minPapers: document.getElementById("min-papers"),
		growthSummary: document.getElementById("growth-summary"),
		growthChart: document.getElementById("growth-chart"),
		picked: document.getElementById("picked"),
		growthNotes: document.getElementById("growth-notes"),
		growthTable: document.getElementById("growth-table"),
		growthTableTitle: document.getElementById("growth-table-title"),
		dollarsStart: document.getElementById("dollars-start"),
		dollarsEnd: document.getElementById("dollars-end"),
		includeCenters: document.getElementById("include-centers"),
		dollarsSummary: document.getElementById("dollars-summary"),
		dollarsChart: document.getElementById("dollars-chart"),
		dollarsPicked: document.getElementById("dollars-picked"),
		dollarsNotes: document.getElementById("dollars-notes"),
		dollarsTable: document.getElementById("dollars-table"),
		dollarsTableTitle: document.getElementById("dollars-table-title"),
		trialsStart: document.getElementById("trials-start"),
		trialsEnd: document.getElementById("trials-end"),
		trialsMinPapers: document.getElementById("trials-min-papers"),
		trialsSummary: document.getElementById("trials-summary"),
		trialsChart: document.getElementById("trials-chart"),
		trialsPicked: document.getElementById("trials-picked"),
		trialsNotes: document.getElementById("trials-notes"),
		trialsTable: document.getElementById("trials-table"),
		trialsTableTitle: document.getElementById("trials-table-title"),
		mapBreadcrumb: document.getElementById("map-breadcrumb"),
		mapLegend: document.getElementById("map-legend"),
		mapShape: document.getElementById("map-shape"),
		mapChart: document.getElementById("map-chart"),
		mapPicked: document.getElementById("map-picked"),
		mapNotes: document.getElementById("map-notes"),
		ranksBreadcrumb: document.getElementById("ranks-breadcrumb"),
		ranksChart: document.getElementById("ranks-chart"),
		ranksNotes: document.getElementById("ranks-notes"),
		ranksTable: document.getElementById("ranks-table"),
		ranksTableTitle: document.getElementById("ranks-table-title"),
		categoriesStart: document.getElementById("categories-start"),
		categoriesEnd: document.getElementById("categories-end"),
		categoriesSummary: document.getElementById("categories-summary"),
		categoriesNotes: document.getElementById("categories-notes"),
		categoriesTable: document.getElementById("categories-table"),
		categoriesTableTitle: document.getElementById("categories-table-title"),
	};

	var state = {
		growth: null, // the last term-growth response
		funding: null, // the last cancer-term-dollars response
		trials: null, // the last cancer-term-trials response
		term: nav.topTerm, // the marked term, {ui, name}
		placeOnly: false, // whether an older link gave a place on the map and no term
		mapPlace: null, // the tree number chosen on the map, or null to use the term's first
		mapNumbers: [], // the tree numbers of a chosen term that is not on the map
		mapPath: MAP_ROOT, // the tree number the map shows the children of
		mapPicked: null, // the tree number of the chosen term, when it has no subterms on the map
		mapMissing: false, // whether the chosen term is not on the map
		ranks: null, // the last subterm-counts response
		ranksMarked: null, // the chosen term, when it has no subterms and is marked among others
		provisionalFrom: null,
		categories: null, // the last cancer-categories response
	};

	var growthAnswer = null; // the promise of the term-growth response for the options chosen

	// ---- Sections, by tab ----

	function section(id, label, data, render) {
		return panel.create(document.getElementById(id), {label: label, data: data, render: render});
	}

	var growth = section("growth-panel", "Cancer Terms", "PubMed Data", renderGrowth);
	var funding = section("dollars-panel", "NIH Dollars", "NIH Funding Data", renderFunding);
	var trials = section("trials-panel", "Trials and Papers", "Clinical Trial Data", renderTrials);
	var map = section("map-panel", "the Cancer Map", "PubMed Data", renderMap);
	var ranks = section("ranks-panel", "Ranks", "PubMed Data", renderRanks);
	var categories = section("categories-panel", "NIH's Cancer Categories", "NIH Funding Data", renderCategories);

	// What each tab shows, how it loads, and the options in the address bar that
	// belong to it: a link without a tab opens the one its options are for.
	var TABS = {
		growth: {section: growth, load: refreshGrowth, params: []},
		dollars: {section: funding, load: refreshFunding, params: ["dyears", "centers"]},
		trials: {section: trials, load: refreshTrials, params: ["tyears", "tmin"]},
		map: {section: map, load: refreshMap, params: ["map", "shape"]},
		ranks: {section: ranks, load: refreshRanks, params: ["ranks"]},
		categories: {section: categories, load: refreshCategories, params: ["cyears"]},
	};

	var stale = new Set(Object.keys(TABS)); // tabs to load when next opened
	var tabs = layout.tabs(document.querySelector(".tabs"), openTab);
	var updateFilters = layout.filters();
	var startTab = "growth"; // from the address bar

	var picker = termPicker.create({
		search: elements.search,
		results: elements.results,
		chips: elements.chips,
		marks: true,
		onChange: function (moved) {
			if (moved) {
				chooseTerm(picker.current());
			}

			openTab(tabs.current());
		},
		// Not every tab's answer lists a term from the address bar.
		onNames: function () {
			state.term.name = picker.current().name;
			redrawTab();
		},
	});

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();

		elements.majorOnly.addEventListener("change", function () { reload(["growth", "map", "dollars", "ranks"]); });

		[elements.earlierStart, elements.earlierEnd, elements.minPapers].forEach(function (input) {
			input.addEventListener("change", function () { reload(["growth", "map"]); });
		});

		// The other tabs use the recent period unless they have years of their own.
		[elements.recentStart, elements.recentEnd].forEach(function (input) {
			input.addEventListener("change", function () { reload(["growth", "map", "dollars", "trials", "categories"]); });
		});

		[elements.dollarsStart, elements.dollarsEnd, elements.includeCenters].forEach(function (input) {
			input.addEventListener("change", function () { reload(["dollars"]); });
		});

		[elements.trialsStart, elements.trialsEnd, elements.trialsMinPapers].forEach(function (input) {
			input.addEventListener("change", function () { reload(["trials"]); });
		});

		[elements.categoriesStart, elements.categoriesEnd].forEach(function (input) {
			input.addEventListener("change", function () { reload(["categories"]); });
		});

		[elements.measure, elements.mapShape].forEach(function (select) {
			select.addEventListener("change", function () {
				writeAddress();
				redrawTab();
			});
		});

		util.onRedraw(redrawTab);
		util.checkStores(elements.message);
		cautions.loadTerms(redrawTab);
		var anchor = window.location.hash.slice(1); // Before writeAddress drops it.
		tabs.show(startTab);
		layout.scrollToSection(anchor);
	}

	function openTab(id) {
		elements.tabOptions.forEach(function (element) {
			element.hidden = element.dataset.tabs.split(" ").indexOf(id) === -1;
		});
		updateFilters();
		writeAddress();

		if (stale.has(id)) {
			if (yearsFit(id)) {
				stale.delete(id);
				TABS[id].load();
			}
		} else {
			redrawTab(); // The window may have changed size since it was last shown.
		}
	}

	function redrawTab() {
		TABS[tabs.current()].section.redraw();
	}

	// An option changed: load the open tab again, and the others when they are opened.
	function reload(ids) {
		if (ids.indexOf("growth") !== -1) {
			growthAnswer = null;
		}

		ids.forEach(function (id) { stale.add(id); });
		openTab(tabs.current());
	}

	function yearsFit(id) {
		var periods = util.checkYears(elements.yearError, [
			[elements.earlierStart, elements.earlierEnd],
			[elements.recentStart, elements.recentEnd],
		]);

		if (id === "dollars") {
			return util.checkYears(elements.dollarsYearError, [[elements.dollarsStart, elements.dollarsEnd]]) && periods;
		}

		if (id === "trials") {
			return util.checkYears(elements.trialsYearError, [[elements.trialsStart, elements.trialsEnd]]) && periods;
		}

		if (id === "categories") {
			return util.checkYears(elements.categoriesYearError, [[elements.categoriesStart, elements.categoriesEnd]]);
		}

		return id === "ranks" || periods;
	}

	function options() {
		return {
			majorOnly: elements.majorOnly.checked,
			earlier: [util.parseYear(elements.earlierStart.value), util.parseYear(elements.earlierEnd.value)],
			recent: [util.parseYear(elements.recentStart.value), util.parseYear(elements.recentEnd.value)],
			categoryYears: [util.parseYear(elements.categoriesStart.value), util.parseYear(elements.categoriesEnd.value)],
			measure: MEASURES[elements.measure.value] ? elements.measure.value : "share",
			mapShape: MAP_SHAPES[elements.mapShape.value] ? elements.mapShape.value : "sunburst",
			minPapers: parseInt(elements.minPapers.value, 10) > 0 ? parseInt(elements.minPapers.value, 10) : null,
			dollarYears: [util.parseYear(elements.dollarsStart.value), util.parseYear(elements.dollarsEnd.value)],
			includeCenters: elements.includeCenters.checked,
			trialYears: [util.parseYear(elements.trialsStart.value), util.parseYear(elements.trialsEnd.value)],
			trialMinPapers: parseInt(elements.trialsMinPapers.value, 10) > 0 ? parseInt(elements.trialsMinPapers.value, 10) : null,
		};
	}

	// A period is sent only when both its years were typed; otherwise the server's default is used.
	function typedPeriod(period) {
		return period[0] !== null && period[1] !== null ? period : null;
	}

	function periodLabel(period) {
		return period.start_year === period.end_year ? String(period.start_year) : period.start_year + "–" + period.end_year;
	}

	// ---- Rising and falling ----

	// Two tabs draw the same answer, and two more use its years, so it is asked for once.
	function fetchGrowth() {
		if (!growthAnswer) {
			var chosen = options();
			var answer = api.termGrowth({
				majorOnly: chosen.majorOnly,
				earlier: typedPeriod(chosen.earlier),
				recent: typedPeriod(chosen.recent),
				minPapers: chosen.minPapers,
			});

			growthAnswer = answer;
			answer.then(function (body) {
				state.provisionalFrom = body.provisional_from;

				if (growthAnswer === answer) {
					showPeriods(body);
				}
			}, function () {
				if (growthAnswer === answer) {
					growthAnswer = null; // So that trying again asks again.
				}
			});
		}

		return growthAnswer;
	}

	// Shows the years and fewest papers used where none were typed. Several tabs share
	// these boxes, so this is done when the answer comes, whichever tab asked.
	function showPeriods(body) {
		[["earlierStart", "earlier", "start_year"], ["earlierEnd", "earlier", "end_year"], ["recentStart", "recent", "start_year"], ["recentEnd", "recent", "end_year"]].forEach(function (field) {
			elements[field[0]].placeholder = String(body[field[1]][field[2]]);
		});

		elements.minPapers.placeholder = String(body.min_papers);
	}

	function keepGrowth(body) {
		state.growth = body;
	}

	function refreshGrowth() {
		growth.load(fetchGrowth, keepGrowth);
	}

	function renderGrowth() {
		var body = state.growth;

		elements.picked.innerHTML = "";

		var chosen = options();
		var measure = MEASURES[chosen.measure];
		var earlier = periodLabel(body.earlier);
		var recent = periodLabel(body.recent);

		elements.growthSummary.textContent =
			"Cancer papers averaged " + d3.format(",.0f")(body.earlier.per_year) + " a year in " + earlier +
			" and " + d3.format(",.0f")(body.recent.per_year) + " in " + recent + " (" + scatterChart.formatRatio(1 + body.growth) + "). " +
			util.formatNumber(body.terms.length) + " cancer terms are shown; " + util.formatNumber(body.excluded) +
			" with fewer than " + util.formatNumber(body.min_papers) + " papers in the two periods together, or none in one of them, are left out.";

		if (!body.terms.length) {
			growth.empty("No cancer term has at least " + util.formatNumber(body.min_papers) + " papers in these years. Lower At Least to see more.");
			return;
		}

		var points = growthPoints(body, chosen);

		scatterChart.draw(elements.growthChart, points, {
			xLabel: "Papers a Year, " + recent + " (Log Scale)",
			yLabel: measure.axis + " (Log Scale)",
			references: chosen.measure === "share"
				? [{y: 1, name: "Keeps Pace with Cancer Research"}]
				: [{y: 1, name: "No Change"}, {y: 1 + body.growth, name: "All Cancer Papers " + scatterChart.formatRatio(1 + body.growth)}],
			selected: chosenIds(),
			onSelect: function (point) {
				showTerm({ui: point.id, name: point.name});
			},
			label: measure.axis + " from " + earlier + " to " + recent + " against papers a year, for every cancer term shown",
		});

		renderPicked(body);
		renderGrowthNotes(body, chosen);
		renderGrowthTable(body, chosen);
	}

	// The terms added to MeSH since the earlier period began, the chosen ones named first.
	function addedCaution(terms, body) {
		var ids = chosenIds();
		var isChosen = function (term) { return ids.indexOf(term.ui) !== -1; };
		var ordered = terms.filter(isChosen).concat(terms.filter(function (term) { return !isChosen(term); }));

		return cautions.added(ordered, [body.earlier.start_year, body.recent.end_year], {narrower: true});
	}

	// The tooltip row of a term added since the earlier period began.
	function addedRow(term, body) {
		var year = cautions.yearAdded(term.ui, body.earlier.start_year);

		return year ? [{name: "Added to MeSH", value: String(year)}] : [];
	}

	function growthPoints(body, chosen) {
		var field = MEASURES[chosen.measure].field;
		var gaining = util.colorFor(1);
		var losing = util.colorFor(2);
		var earlier = periodLabel(body.earlier);
		var recent = periodLabel(body.recent);

		var points = body.terms.map(function (term) {
			return {
				id: term.ui,
				name: term.name,
				x: term.recent.per_year,
				y: 1 + term[field],
				// Gaining or losing ground, whichever measure is shown.
				color: term.share_growth >= 0 ? gaining : losing,
				label: false,
				rows: [
					{name: "Papers a Year, " + earlier, value: d3.format(",.1~f")(term.earlier.per_year)},
					{name: "Papers a Year, " + recent, value: d3.format(",.1~f")(term.recent.per_year)},
					{name: "Change in Papers", value: scatterChart.formatRatio(1 + term.growth)},
					{name: "Change in Share", value: scatterChart.formatRatio(1 + term.share_growth)},
				].concat(addedRow(term, body)),
			};
		});

		return nameDots(points);
	}

	// Marks the dots to name: the highest and lowest (by rank, or by y) among the bigger half, and the biggest. The chart names the chosen ones too.
	function nameDots(points, rank) {
		rank = rank || function (p) { return p.y; };

		var median = d3.median(points, function (p) { return p.x; });
		var bigger = points.filter(function (p) { return p.x >= median; }).sort(function (a, b) { return rank(b) - rank(a); });
		var biggest = points.slice().sort(function (a, b) { return b.x - a.x; }).slice(0, LABEL_BIGGEST);

		bigger.slice(0, LABEL_EXTREMES).concat(bigger.slice(-LABEL_EXTREMES), biggest).forEach(function (p) { p.label = true; });

		return points;
	}

	// The chosen terms under a scatter, a line for each: describe(term) has its
	// numbers. Those that are not listed are named in a warning, with missing, the reason.
	function renderChosen(section, element, terms, describe, missing) {
		var left = [];

		element.innerHTML = "";

		picker.terms().forEach(function (chosen) {
			var term = terms.filter(function (item) { return item.ui === chosen.ui; })[0];
			var isRoot = chosen.ui === nav.topTerm.ui;

			if (!term && !isRoot) {
				left.push(chosen.name || chosen.ui);
				return;
			}

			var line = document.createElement("p");
			var name = document.createElement("strong");

			line.className = "picked";
			name.textContent = isRoot ? chosen.name : term.name;
			line.appendChild(name);
			line.appendChild(document.createTextNode(
				isRoot ? "This is all cancer research, which the dots are compared with, so it has no dot of its own." : describe(term)
			));
			element.appendChild(line);
		});

		if (left.length) {
			section.warn("No dot here for " + left.join("; ") + ": " + missing);
		}
	}

	function renderPicked(body) {
		renderChosen(growth, elements.picked, body.terms, function (term) {
			return scatterChart.formatRatio(1 + term.share_growth) + " in share, " + scatterChart.formatRatio(1 + term.growth) + " in papers.";
		}, tooFewPapers(body));
	}

	// Why a term is not in a term-growth answer.
	function tooFewPapers(body) {
		return "fewer than " + util.formatNumber(body.min_papers) + " papers in the two periods, or none in one of them. Lower At Least to see more terms.";
	}

	function renderGrowthNotes(body, chosen) {
		var notes = [
			MEASURES[chosen.measure].note,
			"Both axes are logarithmic. Across, each step is ten times more papers. Up, doubling (+100%) and halving (−50%) are the same distance from no change. Teal dots gained ground and orange dots lost it, measured by their share of cancer papers, whichever change is shown.",
			"A term counts its papers with narrower terms, as on Trends, so a broad term like Neoplasms by Site includes its subterms. Neoplasms itself is left out, since it is all cancer papers.",
			"A term added to MeSH recently can look like it grew fast: papers before it existed were indexed with a broader term. Terms with too few papers are left out because their growth is mostly noise; change At Least to see more or fewer.",
		];

		if (!typedPeriod(options().earlier) || !typedPeriod(options().recent)) {
			notes.push("By default the recent period is the newest five years that are not provisional, and the earlier period the five years before. Type years above to compare others.");
		}

		if (state.provisionalFrom !== null && body.recent.end_year >= state.provisionalFrom) {
			notes.push("The recent period includes provisional years (from " + state.provisionalFrom + " on): many recent papers are not indexed with MeSH terms yet, so their counts will still rise.");
		}

		if (chosen.majorOnly) {
			notes.push("Major Topic Only: a paper counts only when the term, or a narrower one, is one of its main subjects, as marked by NLM's indexers. Cancer papers are counted the same way.");
		}

		cautions.show(growth, cautions.find([addedCaution(body.terms, body)]), notes);
		panel.notes(elements.growthNotes, notes);
	}

	function renderGrowthTable(body, chosen) {
		var field = MEASURES[chosen.measure].field;
		var earlier = periodLabel(body.earlier);
		var recent = periodLabel(body.recent);
		var terms = body.terms.slice().sort(function (a, b) { return b[field] - a[field]; });

		elements.growthTable.innerHTML = "";
		elements.growthTableTitle.textContent = "Cancer Terms: Papers a Year, " + earlier + " Against " + recent;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Term", earlier, recent, "Change in Papers", "Change in Share"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		terms.forEach(function (term) {
			var row = rows.insertRow();
			termCell(row, term, elements.growthTable);
			addCell(row, "td", d3.format(",.1~f")(term.earlier.per_year));
			addCell(row, "td", d3.format(",.1~f")(term.recent.per_year));
			addCell(row, "td", scatterChart.formatRatio(1 + term.growth));
			addCell(row, "td", scatterChart.formatRatio(1 + term.share_growth));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All Cancer Papers");
		addCell(total, "td", d3.format(",.1~f")(body.earlier.per_year));
		addCell(total, "td", d3.format(",.1~f")(body.recent.per_year));
		addCell(total, "td", scatterChart.formatRatio(1 + body.growth));
		addCell(total, "td", "0%");

		elements.growthTable.appendChild(table);
	}

	// ---- Dollars and papers ----

	function refreshFunding() {
		var chosen = options();

		funding.load(function () {
			return api.cancerTermDollars({
				years: typedPeriod(chosen.dollarYears) || typedPeriod(chosen.recent),
				includeCenters: chosen.includeCenters,
				majorOnly: chosen.majorOnly,
			});
		}, function (body) {
			state.funding = body;
		});
	}

	// Papers per $1M of a term, or of all cancer research: its share of papers over its dollars, both shared the same way.
	function perMillion(term) {
		return term.dollars ? term.paper_share / (term.dollars / 1e6) : 0;
	}

	function renderFunding() {
		var body = state.funding;

		elements.dollarsPicked.innerHTML = "";

		elements.dollarsStart.placeholder = String(body.start_year);
		elements.dollarsEnd.placeholder = String(body.end_year);

		var years = body.start_year === body.end_year ? "FY" + body.start_year : "FY" + body.start_year + "–FY" + body.end_year;
		var rate = perMillion(body.all_cancer);

		if (!body.all_cancer.dollars || !body.terms.length) {
			funding.empty("No NIH project lists a cancer paper in " + years + ".");
			return;
		}

		elements.dollarsSummary.textContent =
			"NIH spent " + util.formatDollars(body.all_cancer.dollars) + " on cancer research in " + years +
			", traced through papers, and the projects it paid for list " + util.formatNumber(body.all_cancer.papers) +
			" cancer papers from those years: " + d3.format(",.2~f")(rate) + " papers per $1M. " +
			util.formatNumber(body.terms.length) + " cancer terms are shown; " + util.formatNumber(body.excluded) +
			" with fewer than " + util.formatNumber(body.min_papers) + " papers are left out.";

		var points = fundingPoints(body, rate);

		scatterChart.draw(elements.dollarsChart, points, {
			xLabel: "NIH Dollars, " + years + " (Log Scale)",
			yLabel: "Papers per $1M Against All Cancer Research (Log Scale)",
			formatX: util.formatDollars,
			references: [{y: 1, name: "All Cancer Research, " + d3.format(",.2~f")(rate) + " per $1M"}],
			selected: chosenIds(),
			onSelect: function (point) {
				showTerm({ui: point.id, name: point.name});
			},
			label: "Papers per $1M against NIH dollars, " + years + ", for every cancer term shown",
		});

		renderFundingPicked(body, rate, years);
		renderFundingNotes(body);
		renderFundingTable(body, rate, years);
	}

	function fundingPoints(body, rate) {
		var more = util.colorFor(1);
		var fewer = util.colorFor(2);

		var points = body.terms.map(function (term) {
			var ratio = perMillion(term) / rate;

			return {
				id: term.ui,
				name: term.name,
				x: term.dollars,
				y: ratio,
				color: ratio >= 1 ? more : fewer,
				label: false,
				rows: [
					{name: "NIH Dollars", value: util.formatDollars(term.dollars)},
					{name: "Papers", value: util.formatNumber(term.papers)},
					{name: "Papers per $1M", value: d3.format(",.2~f")(perMillion(term))},
					{name: "Against All Cancer Research", value: scatterChart.formatRatio(ratio)},
				],
			};
		});

		return nameDots(points);
	}

	function renderFundingPicked(body, rate, years) {
		renderChosen(funding, elements.dollarsPicked, body.terms, function (term) {
			return util.formatDollars(term.dollars) + ", " + util.formatNumber(term.papers) + " papers, " +
				d3.format(",.2~f")(perMillion(term)) + " per $1M (" + scatterChart.formatRatio(perMillion(term) / rate) + " against all cancer research).";
		}, "fewer than " + util.formatNumber(body.min_papers) + " papers from " + years + " that NIH projects list, or no dollars in those years.");
	}

	function renderFundingNotes(body) {
		var notes = [
			"Up is the term's papers per $1M against all cancer research: its papers from these years that a project NIH paid for in them lists, over its dollars. A paper with several cancer terms counts in part for each, as its dollars do, so a term gains nothing from sharing papers with others. Dots above the dashed line got more papers for their money than cancer research as a whole; dots low on the right are well funded but publish less for it. Both axes are logarithmic.",
			"Across is each term's NIH dollars, traced through papers as on the Profile page: a project's dollars each year are shared equally among the papers it lists, and each paper's share among its cancer terms. A term counts its narrower terms, so broad terms such as Neoplasms by Site include their subterms.",
			body.include_centers
				? "Center grants (P30 and P50) are included. One cancer center grant can list tens of thousands of papers, so they can swamp papers per $1M."
				: "Center grants (P30 and P50) are left out of dollars and papers alike: one cancer center grant can list tens of thousands of papers, which would swamp papers per $1M. Check Include Center Grants to count them.",
			"Papers come years after the money, and projects that have not published yet add nothing, so recent years show fewer papers and dollars than they will. Dollars are NIH's alone, not adjusted for inflation. Years are fiscal years for dollars, October to September, and calendar years for papers.",
		];

		if (!typedPeriod(options().dollarYears)) {
			notes.push("Unless years are typed here, they are the recent period of Rising and Falling.");
		}

		if (options().majorOnly) {
			notes.push("Major Topic Only: a paper's cancer terms are only its major topics, for dollars and papers alike.");
		}

		panel.notes(elements.dollarsNotes, notes);
	}

	function renderFundingTable(body, rate, years) {
		elements.dollarsTable.innerHTML = "";
		elements.dollarsTableTitle.textContent = "Cancer Terms by NIH Dollars, " + years;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Term", "NIH Dollars", "Papers", "Papers per $1M", "Against All Cancer"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		body.terms.forEach(function (term) {
			var row = rows.insertRow();
			termCell(row, term, elements.dollarsTable);
			addCell(row, "td", util.formatDollars(term.dollars));
			addCell(row, "td", util.formatNumber(term.papers));
			addCell(row, "td", d3.format(",.2~f")(perMillion(term)));
			addCell(row, "td", scatterChart.formatRatio(perMillion(term) / rate));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All Cancer Research");
		addCell(total, "td", util.formatDollars(body.all_cancer.dollars));
		addCell(total, "td", util.formatNumber(body.all_cancer.papers));
		addCell(total, "td", d3.format(",.2~f")(rate));
		addCell(total, "td", "0%");

		elements.dollarsTable.appendChild(table);
	}

	// ---- Trials and papers ----

	function refreshTrials() {
		var chosen = options();

		trials.load(function () {
			return api.cancerTermTrials({
				years: typedPeriod(chosen.trialYears) || typedPeriod(chosen.recent),
				minPapers: chosen.trialMinPapers,
			});
		}, function (body) {
			state.trials = body;
		});
	}

	// Trials per 100 papers, of a term or of all cancer research.
	function perHundred(counts) {
		return counts.papers ? (100 * counts.trials) / counts.papers : 0;
	}

	function formatRate(rate) {
		return d3.format(rate < 1 ? ",.2~f" : ",.1~f")(rate);
	}

	function renderTrials() {
		var body = state.trials;
		var years = periodLabel(body);
		var rate = perHundred(body);

		elements.trialsPicked.innerHTML = "";
		elements.trialsStart.placeholder = String(body.start_year);
		elements.trialsEnd.placeholder = String(body.end_year);
		elements.trialsMinPapers.placeholder = String(body.min_papers);

		if (!body.trials || !body.papers) {
			trials.empty("There are no cancer " + (body.trials ? "papers" : "trials") + " from " + years + ".");
			return;
		}

		if (!body.terms.length) {
			trials.empty("No cancer term has at least " + util.formatNumber(body.min_papers) + " papers in these years. Lower At Least to see more.");
			return;
		}

		// Zero has no place on a logarithmic axis.
		var untested = body.terms.filter(function (term) { return !term.trials; });

		elements.trialsSummary.textContent =
			util.formatNumber(body.trials) + " cancer trials started in " + years + ", when " + util.formatNumber(body.papers) +
			" cancer papers were published: " + formatRate(rate) + " trials per 100 papers. " +
			util.formatNumber(body.terms.length) + " cancer terms are listed; " + util.formatNumber(body.excluded) +
			" with fewer than " + util.formatNumber(body.min_papers) + " papers are left out.";

		scatterChart.draw(elements.trialsChart, trialPoints(body, rate), {
			xLabel: "Papers, " + years + " (Log Scale)",
			yLabel: "Trials Started, " + years + " (Log Scale)",
			formatY: d3.format(",~r"),
			references: [{perX: rate / 100, name: "All Cancer Research, " + formatRate(rate) + " Trials per 100 Papers"}],
			selected: chosenIds(),
			onSelect: function (point) {
				showTerm({ui: point.id, name: point.name});
			},
			label: "Trials started against papers, " + years + ", for every cancer term shown",
		});

		renderTrialsPicked(body, rate, years);
		renderTrialsNotes(body, untested);
		renderTrialsTable(body, rate, years);
	}

	function trialPoints(body, rate) {
		var more = util.colorFor(1);
		var fewer = util.colorFor(2);

		return nameDots(body.terms.filter(function (term) { return term.trials; }).map(function (term) {
			var ratio = perHundred(term) / rate;

			return {
				id: term.ui,
				name: term.name,
				x: term.papers,
				y: term.trials,
				ratio: ratio,
				color: ratio >= 1 ? more : fewer,
				label: false,
				rows: [
					{name: "Trials", value: util.formatNumber(term.trials)},
					{name: "Papers", value: util.formatNumber(term.papers)},
					{name: "Trials per 100 Papers", value: formatRate(perHundred(term))},
					{name: "Against All Cancer Research", value: scatterChart.formatRatio(ratio)},
				],
			};
		}), function (p) { return p.ratio; });
	}

	function renderTrialsPicked(body, rate, years) {
		renderChosen(trials, elements.trialsPicked, body.terms, function (term) {
			return util.formatNumber(term.trials) + (term.trials === 1 ? " trial, " : " trials, ") + util.formatNumber(term.papers) + " papers, " +
				formatRate(perHundred(term)) + " per 100 (" + scatterChart.formatRatio(perHundred(term) / rate) + " against all cancer research)." +
				(term.trials ? "" : " With no trials it has no dot.");
		}, "fewer than " + util.formatNumber(body.min_papers) + " papers from " + years + ". Lower At Least to see more terms.");
	}

	function renderTrialsNotes(body, untested) {
		var notes = [
			"The dashed line is cancer research as a whole: a term on it has as many trials for its papers as all cancers together. Teal dots above it are tested in people more than their papers would suggest. Orange dots below it are tested less, and the further below, the fewer trials for their papers.",
			"Being low is not always a gap. Some terms describe how cancer behaves, such as Neoplasm Recurrence, or cancer in animals, and a trial is rarely registered under them. A trial can also be registered under a broader term than its papers use.",
			"Papers are those published in these years, and trials those that started in them, so the trials are not the ones the papers report. A term counts its narrower terms, for papers and trials alike. Both axes are logarithmic.",
			"Trials are interventional studies with a MeSH condition under the term. Trials have no major topics, so papers count here whether or not the term is a major topic.",
		];

		if (untested.length) {
			var names = untested.slice(0, MAX_UNTESTED).map(function (term) { return term.name; }).join("; ");
			var rest = untested.length - MAX_UNTESTED;

			notes.push(
				(untested.length === 1 ? "One term has" : util.formatNumber(untested.length) + " terms have") +
				" no trials in these years, so " + (untested.length === 1 ? "it is" : "they are") + " in the table but not the chart: " +
				names + (rest > 0 ? "; and " + util.formatNumber(rest) + " more" : "") + "."
			);
		}

		if (!typedPeriod(options().trialYears)) {
			notes.push("Unless years are typed here, they are the recent period of Rising and Falling.");
		}

		if (body.provisional_from !== null && body.end_year >= body.provisional_from) {
			notes.push("These years include provisional ones (from " + body.provisional_from + " on): many trials are registered after they start, and many recent papers have no MeSH terms yet, so both counts will still rise.");
		}

		cautions.show(trials, cautions.find([cautions.trials([body.start_year, body.end_year], "total")]), notes);
		panel.notes(elements.trialsNotes, notes);
	}

	function renderTrialsTable(body, rate, years) {
		elements.trialsTable.innerHTML = "";
		elements.trialsTableTitle.textContent = "Cancer Terms by Trials per 100 Papers, " + years;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Term", "Papers", "Trials", "Trials per 100 Papers", "Against All Cancer"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		body.terms.slice().sort(function (a, b) {
			return perHundred(b) - perHundred(a) || b.papers - a.papers;
		}).forEach(function (term) {
			var row = rows.insertRow();
			termCell(row, term, elements.trialsTable);
			addCell(row, "td", util.formatNumber(term.papers));
			addCell(row, "td", util.formatNumber(term.trials));
			addCell(row, "td", formatRate(perHundred(term)));
			addCell(row, "td", scatterChart.formatRatio(perHundred(term) / rate));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All Cancer Research");
		addCell(total, "td", util.formatNumber(body.papers));
		addCell(total, "td", util.formatNumber(body.trials));
		addCell(total, "td", formatRate(rate));
		addCell(total, "td", "0%");

		elements.trialsTable.appendChild(table);
	}

	// ---- The term the tabs share ----

	// Chooses a term, at one of its places when it was chosen on the map. The map and
	// the ranks load again when next opened; the caller updates the open tab.
	function chooseTerm(term, place) {
		var same = state.term.ui === term.ui;

		picker.show(term);
		state.term = picker.current();
		state.mapPlace = place || (same ? state.mapPlace : null);
		stale.add("map");
		stale.add("ranks");
		writeAddress();
	}

	function chosenIds() {
		return picker.terms().map(function (term) { return term.ui; });
	}

	// A click on a dot, or on a name in a table: marks the term, as the temporary one
	// when it is not in the list.
	function showTerm(term) {
		chooseTerm(term);
		redrawTab();
	}

	function termName() {
		return state.term.name || state.term.ui;
	}

	// ---- Cancer map ----

	function parentOf(treeNumber) {
		var cut = treeNumber.lastIndexOf(".");
		return cut === -1 ? null : treeNumber.slice(0, cut);
	}

	// The listed terms by tree number, and the listed tree numbers under each.
	function mapIndex(body) {
		var byNumber = {};
		var children = {};

		body.terms.forEach(function (term) {
			(term.tree_numbers || []).forEach(function (number) {
				byNumber[number] = term;
				var parent = parentOf(number);
				(children[parent] = children[parent] || []).push(number);
			});
		});

		return {byNumber: byNumber, children: children};
	}

	// A color from orange (lost share) through gray (kept pace) to teal (gained), capped at halving and doubling.
	function growthColor(shareGrowth) {
		var neutral = getComputedStyle(document.documentElement).getPropertyValue("--neutral").trim() || "#eeeeee";
		var t = Math.max(-1, Math.min(1, Math.log2(1 + shareGrowth)));

		return t >= 0
			? d3.interpolateLab(neutral, util.colorFor(1))(t)
			: d3.interpolateLab(neutral, util.colorFor(2))(-t);
	}

	function refreshMap() {
		map.load(async function () {
			var body = await fetchGrowth();
			var term = state.term;
			var numbers = [];

			// A term left out of the answer still has places, to show what is around it.
			if (term.ui !== nav.topTerm.ui && !body.terms.some(function (item) { return item.ui === term.ui; })) {
				try {
					var found = await api.treeLocations(term.ui);
					term.name = found.name;
					numbers = found.locations.map(function (location) { return location.tree_number; });
				} catch (error) {
					// The map can be drawn from its top without them.
				}
			}

			return {growth: body, numbers: numbers};
		}, function (answer) {
			keepGrowth(answer.growth);
			state.mapNumbers = answer.numbers;
			placeMap(mapIndex(answer.growth));
			writeAddress();
		});
	}

	// Works out what the map shows from the chosen term and place: the level
	// of a term with subterms, or the level above with the term picked.
	function placeMap(index) {
		if (state.placeOnly && index.byNumber[state.mapPlace]) {
			picker.show(index.byNumber[state.mapPlace], {step: false});
			state.term = picker.current();
			stale.add("ranks");
		}

		state.placeOnly = false;

		var term = state.term;
		var number = null;

		state.mapPicked = null;
		state.mapMissing = false;

		if (term.ui === nav.topTerm.ui) {
			number = MAP_ROOT;
		} else {
			var numbers = Object.keys(index.byNumber).filter(function (item) {
				return index.byNumber[item].ui === term.ui;
			}).sort();

			number = numbers.indexOf(state.mapPlace) !== -1 ? state.mapPlace : numbers[0] || null;
		}

		if (!number) {
			var places = state.mapNumbers.filter(function (item) { return item.indexOf(MAP_ROOT + ".") === 0; }).sort();
			var place = places.indexOf(state.mapPlace) !== -1 ? state.mapPlace : places[0];

			state.mapMissing = true;
			state.mapPath = place ? levelAbove(index, place) : MAP_ROOT;
			return;
		}

		if (number !== MAP_ROOT) {
			term.name = index.byNumber[number].name;
		}

		if (number === MAP_ROOT || (index.children[number] || []).length) {
			state.mapPath = number;
		} else {
			state.mapPath = levelAbove(index, number);
			state.mapPicked = number;
		}
	}

	function renderMap() {
		var body = state.growth;

		elements.mapPicked.hidden = true;

		if (!body.terms.length) {
			map.empty("No cancer term has at least " + util.formatNumber(body.min_papers) + " papers in these years. Lower At Least to see more.");
			return;
		}

		var index = mapIndex(body);

		var shape = MAP_SHAPES[options().mapShape];
		var items = mapItems(body, index, state.mapPath, shape.levels);

		elements.mapChart.className = "chart " + shape.className;
		renderMapBreadcrumb(index);
		renderMapLegend();
		renderMapPicked(index);
		renderMapNotes(body, index, items, shape);

		if (state.mapMissing) {
			map.warn(termName() + " is not on the map: it has " + tooFewPapers(body));
		}

		if (!items.length) {
			elements.mapChart.innerHTML = "";
			elements.mapPicked.hidden = false;
			elements.mapPicked.textContent = "No subterms here have enough papers to show. Lower At Least above to see more.";
			return;
		}

		shape.draw(items, body, index, "Cancer terms under " + mapName(index, state.mapPath) + ", sized by papers a year in " + periodLabel(body.recent) + " and colored by the change in share of cancer papers");
	}

	// The terms under a tree number, each with the ones under it, for as many levels as asked.
	function mapItems(body, index, parent, levels) {
		var chosen = options();
		var field = MEASURES[chosen.measure].field;
		var seen = {};

		return (index.children[parent] || []).slice().sort().filter(function (number) {
			var ui = index.byNumber[number].ui;
			var first = !seen[ui];
			seen[ui] = true;
			return first;
		}).map(function (number) {
			var term = index.byNumber[number];
			var subterms = (index.children[number] || []).length;

			return {
				id: number,
				name: term.name,
				value: term.recent.per_year,
				color: growthColor(term.share_growth),
				zoomable: subterms > 0,
				children: levels > 1 ? mapItems(body, index, number, levels - 1) : [],
				lines: [
					scatterChart.formatRatio(1 + term[field]) + (chosen.measure === "share" ? " share" : " papers"),
					papersAYear(term.recent),
				],
				rows: [
					{name: "Papers a Year, " + periodLabel(body.earlier), value: d3.format(",.1~f")(term.earlier.per_year)},
					{name: "Papers a Year, " + periodLabel(body.recent), value: d3.format(",.1~f")(term.recent.per_year)},
					{name: "Change in Papers", value: scatterChart.formatRatio(1 + term.growth)},
					{name: "Change in Share", value: scatterChart.formatRatio(1 + term.share_growth)},
					{name: "Subterms Shown", value: subterms ? String(subterms) : "None"},
				].concat(addedRow(term, body)),
			};
		});
	}

	// The terms drawn on the map, fastest growing first.
	function mapTerms(index, items) {
		var terms = new Set();

		(function add(list) {
			list.forEach(function (item) {
				terms.add(index.byNumber[item.id]);
				add(item.children);
			});
		})(items);

		return Array.from(terms).sort(function (a, b) { return b.share_growth - a.share_growth; });
	}

	function papersAYear(period) {
		return d3.format(",.0f")(period.per_year) + " a year";
	}

	function drawMapSunburst(items, body, index, label) {
		var path = state.mapPath;
		var period = path === MAP_ROOT ? body.recent : index.byNumber[path].recent;

		sunburstChart.draw(elements.mapChart, {
			id: path,
			name: mapName(index, path),
			value: period.per_year,
			lines: [papersAYear(period)],
			children: items,
		}, {
			onSelect: function (item) { showOnMap(item.id); },
			onUp: path === MAP_ROOT ? null : function () { showOnMap(levelAbove(index, path)); },
			selected: state.mapPicked,
			label: label,
		});
	}

	function drawMapBoxes(items, body, index, label) {
		treemapChart.draw(elements.mapChart, items, {onSelect: function (item) { showOnMap(item.id); }, label: label});
	}

	// Chooses a place on the map: a term with subterms zooms in, and one without is picked, for its links.
	function showOnMap(number) {
		var index = mapIndex(state.growth);

		chooseTerm(number === MAP_ROOT ? nav.topTerm : index.byNumber[number], number);
		stale.delete("map"); // It has the data it needs.
		placeMap(index);
		map.redraw();
	}

	// The nearest listed level above a tree number: one can be left out for too few papers.
	function levelAbove(index, number) {
		do {
			number = parentOf(number) || MAP_ROOT;
		} while (number !== MAP_ROOT && !index.byNumber[number]);

		return number;
	}

	function mapName(index, number) {
		return number === MAP_ROOT ? "Neoplasms" : index.byNumber[number].name;
	}

	function renderMapBreadcrumb(index) {
		var list = document.createElement("ol");
		var path = [];

		for (var number = state.mapPath; number; number = parentOf(number)) {
			path.unshift(number);
		}

		path.forEach(function (number) {
			var item = document.createElement("li");

			if (number === state.mapPath) {
				item.setAttribute("aria-current", "page");
				item.textContent = mapName(index, number);
			} else if (number === MAP_ROOT || index.byNumber[number]) {
				var button = document.createElement("button");
				button.type = "button";
				button.className = "link";
				button.textContent = mapName(index, number);
				button.addEventListener("click", function () { showOnMap(number); });
				item.appendChild(button);
			} else {
				return; // A level left out for too few papers.
			}

			list.appendChild(item);
		});

		elements.mapBreadcrumb.innerHTML = "";
		elements.mapBreadcrumb.appendChild(list);
	}

	function renderMapLegend() {
		var steps = d3.range(-1, 1.001, 0.25).map(function (t) { return growthColor(Math.pow(2, t) - 1); });

		elements.mapLegend.innerHTML = "";

		var lost = document.createElement("span");
		lost.textContent = "Lost Share −50% or More";

		var ramp = document.createElement("span");
		ramp.className = "ramp";
		ramp.style.background = "linear-gradient(to right, " + steps.join(", ") + ")";

		var gained = document.createElement("span");
		gained.textContent = "Gained +100% or More";

		elements.mapLegend.appendChild(lost);
		elements.mapLegend.appendChild(ramp);
		elements.mapLegend.appendChild(gained);
	}

	// The numbers of the term picked, or else of the level shown.
	function renderMapPicked(index) {
		var number = index.byNumber[state.mapPicked] ? state.mapPicked : state.mapPath;
		var term = index.byNumber[number];

		elements.mapPicked.innerHTML = "";
		elements.mapPicked.hidden = !term;

		if (!term) {
			return;
		}

		var name = document.createElement("strong");
		name.textContent = term.name;
		elements.mapPicked.appendChild(name);
		elements.mapPicked.appendChild(document.createTextNode(
			scatterChart.formatRatio(1 + term.share_growth) + " in share, " + scatterChart.formatRatio(1 + term.growth) + " in papers."
		));
	}

	function renderMapNotes(body, index, items, shape) {
		var notes = [
			"Color is the change in the term's share of cancer papers from " + periodLabel(body.earlier) + ": teal gained ground, orange lost it, and gray kept pace with cancer research. The color stops getting stronger past halving or doubling.",
			shape.note(periodLabel(body.recent)),
			"A term that sits in two places in the cancer tree, as many histologic types do, appears in both, with the same papers.",
			"As on Rising and Falling, terms with fewer than " + util.formatNumber(body.min_papers) + " papers in the two periods, or none in one of them, are left out, along with their subterms. Lower At Least to see more of the tree.",
		];

		if (items.some(function (item) { return item.zoomable; })) {
			notes.push(shape.zoomNote);
		}

		cautions.show(map, cautions.find([addedCaution(mapTerms(index, items), body)]), notes);
		panel.notes(elements.mapNotes, notes);
	}

	// ---- Ranks by decade ----

	function setRanksTerm(term) {
		chooseTerm(term);
		stale.delete("ranks");
		refreshRanks();
	}

	function refreshRanks() {
		writeAddress();
		renderRanksBreadcrumb();

		var ui = state.term.ui;
		var majorOnly = options().majorOnly;

		ranks.load(async function () {
			var body = await api.subtermCounts(ui, {majorOnly: majorOnly, limit: MAX_SUBTERMS});

			// A term with no subterms is ranked among those of the term above it.
			if (!body.subterm_count && body.ancestors.length) {
				var above = body.ancestors[body.ancestors.length - 1];

				return {
					result: await api.subtermCounts(above.ui, {majorOnly: majorOnly, limit: MAX_SUBTERMS}),
					marked: body.term,
				};
			}

			return {result: body, marked: null};
		}, function (answer) {
			state.ranks = answer.result;
			state.ranksMarked = answer.marked;

			if (state.term.ui === ui) {
				state.term.name = (answer.marked || answer.result.term).name;
				picker.setNames([state.term]);
			}

			renderRanksBreadcrumb();
		});

		// A note says which years are provisional; the ranks do not wait for it.
		if (state.provisionalFrom === null) {
			fetchGrowth().then(ranks.redraw, function () {});
		}
	}

	function renderRanksBreadcrumb() {
		var list = document.createElement("ol");
		var term = state.term;
		var ancestors = [];

		if (state.ranksMarked && state.ranksMarked.ui === term.ui) {
			ancestors = state.ranks.ancestors.concat(state.ranks.term);
		} else if (state.ranks && state.ranks.term.ui === term.ui) {
			ancestors = state.ranks.ancestors;
		}

		ancestors.forEach(function (term) {
			var item = document.createElement("li");
			var button = document.createElement("button");
			button.type = "button";
			button.className = "link";
			button.textContent = term.name;
			button.title = "Rank the Subterms of " + term.name;
			button.addEventListener("click", function () { setRanksTerm(term); });
			item.appendChild(button);
			list.appendChild(item);
		});

		var current = document.createElement("li");
		current.setAttribute("aria-current", "page");
		current.textContent = term.name || term.ui;
		list.appendChild(current);

		elements.ranksBreadcrumb.innerHTML = "";
		elements.ranksBreadcrumb.appendChild(list);
	}

	// Decades as {start, end, label}, oldest first, the newest MAX_DECADES with papers.
	function decades(result) {
		if (result.start_year === null) {
			return [];
		}

		var list = [];

		for (var start = Math.floor(result.start_year / 10) * 10; start <= result.end_year; start += 10) {
			var end = Math.min(start + 9, result.end_year);
			var label = start + "s" + (end < start + 9 ? " (to " + end + ")" : "");
			list.push({start: start, end: end, label: label});
		}

		return list.slice(-MAX_DECADES);
	}

	// Each subterm's papers and rank in each decade; rank is null with no papers.
	function rankSeries(result, columns) {
		var series = result.subterms.map(function (subterm) {
			return {
				ui: subterm.ui,
				name: subterm.name,
				values: columns.map(function (column) {
					return d3.sum(subterm.counts, function (item) {
						return item.year >= column.start && item.year <= column.end ? item.papers : 0;
					});
				}),
			};
		});

		columns.forEach(function (_, i) {
			var ranked = series
				.filter(function (s) { return s.values[i] > 0; })
				.sort(function (a, b) { return b.values[i] - a.values[i] || a.name.localeCompare(b.name); });

			series.forEach(function (s) {
				s.ranks = s.ranks || [];
				s.ranks[i] = {rank: null, value: s.values[i]};
			});

			ranked.forEach(function (s, index) {
				s.ranks[i].rank = index + 1;
			});
		});

		// Colors for the top eight in the newest decade; the rest are gray.
		var last = columns.length - 1;
		series
			.filter(function (s) { return s.ranks[last].rank !== null; })
			.sort(function (a, b) { return a.ranks[last].rank - b.ranks[last].rank; })
			.slice(0, 8)
			.forEach(function (s, index) { s.color = util.colorFor(index + 1); });

		return series;
	}

	function renderRanks() {
		var result = state.ranks;

		var name = result.term.name;
		var columns = decades(result);

		if (!result.subterm_count) {
			ranks.empty(name + " has no subterms in MeSH, so there is nothing to rank. Choose a term higher up.");
			return;
		}

		if (!columns.length) {
			ranks.empty("No papers for " + name + ".");
			return;
		}

		var series = rankSeries(result, columns);

		bumpChart.draw(elements.ranksChart, columns.map(function (c) { return c.label; }), series, {
			shortColumns: columns.map(function (c) { return "’" + String(c.start).slice(2) + "s"; }),
			selected: state.ranksMarked && state.ranksMarked.ui,
			onSelect: function (s) { setRanksTerm(s); },
			label: "Ranks of the subterms of " + name + " by papers in each decade",
		});

		var notes = [
			"Each decade ranks the subterms of " + name + " by their papers in it, with narrower terms, as on the Breakdown page with full counting: a paper in two subterms counts for both. A subterm with no papers in a decade is not ranked there, which leaves a gap in its line.",
			"Colors mark the top eight in the newest decade. Point at a line, or tap it, to see its rank and papers in every decade.",
		];

		if (result.other) {
			notes.push(name + " has " + result.subterm_count + " subterms; only the " + result.subterms.length + " with the most papers overall are ranked.");
		}

		var lastColumn = columns[columns.length - 1];

		if (lastColumn.end < lastColumn.start + 9) {
			notes.unshift("The newest decade is not over: it counts " + lastColumn.start + " to " + lastColumn.end + " only, so compare its ranks, not its papers, with the decades before.");
		}

		if (state.provisionalFrom !== null && lastColumn.end >= state.provisionalFrom) {
			notes.push("The newest decade includes provisional years (from " + state.provisionalFrom + " on), whose counts will still rise as papers are indexed.");
		}

		if (options().majorOnly) {
			notes.push("Major Topic Only: a paper counts only when the subterm, or a narrower one, is one of its main subjects.");
		}

		if (state.ranksMarked) {
			var shown = series.some(function (s) { return s.ui === state.ranksMarked.ui; });

			notes.unshift(state.ranksMarked.name + " has no subterms, so these are the subterms of " + name + (shown ? ", with " + state.ranksMarked.name + " in bold." : ". It has too few papers to be listed among them."));
		}

		var last = columns.length - 1;
		var newestFirst = series.slice().sort(function (a, b) {
			return (a.ranks[last].rank || Infinity) - (b.ranks[last].rank || Infinity);
		});

		cautions.show(ranks, cautions.find([
			cautions.added(newestFirst, [Math.max(columns[0].start, result.start_year), result.end_year], {narrower: true}),
		]), notes);
		panel.notes(elements.ranksNotes, notes);
		renderRanksTable(result, columns, series);
	}

	function renderRanksTable(result, columns, series) {
		elements.ranksTable.innerHTML = "";
		elements.ranksTableTitle.textContent = "Ranks of the Subterms of " + result.term.name;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		addCell(head, "th", "Subterm");
		columns.forEach(function (column) { addCell(head, "th", column.label); });

		var body = table.createTBody();
		var last = columns.length - 1;

		// In the order of the newest decade, unranked last.
		series.slice().sort(function (a, b) {
			return (a.ranks[last].rank || Infinity) - (b.ranks[last].rank || Infinity) || a.name.localeCompare(b.name);
		}).forEach(function (s) {
			var row = body.insertRow();
			var cell = document.createElement("td");
			var swatch = document.createElement("span");

			swatch.className = s.color ? "swatch" : "swatch reference";
			swatch.style.background = s.color || null;
			cell.appendChild(swatch);
			cell.appendChild(document.createTextNode(" "));
			cell.appendChild(termButton(s, function () { setRanksTerm(s); }));
			row.className = s.ui === state.term.ui ? "marked" : "";
			row.appendChild(cell);

			s.ranks.forEach(function (r) {
				addCell(row, "td", r.rank === null ? "–" : "#" + r.rank + " (" + util.formatNumber(r.value) + ")");
			});
		});

		elements.ranksTable.appendChild(table);
	}

	// ---- NIH's cancer categories ----

	// Over the typed years, else the recent period of Rising and Falling, else the server's default.
	function refreshCategories() {
		var typed = typedPeriod(options().categoryYears);

		categories.load(async function () {
			var recent = null;

			if (!typed) {
				try {
					recent = (await fetchGrowth()).recent;
				} catch (error) {
					// The categories do not need PubMed.
				}
			}

			return api.cancerCategories({years: typed || (recent ? [recent.start_year, recent.end_year] : null)});
		}, function (body) {
			state.categories = body;
		});
	}

	function fiscalLabel(body) {
		return body.start_year === body.end_year ? "FY" + body.start_year : "FY" + body.start_year + "–FY" + body.end_year;
	}

	function renderCategories() {
		var body = state.categories;

		elements.categoriesTable.innerHTML = "";

		if (body.start_year !== null) {
			elements.categoriesStart.placeholder = String(body.start_year);
			elements.categoriesEnd.placeholder = String(body.end_year);
		}

		var span = body.start_year === null ? "" : fiscalLabel(body);
		var cancer = body.categories.filter(function (item) { return item.name === "Cancer"; })[0];

		if (!body.categories.length) {
			categories.empty("NIH's cancer categories have no dollars" + (span ? " in " + span : "") + ".");
			return;
		}

		elements.categoriesSummary.textContent = cancer
			? "NIH counted " + util.formatDollars(cancer.dollars) + " as cancer research in " + span + ", over " +
				util.formatNumber(cancer.awards) + " projects. The other " + (body.categories.length - 1) + " cancer categories below overlap with it and with each other."
			: "NIH's cancer categories in " + span + ".";

		panel.notes(elements.categoriesNotes, [
			"The categories overlap: a lung cancer award is in Cancer and Lung Cancer alike, and an award on several cancers is in each. They add up to more than Cancer.",
			"These are NIH's own numbers, not traced through papers. NIH's RCDC system tags each award with its spending categories from the award's text, from FY2008 on, and an award counts in full in every category it has.",
			"Some categories began later than others, and NIH renames them now and then: Colo-Rectal Cancer became Colorectal Cancer in FY2024, and both count here. Since gives the first fiscal year a category has awards.",
			"Click a category to add its cancer term to the chosen ones, or to remove it. One that cannot be clicked, such as Cancer Genomics, matches no cancer term in MeSH.",
			"Dollars are what each award got in each fiscal year, October to September, not adjusted for inflation. The parts of center grants are not counted on their own, since their parent's dollars include them.",
		]);

		elements.categoriesTableTitle.textContent = "NIH's Cancer Categories, " + span;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Category", "NIH Dollars", "Projects", "Share of Cancer", "Since"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		body.categories.forEach(function (item) {
			var row = rows.insertRow();
			var name = item.names.length > 1 ? item.name + " (Also " + item.names.slice(1).join(", ") + ")" : item.name;

			// The category's name is NIH's, so the term's own is looked up.
			if (item.ui) {
				termCell(row, {ui: item.ui, name: null}, elements.categoriesTable, name);
			} else {
				addCell(row, "td", name);
			}

			addCell(row, "td", util.formatDollars(item.dollars));
			addCell(row, "td", util.formatNumber(item.awards));
			addCell(row, "td", cancer ? util.formatPercent(100 * item.dollars / cancer.dollars) : "–");
			addCell(row, "td", item.first_year === null ? "–" : "FY" + item.first_year);
		});

		elements.categoriesTable.appendChild(table);
	}

	// ---- Shared bits ----

	function termButton(term, choose, text) {
		var button = document.createElement("button");

		button.type = "button";
		button.className = "link";
		button.dataset.term = term.ui;
		button.textContent = text || term.name;
		button.title = "Choose This Term";
		button.addEventListener("click", choose);
		return button;
	}

	// The name of a table's row, which marks its term as its dot does. The table is
	// drawn again, so it goes back to where it was scrolled.
	function termCell(row, term, table, text) {
		var cell = document.createElement("td");
		var isChosen = chosenIds().indexOf(term.ui) !== -1;
		var button = termButton(term, function () {
			var top = table.scrollTop;

			showTerm(term);
			table.scrollTop = top;
			table.querySelector('[data-term="' + term.ui + '"]').focus({preventScroll: true});
		}, text);

		cell.appendChild(button);
		row.className = isChosen ? "marked" : "";
		row.appendChild(cell);
	}

	function addCell(row, tag, text) {
		var cell = document.createElement(tag);
		cell.textContent = text;
		row.appendChild(cell);
	}

	// ---- Address bar ----

	function readAddress() {
		var params = new URLSearchParams(window.location.search);

		[["earlier", elements.earlierStart, elements.earlierEnd], ["recent", elements.recentStart, elements.recentEnd]].forEach(function (period) {
			var match = /^(\d{4})-(\d{4})$/.exec(params.get(period[0]) || "");
			period[1].value = match ? match[1] : "";
			period[2].value = match ? match[2] : "";
		});

		elements.measure.value = params.get("measure") === "papers" ? "papers" : "share";
		elements.minPapers.value = /^\d+$/.test(params.get("min") || "") ? params.get("min") : "";
		elements.majorOnly.checked = params.get("major") === "1";

		var dollarYears = /^(\d{4})-(\d{4})$/.exec(params.get("dyears") || "");
		elements.dollarsStart.value = dollarYears ? dollarYears[1] : "";
		elements.dollarsEnd.value = dollarYears ? dollarYears[2] : "";
		elements.includeCenters.checked = params.get("centers") === "1";

		var trialYears = /^(\d{4})-(\d{4})$/.exec(params.get("tyears") || "");
		elements.trialsStart.value = trialYears ? trialYears[1] : "";
		elements.trialsEnd.value = trialYears ? trialYears[2] : "";
		elements.trialsMinPapers.value = /^\d+$/.test(params.get("tmin") || "") ? params.get("tmin") : "";

		var mapPath = params.get("map");

		if (/^C04(\.\d+)*$/.test(mapPath || "")) {
			state.mapPlace = mapPath;
		}

		elements.mapShape.value = params.get("shape") === "boxes" ? "boxes" : "sunburst";

		picker.read();

		// An older link has a term for the ranks (ranks), and a place of its own for the map.
		if (!params.has("term")) {
			var older = /^D\d+$/.exec(params.get("ranks") || "");

			state.placeOnly = Boolean(state.mapPlace) && (params.get("tab") === "map" || !older);

			if (older && !state.placeOnly) {
				picker.setTerms([{ui: older[0], name: null}]);
			}
		}

		state.term = picker.current(); // The name can arrive later.

		var cyears = /^(\d{4})-(\d{4})$/.exec(params.get("cyears") || "");
		elements.categoriesStart.value = cyears ? cyears[1] : "";
		elements.categoriesEnd.value = cyears ? cyears[2] : "";
		updateFilters();

		startTab = TABS[params.get("tab")] ? params.get("tab") : Object.keys(TABS).find(function (id) {
			return TABS[id].params.some(function (name) { return params.has(name); });
		}) || "growth";
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		params.set("tab", tabs.current() || startTab);

		[["earlier", chosen.earlier], ["recent", chosen.recent], ["cyears", chosen.categoryYears]].forEach(function (period) {
			if (typedPeriod(period[1])) {
				params.set(period[0], period[1][0] + "-" + period[1][1]);
			}
		});

		if (chosen.measure !== "share") {
			params.set("measure", chosen.measure);
		}

		if (chosen.minPapers) {
			params.set("min", String(chosen.minPapers));
		}

		if (chosen.majorOnly) {
			params.set("major", "1");
		}

		if (typedPeriod(chosen.dollarYears)) {
			params.set("dyears", chosen.dollarYears[0] + "-" + chosen.dollarYears[1]);
		}

		if (chosen.includeCenters) {
			params.set("centers", "1");
		}

		if (typedPeriod(chosen.trialYears)) {
			params.set("tyears", chosen.trialYears[0] + "-" + chosen.trialYears[1]);
		}

		if (chosen.trialMinPapers) {
			params.set("tmin", String(chosen.trialMinPapers));
		}

		picker.write(params);

		if (state.mapPlace && state.mapPlace !== MAP_ROOT) {
			params.set("map", state.mapPlace);
		}

		if (chosen.mapShape !== "sunburst") {
			params.set("shape", chosen.mapShape);
		}

		nav.writeAddress(params);
		nav.render(elements.nav, "landscape");
	}

	addressTerms.check(elements.message, start);
})();
