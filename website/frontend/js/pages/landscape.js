/*
 * The Landscape page: where cancer research is moving, with no term to
 * pick first.
 *
 * Rising and falling (term-growth): every cancer term as a dot, by its
 * recent papers a year (across) and its growth from an earlier period to
 * a recent one (up). By default growth is the change in the term's share
 * of cancer papers, so a term that only keeps pace with cancer research
 * sits on the "keeps pace" line; Show switches to the change in papers.
 * Clicking a dot offers the term on the other pages.
 *
 * Ranks by decade (subterm-counts): the subterms of one term, ranked by
 * papers in each decade, as a bump chart. Clicking a name ranks that
 * subterm's own subterms; the breadcrumb goes back up.
 *
 * The view is kept in the address bar
 * (landscape.html?earlier=2010-2014&recent=2018-2022&measure=papers&min=50&major=1&ranks=D009371).
 */

(function () {
	var RANKS_TERM = {ui: "D009371", name: "Neoplasms by Site"};

	// The most subterms subterm-counts lists one by one.
	var MAX_SUBTERMS = 20;

	// The newest decades the bump chart shows.
	var MAX_DECADES = 6;

	// Dots with names: the fastest risers and fallers among the bigger terms, and the biggest terms.
	var LABEL_EXTREMES = 6;
	var LABEL_BIGGEST = 3;

	var MEASURES = {
		share: {
			field: "share_growth",
			axis: "Change in share of cancer papers",
			note: "Up is a term gaining ground: its share of cancer papers grew from the earlier period to the recent one. A term on the dashed line kept pace with cancer research as a whole, so it grew only as much as all cancer papers did.",
		},
		papers: {
			field: "growth",
			axis: "Change in papers a year",
			note: "Up is more papers a year in the recent period than in the earlier one. This includes the growth of PubMed itself: the dashed line is all cancer papers, so a term above it gained ground and a term below it lost ground, even if its own count grew.",
		},
	};

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		majorOnly: document.getElementById("major-only"),
		message: document.getElementById("message"),
		earlierStart: document.getElementById("earlier-start"),
		earlierEnd: document.getElementById("earlier-end"),
		recentStart: document.getElementById("recent-start"),
		recentEnd: document.getElementById("recent-end"),
		measure: document.getElementById("measure"),
		minPapers: document.getElementById("min-papers"),
		growthSection: document.querySelector(".growth-section"),
		growthSummary: document.getElementById("growth-summary"),
		growthChart: document.getElementById("growth-chart"),
		picked: document.getElementById("picked"),
		growthNotes: document.getElementById("growth-notes"),
		growthTable: document.getElementById("growth-table"),
		growthTableTitle: document.getElementById("growth-table-title"),
		ranksSection: document.querySelector(".ranks-section"),
		ranksBreadcrumb: document.getElementById("ranks-breadcrumb"),
		ranksMessage: document.getElementById("ranks-message"),
		ranksChart: document.getElementById("ranks-chart"),
		ranksNotes: document.getElementById("ranks-notes"),
		ranksTable: document.getElementById("ranks-table"),
		ranksTableTitle: document.getElementById("ranks-table-title"),
	};

	var state = {
		growth: null, // the last term-growth response
		growthError: null,
		picked: null, // ui of the dot clicked
		ranksTerm: RANKS_TERM, // {ui, name}
		ranks: null, // the last subterm-counts response
		provisionalFrom: null,
	};

	var growthLoad = 0;
	var ranksLoad = 0;

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();

		elements.majorOnly.addEventListener("change", function () {
			refreshGrowth();
			refreshRanks();
		});

		[elements.earlierStart, elements.earlierEnd, elements.recentStart, elements.recentEnd, elements.minPapers].forEach(function (input) {
			input.addEventListener("change", refreshGrowth);
		});

		elements.measure.addEventListener("change", function () {
			writeAddress();
			renderGrowth();
		});

		util.onRedraw(function () {
			renderGrowth();
			renderRanks();
		});

		checkStores();
		refreshGrowth();
		refreshRanks();
	}

	async function checkStores() {
		var problem = await util.checkStores(["pubmed", "mesh"]);

		if (problem) {
			showMessage(problem, true);
		}
	}

	function options() {
		return {
			majorOnly: elements.majorOnly.checked,
			earlier: [util.parseYear(elements.earlierStart.value), util.parseYear(elements.earlierEnd.value)],
			recent: [util.parseYear(elements.recentStart.value), util.parseYear(elements.recentEnd.value)],
			measure: MEASURES[elements.measure.value] ? elements.measure.value : "share",
			minPapers: parseInt(elements.minPapers.value, 10) > 0 ? parseInt(elements.minPapers.value, 10) : null,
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

	async function refreshGrowth() {
		writeAddress();

		var chosen = options();
		var number = ++growthLoad;

		elements.growthSummary.textContent = "Loading…";
		elements.growthSummary.classList.remove("error");

		try {
			var body = await api.termGrowth({
				majorOnly: chosen.majorOnly,
				earlier: typedPeriod(chosen.earlier),
				recent: typedPeriod(chosen.recent),
				minPapers: chosen.minPapers,
			});
		} catch (error) {
			if (number === growthLoad) {
				state.growth = null;
				state.growthError = "Could not compare the terms: " + error.message;
				renderGrowth();
			}

			return;
		}

		if (number !== growthLoad) {
			return;
		}

		state.growth = body;
		state.growthError = null;
		state.provisionalFrom = body.provisional_from;
		renderGrowth();
		renderRanks(); // The provisional years are known now.
	}

	function renderGrowth() {
		var body = state.growth;

		elements.growthChart.innerHTML = "";
		elements.growthNotes.innerHTML = "";
		elements.growthTable.innerHTML = "";
		elements.picked.hidden = true;
		elements.growthSummary.classList.toggle("error", Boolean(state.growthError));

		if (!body) {
			elements.growthSummary.textContent = state.growthError || "";
			return;
		}

		[["earlierStart", "earlier", "start_year"], ["earlierEnd", "earlier", "end_year"], ["recentStart", "recent", "start_year"], ["recentEnd", "recent", "end_year"]].forEach(function (field) {
			elements[field[0]].placeholder = String(body[field[1]][field[2]]);
		});

		elements.minPapers.placeholder = String(body.min_papers);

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
			renderGrowthNotes(body, chosen);
			return;
		}

		var points = growthPoints(body, chosen);

		scatterChart.draw(elements.growthChart, points, {
			xLabel: "Papers a year, " + recent + " (log scale)",
			yLabel: measure.axis + " (log scale)",
			references: chosen.measure === "share"
				? [{y: 1, name: "Keeps pace with cancer research"}]
				: [{y: 1, name: "No change"}, {y: 1 + body.growth, name: "All cancer papers " + scatterChart.formatRatio(1 + body.growth)}],
			selected: state.picked,
			onSelect: function (point) {
				state.picked = point.id;
				renderGrowth();
			},
			label: measure.axis + " from " + earlier + " to " + recent + " against papers a year, for every cancer term shown",
		});

		renderPicked(body);
		renderGrowthNotes(body, chosen);
		renderGrowthTable(body, chosen);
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
					{name: "Papers a year, " + earlier, value: d3.format(",.1~f")(term.earlier.per_year)},
					{name: "Papers a year, " + recent, value: d3.format(",.1~f")(term.recent.per_year)},
					{name: "Change in papers", value: scatterChart.formatRatio(1 + term.growth)},
					{name: "Change in share", value: scatterChart.formatRatio(1 + term.share_growth)},
				],
			};
		});

		// Names for the fastest risers and fallers among the bigger half, and the biggest terms.
		var median = d3.median(points, function (p) { return p.x; });
		var bigger = points.filter(function (p) { return p.x >= median; }).sort(function (a, b) { return b.y - a.y; });
		var labelled = bigger.slice(0, LABEL_EXTREMES).concat(bigger.slice(-LABEL_EXTREMES));

		points.slice().sort(function (a, b) { return b.x - a.x; }).slice(0, LABEL_BIGGEST).forEach(function (p) {
			labelled.push(p);
		});

		labelled.forEach(function (p) { p.label = true; });

		var picked = points.filter(function (p) { return p.id === state.picked; })[0];

		if (picked) {
			picked.label = true;
		}

		return points;
	}

	// The clicked term, with links to look at it more closely.
	function renderPicked(body) {
		var term = body.terms.filter(function (item) { return item.ui === state.picked; })[0];

		elements.picked.innerHTML = "";
		elements.picked.hidden = !term;

		if (!term) {
			return;
		}

		var name = document.createElement("strong");
		name.textContent = term.name;
		elements.picked.appendChild(name);
		elements.picked.appendChild(document.createTextNode(
			scatterChart.formatRatio(1 + term.share_growth) + " in share, " + scatterChart.formatRatio(1 + term.growth) + " in papers."
		));

		termLinks(term).forEach(function (link) {
			elements.picked.appendChild(link);
		});

		var rank = document.createElement("button");
		rank.type = "button";
		rank.className = "link";
		rank.textContent = "Rank its subterms";
		rank.addEventListener("click", function () {
			setRanksTerm(term);
			elements.ranksSection.scrollIntoView({behavior: "smooth"});
		});
		elements.picked.appendChild(rank);
	}

	// Links to a term on the pages that show one term.
	function termLinks(term) {
		return nav.pages
			.filter(function (page) { return page.id === "trends" || page.id === "breakdown" || page.id === "profile"; })
			.map(function (page) {
				var link = document.createElement("a");
				link.href = page.href + "?term=" + encodeURIComponent(term.ui);
				link.textContent = page.title;
				link.title = page.description + ": " + term.name;
				return link;
			});
	}

	function renderGrowthNotes(body, chosen) {
		var notes = [
			MEASURES[chosen.measure].note,
			"Both axes are logarithmic. Across, each step is ten times more papers. Up, doubling (+100%) and halving (−50%) are the same distance from no change. Blue dots gained ground and orange dots lost it, measured by their share of cancer papers, whichever change is shown.",
			"A term counts its papers with narrower terms, as on Trends, so a broad term like Neoplasms by Site includes its subterms. Neoplasms itself is left out, since it is all cancer papers.",
			"A term added to MeSH recently can look like it grew fast: papers before it existed were indexed with a broader term. Terms with too few papers are left out because their growth is mostly noise; change At least to see more or fewer.",
		];

		if (!typedPeriod(options().earlier) || !typedPeriod(options().recent)) {
			notes.push("By default the recent period is the newest five years that are not provisional, and the earlier period the five years before. Type years above to compare others.");
		}

		if (state.provisionalFrom !== null && body.recent.end_year >= state.provisionalFrom) {
			notes.push("The recent period includes provisional years (from " + state.provisionalFrom + " on): many recent papers are not indexed with MeSH terms yet, so their counts will still rise.");
		}

		if (chosen.majorOnly) {
			notes.push("Major topic only: a paper counts only when the term, or a narrower one, is one of its main subjects, as marked by NLM's indexers. Cancer papers are counted the same way.");
		}

		addNotes(elements.growthNotes, notes);
	}

	function renderGrowthTable(body, chosen) {
		var field = MEASURES[chosen.measure].field;
		var earlier = periodLabel(body.earlier);
		var recent = periodLabel(body.recent);
		var terms = body.terms.slice().sort(function (a, b) { return b[field] - a[field]; });

		elements.growthTableTitle.textContent = "Cancer terms: papers a year, " + earlier + " against " + recent;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Term", earlier, recent, "Change in Papers", "Change in Share", ""].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		terms.forEach(function (term) {
			var row = rows.insertRow();
			addCell(row, "td", term.name);
			addCell(row, "td", d3.format(",.1~f")(term.earlier.per_year));
			addCell(row, "td", d3.format(",.1~f")(term.recent.per_year));
			addCell(row, "td", scatterChart.formatRatio(1 + term.growth));
			addCell(row, "td", scatterChart.formatRatio(1 + term.share_growth));

			var actions = document.createElement("td");
			actions.className = "actions";
			termLinks(term).forEach(function (link) { actions.appendChild(link); });
			row.appendChild(actions);
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All cancer papers");
		addCell(total, "td", d3.format(",.1~f")(body.earlier.per_year));
		addCell(total, "td", d3.format(",.1~f")(body.recent.per_year));
		addCell(total, "td", scatterChart.formatRatio(1 + body.growth));
		addCell(total, "td", "0%");
		addCell(total, "td", "");

		elements.growthTable.appendChild(table);
	}

	// ---- Ranks by decade ----

	function setRanksTerm(term) {
		state.ranksTerm = {ui: term.ui, name: term.name};
		refreshRanks();
	}

	async function refreshRanks() {
		writeAddress();
		renderRanksBreadcrumb();

		var number = ++ranksLoad;

		elements.ranksMessage.textContent = "Loading…";
		elements.ranksMessage.classList.remove("error");

		try {
			var body = await api.subtermCounts(state.ranksTerm.ui, {majorOnly: options().majorOnly, limit: MAX_SUBTERMS});
		} catch (error) {
			if (number === ranksLoad) {
				state.ranks = null;
				elements.ranksChart.innerHTML = "";
				elements.ranksTable.innerHTML = "";
				elements.ranksNotes.innerHTML = "";
				elements.ranksMessage.textContent = "Could not load the ranks: " + error.message;
				elements.ranksMessage.classList.add("error");
			}

			return;
		}

		if (number !== ranksLoad) {
			return;
		}

		state.ranks = body;
		state.ranksTerm = body.term;
		writeAddress();
		renderRanksBreadcrumb();
		renderRanks();
	}

	function renderRanksBreadcrumb() {
		var list = document.createElement("ol");
		var ancestors = state.ranks && state.ranks.term.ui === state.ranksTerm.ui ? state.ranks.ancestors : [];

		ancestors.forEach(function (term) {
			var item = document.createElement("li");
			var button = document.createElement("button");
			button.type = "button";
			button.className = "link";
			button.textContent = term.name;
			button.title = "Rank the subterms of " + term.name;
			button.addEventListener("click", function () { setRanksTerm(term); });
			item.appendChild(button);
			list.appendChild(item);
		});

		var current = document.createElement("li");
		current.setAttribute("aria-current", "page");
		current.textContent = state.ranksTerm.name;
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
				selectable: subterm.has_subterms,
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

		elements.ranksChart.innerHTML = "";
		elements.ranksChart.style.height = "";
		elements.ranksTable.innerHTML = "";
		elements.ranksNotes.innerHTML = "";

		if (!result) {
			return;
		}

		var name = result.term.name;
		var columns = decades(result);

		if (!result.subterm_count) {
			elements.ranksMessage.textContent = name + " has no subterms in MeSH, so there is nothing to rank. Choose a term higher up.";
			return;
		}

		if (!columns.length) {
			elements.ranksMessage.textContent = "No papers for " + name + ".";
			return;
		}

		elements.ranksMessage.textContent = "";

		var series = rankSeries(result, columns);

		bumpChart.draw(elements.ranksChart, columns.map(function (c) { return c.label; }), series, {
			onSelect: function (s) { setRanksTerm(s); },
			label: "Ranks of the subterms of " + name + " by papers in each decade",
		});

		var notes = [
			"Each decade ranks the subterms of " + name + " by their papers in it, with narrower terms, as on the Breakdown page with full counting: a paper in two subterms counts for both. A subterm with no papers in a decade is not ranked there, which leaves a gap in its line.",
			"Colors mark the top eight in the newest decade. Hover a line to see its rank and papers in every decade; click an underlined name to rank its own subterms.",
		];

		if (result.other) {
			notes.push(name + " has " + result.subterm_count + " subterms; only the " + result.subterms.length + " with the most papers overall are ranked.");
		}

		var lastColumn = columns[columns.length - 1];

		if (lastColumn.end < lastColumn.start + 9) {
			notes.push("The newest decade is not over: it counts " + lastColumn.start + " to " + lastColumn.end + " only, so compare its ranks, not its papers, with the decades before.");
		}

		if (state.provisionalFrom !== null && lastColumn.end >= state.provisionalFrom) {
			notes.push("It includes provisional years (from " + state.provisionalFrom + " on), whose counts will still rise as papers are indexed.");
		}

		if (options().majorOnly) {
			notes.push("Major topic only: a paper counts only when the subterm, or a narrower one, is one of its main subjects.");
		}

		addNotes(elements.ranksNotes, notes);
		renderRanksTable(result, columns, series);
	}

	function renderRanksTable(result, columns, series) {
		elements.ranksTableTitle.textContent = "Ranks of the subterms of " + result.term.name;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		addCell(head, "th", "Subterm");
		columns.forEach(function (column) { addCell(head, "th", column.label); });
		addCell(head, "th", "");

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
			cell.appendChild(document.createTextNode(" " + s.name));
			row.appendChild(cell);

			s.ranks.forEach(function (r) {
				addCell(row, "td", r.rank === null ? "–" : "#" + r.rank + " (" + util.formatNumber(r.value) + ")");
			});

			var actions = document.createElement("td");
			actions.className = "actions";
			termLinks(s).forEach(function (link) { actions.appendChild(link); });
			row.appendChild(actions);
		});

		elements.ranksTable.appendChild(table);
	}

	// ---- Shared bits ----

	function addNotes(list, notes) {
		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			list.appendChild(item);
		});
	}

	function addCell(row, tag, text) {
		var cell = document.createElement(tag);
		cell.textContent = text;
		row.appendChild(cell);
	}

	function showMessage(text, isError) {
		util.showMessage(elements.message, text, isError);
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

		var ranks = params.get("ranks");

		if (/^D\d+$/.test(ranks || "")) {
			state.ranksTerm = {ui: ranks, name: ranks}; // The name arrives with the first answer.
		}
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		[["earlier", chosen.earlier], ["recent", chosen.recent]].forEach(function (period) {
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

		if (state.ranksTerm.ui !== RANKS_TERM.ui) {
			params.set("ranks", state.ranksTerm.ui);
		}

		var query = params.toString();
		history.replaceState(null, "", window.location.pathname + (query ? "?" + query : ""));
		nav.render(elements.nav, "landscape");
	}

	start();
})();
