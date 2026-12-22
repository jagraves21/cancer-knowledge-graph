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
 * Drugs and techniques: a heatmap of the MeSH descriptors from the drugs
 * (D) or techniques (E) branch indexed on the most of the term's papers
 * (co-topics), by year, shaded by their share of the term's papers or by
 * papers.
 *
 * Funding: the share of the term's papers that list a grant, as a gray
 * line, and the funders on the most papers (by agency or country), one
 * line each. A paper listing several funders counts for each, so they are
 * lines, never stacked.
 *
 * NIH dollars: the dollars NIH spent on the term each fiscal year, traced
 * through the papers its projects list (term-dollars), as dollars or as a
 * share of all of NIH's dollars that year (dollars-per-year). Split by
 * stacks the same dollars by institute, kind of grant, activity code, or
 * new versus continuing awards (term-dollars-by), with the rest in gray.
 *
 * Papers and their NIH grants (term-papers): the term's papers that NIH
 * projects list, newest first, a page at a time, each with its PubMed
 * link and the projects that list it. Clicking a project's number opens
 * its grant panel (reporter/projects): its title, people, organization,
 * dates, dollars per fiscal year, and papers, with a link to RePORTER.
 *
 * The view is kept in the address bar
 * (profile.html?term=D008175&measure=share&other=1&branch=E&tmeasure=papers&funders=country&fmeasure=papers&dby=institute&dmeasure=share&narrower=0&major=1&from=2000&to=2020).
 * Without a term, the page shows Neoplasms.
 */

(function () {
	// Split by choices for NIH dollars: the table's group column and a note on what the groups are.
	var DOLLAR_SPLITS = {
		institute: {
			column: "Institute",
			other: "Other institutes",
			note: "Each award's dollars are split among the institutes and centers that paid for it, by their shares. Other holds the institutes past the eight with the most dollars, and any part of an award NIH lists no institute for.",
		},
		kind: {
			column: "Kind of Grant",
			other: "Other",
			note: "Kinds come from each award's activity code: research projects (R and DP), centers and program projects (P), cooperative agreements such as trial networks (U), small business (R41 to R44, U43, U44, SB1), training and careers (T, F, K, D), NIH's own intramural research (Z), and contracts (N, Y).",
		},
		activity: {
			column: "Activity Code",
			other: "Other codes",
			note: "Activity codes are NIH's names for kinds of award, such as R01 (a research project), P30 (a center core grant), or U10 (a cooperative clinical trials network). Other holds the codes past the eight with the most dollars.",
		},
		award: {
			column: "Award Type",
			other: "Other",
			note: "A new award is a project's first year; a renewal is a project that competed again for more years; a continuing year is one of the years already promised. Supplements and other changes are added money and changes of institution or institute. New awards show where NIH is moving.",
		},
	};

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

	// Shares of a year with fewer of the term's papers are left blank: one paper would swing them.
	var MIN_SHARE_PAPERS = 10;

	var TOPIC_LIMIT = 20;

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
		branch: document.getElementById("branch"),
		topicMeasure: document.getElementById("topic-measure"),
		topicsSection: document.querySelector(".topics-section"),
		topicsMessage: document.getElementById("topics-message"),
		topicsChart: document.getElementById("topics-chart"),
		topicsNotes: document.getElementById("topics-notes"),
		topicsTable: document.getElementById("topics-table"),
		topicsTableTitle: document.getElementById("topics-table-title"),
		fundersBy: document.getElementById("funders-by"),
		fundingMeasure: document.getElementById("funding-measure"),
		fundingSection: document.querySelector(".funding-section"),
		fundingMessage: document.getElementById("funding-message"),
		fundingLegend: document.getElementById("funding-legend"),
		fundingChart: document.getElementById("funding-chart"),
		fundingNotes: document.getElementById("funding-notes"),
		fundingTable: document.getElementById("funding-table"),
		fundingTableTitle: document.getElementById("funding-table-title"),
		dollarsBy: document.getElementById("dollars-by"),
		dollarsMeasure: document.getElementById("dollars-measure"),
		dollarsLegend: document.getElementById("dollars-legend"),
		dollarsMessage: document.getElementById("dollars-message"),
		dollarsChart: document.getElementById("dollars-chart"),
		dollarsNotes: document.getElementById("dollars-notes"),
		dollarsTable: document.getElementById("dollars-table"),
		dollarsTableTitle: document.getElementById("dollars-table-title"),
		papersMessage: document.getElementById("papers-message"),
		papersTable: document.getElementById("papers-table"),
		papersPrevious: document.getElementById("papers-previous"),
		papersNext: document.getElementById("papers-next"),
		papersPage: document.getElementById("papers-page"),
		papersNotes: document.getElementById("papers-notes"),
		grantPanel: document.getElementById("grant-panel"),
		grantTitle: document.getElementById("grant-title"),
		grantClose: document.getElementById("grant-close"),
		grantMessage: document.getElementById("grant-message"),
		grantDetails: document.getElementById("grant-details"),
		grantLinks: document.getElementById("grant-links"),
		grantYears: document.getElementById("grant-years"),
		grantPapersTitle: document.getElementById("grant-papers-title"),
		grantPapers: document.getElementById("grant-papers"),
		grantPrevious: document.getElementById("grant-previous"),
		grantNext: document.getElementById("grant-next"),
		grantPage: document.getElementById("grant-page"),
	};

	var state = {
		term: TOP_TERM, // {ui, name}
		result: null, // the last publication-types-per-year response
		provisionalFrom: null,
		topics: null, // the last co-topics response
		funding: null, // the last funding response
		dollars: null, // the last term-dollars response
		dollarsBy: null, // the last term-dollars-by response, when Split by is chosen
		nihDollars: null, // NIH's dollars by fiscal year, from dollars-per-year
		papers: null, // the last term-papers response
		papersOffset: 0,
		grant: null, // core project number of the open grant panel
		grantBody: null, // the last projects response
	};

	var loadNumber = 0;
	var topicsLoad = 0;
	var fundingLoad = 0;
	var dollarsLoad = 0;
	var papersLoad = 0;
	var grantLoad = 0;

	var REPORTER_URL = "https://reporter.nih.gov/project-details/";

	// Papers per page of Papers and their NIH grants.
	var PAPERS_PER_PAGE = 25;

	var PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov/";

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
		elements.branch.addEventListener("change", refreshTopics);
		elements.topicMeasure.addEventListener("change", function () {
			writeAddress();
			renderTopics();
		});

		elements.fundersBy.addEventListener("change", refreshFunding);
		elements.fundingMeasure.addEventListener("change", function () {
			writeAddress();
			renderFunding();
		});
		elements.dollarsBy.addEventListener("change", function () {
			writeAddress();
			refreshDollars();
		});
		elements.dollarsMeasure.addEventListener("change", function () {
			writeAddress();
			renderDollars();
		});
		elements.papersPrevious.addEventListener("click", function () {
			refreshPapers(Math.max(0, state.papersOffset - PAPERS_PER_PAGE));
		});
		elements.papersNext.addEventListener("click", function () {
			refreshPapers(state.papersOffset + PAPERS_PER_PAGE);
		});
		elements.grantClose.addEventListener("click", closeGrant);
		elements.grantPrevious.addEventListener("click", function () {
			openGrant(state.grant, Math.max(0, state.grantBody.offset - PAPERS_PER_PAGE));
		});
		elements.grantNext.addEventListener("click", function () {
			openGrant(state.grant, state.grantBody.offset + PAPERS_PER_PAGE);
		});

		util.onRedraw(function () {
			render();
			renderTopics();
			renderFunding();
			renderDollars();
		});
		checkStores();
		loadProvisional();
		loadNihDollars();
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
		renderTopics();
		renderFunding();
	}

	// NIH's dollars per fiscal year, for the term's share of them; they do not depend on the term.
	async function loadNihDollars() {
		try {
			var body = await api.dollarsPerYear({limit: 1});
		} catch (error) {
			return; // The dollars still show; only their share of NIH's cannot.
		}

		state.nihDollars = {};
		body.dollars.forEach(function (item) { state.nihDollars[item.fiscal_year] = item.dollars; });
		renderDollars();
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
			branch: elements.branch.value === "E" ? "E" : "D",
			topicMeasure: elements.topicMeasure.value === "papers" ? "papers" : "share",
			fundersBy: elements.fundersBy.value === "country" ? "country" : "agency",
			fundingMeasure: elements.fundingMeasure.value === "papers" ? "papers" : "share",
			dollarsBy: DOLLAR_SPLITS[elements.dollarsBy.value] ? elements.dollarsBy.value : "",
			dollarsMeasure: elements.dollarsMeasure.value === "share" ? "share" : "dollars",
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

		refreshTopics();
		refreshFunding();
		refreshDollars();
		refreshPapers(0);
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

	// ---- Papers and their NIH grants ----

	async function refreshPapers(offset) {
		var chosen = options();
		var number = ++papersLoad;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			return; // refresh() says so.
		}

		elements.papersMessage.textContent = "Loading…";
		elements.papersMessage.classList.remove("error");

		try {
			var body = await api.termPapers(state.term.ui, {
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: PAPERS_PER_PAGE,
				offset: offset,
			});
		} catch (error) {
			if (number === papersLoad) {
				state.papers = null;
				renderPapers();
				elements.papersMessage.textContent = "Could not load the papers: " + error.message;
				elements.papersMessage.classList.add("error");
			}

			return;
		}

		if (number !== papersLoad) {
			return;
		}

		state.papers = body;
		state.papersOffset = body.offset;
		renderPapers();
	}

	function renderPapers() {
		var body = state.papers;

		elements.papersTable.innerHTML = "";
		elements.papersNotes.innerHTML = "";
		elements.papersPage.textContent = "";
		elements.papersPrevious.hidden = true;
		elements.papersNext.hidden = true;

		if (!body) {
			return;
		}

		var years = "";

		if (body.start_year && body.end_year) {
			years = " from " + body.start_year + " to " + body.end_year;
		} else if (body.start_year) {
			years = " from " + body.start_year + " on";
		} else if (body.end_year) {
			years = " up to " + body.end_year;
		}

		if (!body.total) {
			elements.papersMessage.textContent = "No NIH project lists a paper on " + body.term.name + years + ".";
			return;
		}

		elements.papersMessage.textContent = "NIH projects list " + util.formatNumber(body.total) + " papers on " +
			body.term.name + years + ", newest first.";

		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Paper", "Year", "Journal", "NIH Grants"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var rows = table.createTBody();

		body.papers.forEach(function (paper) {
			var row = rows.insertRow();
			var cell = document.createElement("td");
			var link = document.createElement("a");

			link.href = PUBMED_URL + paper.pmid + "/";
			link.textContent = "PMID " + paper.pmid;
			link.title = "Open the paper on PubMed";
			cell.appendChild(link);
			row.appendChild(cell);

			addCell(row, "td", paper.year === null ? "–" : String(paper.year));
			addCell(row, "td", paper.journal || "–");

			var grants = document.createElement("td");
			grants.className = "grants-cell";
			var list = document.createElement("ul");
			list.className = "grants";

			paper.grants.forEach(function (grant) {
				list.appendChild(grantItem(grant));
			});

			grants.appendChild(list);
			row.appendChild(grants);
		});

		elements.papersTable.appendChild(table);

		var first = body.offset + 1;
		var last = body.offset + body.papers.length;

		elements.papersPage.textContent = util.formatNumber(first) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.total);
		elements.papersPrevious.hidden = body.offset === 0;
		elements.papersNext.hidden = last >= body.total;

		[
			"A paper is listed when an NIH project names it in RePORTER, with the projects that name it, most dollars first. Years are the papers' publication years.",
			"A project's dollars are all its dollars over every fiscal year, not only the part traced to this term. Its institute is the one that paid the most for it.",
		].forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.papersNotes.appendChild(item);
		});
	}

	// One project: its number and title, then its activity code, institute, organization, years, and dollars.
	function grantItem(grant) {
		var item = document.createElement("li");
		var number = document.createElement("button");

		number.type = "button";
		number.className = "link";
		number.textContent = grant.core_project_num;
		number.title = "Show this grant's years, dollars, and papers";
		number.addEventListener("click", function () { openGrant(grant.core_project_num, 0); });
		item.appendChild(number);

		if (grant.title) {
			item.appendChild(document.createTextNode(" " + grant.title));
		}

		var years = grant.first_year === null
			? null
			: grant.first_year === grant.last_year ? "FY" + grant.first_year : "FY" + grant.first_year + "–FY" + grant.last_year;

		var details = [grant.activity, grant.institute, grant.organization, years, grant.dollars ? util.formatDollars(grant.dollars) : null]
			.filter(function (part) { return part; });

		if (details.length) {
			var span = document.createElement("span");
			span.className = "grant-details";
			span.textContent = " (" + details.join(", ") + ")";
			item.appendChild(span);
		}

		return item;
	}

	// ---- Grant panel ----

	async function openGrant(number, offset) {
		var load = ++grantLoad;
		var scroll = state.grant !== number;

		state.grant = number;
		elements.grantPanel.hidden = false;
		elements.grantTitle.textContent = number;
		elements.grantMessage.textContent = "Loading…";
		elements.grantMessage.classList.remove("error");

		if (scroll) {
			clearGrant();
			elements.grantPanel.scrollIntoView({behavior: "smooth", block: "start"});
		}

		try {
			var body = await api.project(number, {limit: PAPERS_PER_PAGE, offset: offset});
		} catch (error) {
			if (load === grantLoad) {
				clearGrant();
				elements.grantMessage.textContent = "Could not load the grant: " + error.message;
				elements.grantMessage.classList.add("error");
			}

			return;
		}

		if (load !== grantLoad) {
			return;
		}

		state.grantBody = body;
		renderGrant();
	}

	function closeGrant() {
		++grantLoad;
		state.grant = null;
		state.grantBody = null;
		elements.grantPanel.hidden = true;
	}

	function clearGrant() {
		elements.grantDetails.innerHTML = "";
		elements.grantLinks.innerHTML = "";
		elements.grantYears.innerHTML = "";
		elements.grantPapers.innerHTML = "";
		elements.grantPage.textContent = "";
		elements.grantPrevious.hidden = true;
		elements.grantNext.hidden = true;
	}

	function renderGrant() {
		var body = state.grantBody;

		clearGrant();
		elements.grantTitle.textContent = body.core_project_num + (body.title ? ": " + body.title : "");

		var years = body.years.length
			? (body.years.length === 1 ? "FY" + body.years[0].fiscal_year : "FY" + body.years[0].fiscal_year + "–FY" + body.years[body.years.length - 1].fiscal_year)
			: null;

		elements.grantMessage.textContent = body.years.length
			? "NIH awarded " + util.formatDollars(body.total) + " to this project in " + years + "."
			: "The RePORTER store has papers for this project but no awards.";

		var place = [body.city, body.state, body.country].filter(function (part) { return part; }).join(", ");
		var dates = body.project_start || body.project_end
			? (body.project_start || "?") + " to " + (body.project_end || "?")
			: null;

		[
			["Activity code", body.activity],
			["Institute", body.institute],
			["Organization", body.organization ? body.organization + (place ? " (" + place + ")" : "") : null],
			["Investigators", body.investigators.length ? body.investigators.join("; ") : null],
			["Project dates", dates],
		].forEach(function (pair) {
			if (!pair[1]) {
				return;
			}

			var term = document.createElement("dt");
			var value = document.createElement("dd");

			term.textContent = pair[0];
			value.textContent = pair[1];
			elements.grantDetails.appendChild(term);
			elements.grantDetails.appendChild(value);
		});

		if (body.application_id !== null) {
			var link = document.createElement("a");
			link.href = REPORTER_URL + body.application_id;
			link.textContent = "Open in NIH RePORTER";
			link.target = "_blank";
			link.rel = "noopener";
			elements.grantLinks.appendChild(link);
		}

		renderGrantYears(body);
		renderGrantPapers(body);
	}

	function renderGrantYears(body) {
		if (!body.years.length) {
			return;
		}

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Fiscal Year", "Award", "NIH Dollars"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.years.slice().reverse().forEach(function (item) {
			var row = rows.insertRow();
			addCell(row, "td", "FY" + item.fiscal_year);
			addCell(row, "td", item.award || "–");
			addCell(row, "td", util.formatDollars(item.dollars));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "Total");
		addCell(total, "td", "");
		addCell(total, "td", util.formatDollars(body.total));

		elements.grantYears.appendChild(table);
	}

	function renderGrantPapers(body) {
		elements.grantPapersTitle.textContent = "Papers (" + util.formatNumber(body.papers_total) + ")";

		if (!body.papers.length) {
			return;
		}

		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Paper", "Year", "Journal"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.papers.forEach(function (paper) {
			var row = rows.insertRow();
			var cell = document.createElement("td");
			var link = document.createElement("a");

			link.href = PUBMED_URL + paper.pmid + "/";
			link.textContent = "PMID " + paper.pmid;
			link.title = "Open the paper on PubMed";
			cell.appendChild(link);
			row.appendChild(cell);

			addCell(row, "td", paper.year === null ? "–" : String(paper.year));
			addCell(row, "td", paper.journal || "–");
		});

		elements.grantPapers.appendChild(table);

		var last = body.offset + body.papers.length;

		elements.grantPage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.papers_total);
		elements.grantPrevious.hidden = body.offset === 0;
		elements.grantNext.hidden = last >= body.papers_total;
	}

	// ---- Drugs and techniques ----

	async function refreshTopics() {
		writeAddress();

		var chosen = options();
		var number = ++topicsLoad;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			return; // refresh() says so.
		}

		elements.topicsMessage.textContent = "Loading…";
		elements.topicsMessage.classList.remove("error");

		try {
			var body = await api.coTopics(state.term.ui, {
				branch: chosen.branch,
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: TOPIC_LIMIT,
			});
		} catch (error) {
			if (number === topicsLoad) {
				state.topics = null;
				renderTopics();
				elements.topicsMessage.textContent = "Could not load the drugs and techniques: " + error.message;
				elements.topicsMessage.classList.add("error");
			}

			return;
		}

		if (number !== topicsLoad) {
			return;
		}

		state.topics = body;
		renderTopics();
	}

	function renderTopics() {
		var result = state.topics;

		elements.topicsChart.innerHTML = "";
		elements.topicsChart.style.height = "";
		elements.topicsNotes.innerHTML = "";
		elements.topicsTable.innerHTML = "";
		elements.topicsSection.hidden = !result || !result.total;

		if (!result || !result.total) {
			return;
		}

		var chosen = options();
		var share = chosen.topicMeasure === "share";
		var name = result.term.name;
		var kind = result.branch === "E" ? "techniques" : "drugs and chemicals";
		var years = result.counts.map(function (item) { return item.year; });

		if (!result.topics.length) {
			elements.topicsMessage.textContent = "None of the " + name + " papers in this range are indexed with " + kind + ".";
			return;
		}

		elements.topicsMessage.textContent =
			util.formatPercent((100 * result.with_topic) / result.total) + " of " + name + " papers (" +
			util.formatNumber(result.with_topic) + " of " + util.formatNumber(result.total) + ") are indexed with at least one of the " + kind +
			" in MeSH. These are the " + result.topics.length + " on the most papers.";

		function shareOf(item, index) {
			var whole = result.counts[index].papers;
			return whole >= MIN_SHARE_PAPERS ? (100 * item.papers) / whole : null;
		}

		var rows = result.topics.map(function (topic) {
			return {
				name: topic.name,
				topic: topic,
				values: topic.counts.map(function (item, index) {
					return share ? shareOf(item, index) : item.papers;
				}),
			};
		});

		heatmapChart.draw(elements.topicsChart, years, rows, {
			formatValue: share ? util.formatPercent : d3.format(",d"),
			legendLabel: share ? "of the term's papers that year" : "papers that year",
			provisionalFrom: state.provisionalFrom,
			details: function (row, index) {
				return [
					{name: share ? "Papers" : "Share", value: share
						? util.formatNumber(row.topic.counts[index].papers)
						: (result.counts[index].papers ? util.formatPercent((100 * row.topic.counts[index].papers) / result.counts[index].papers) : "–")},
					{name: name + " papers", value: util.formatNumber(result.counts[index].papers)},
				];
			},
			label: (share ? "Share" : "Papers") + " of " + name + " papers indexed with each of the top " + kind + ", by year",
		});

		var notes = [
			"A topic is a MeSH descriptor from the " + result.branch_name + " branch indexed on the same paper as " + name + ". Topics count as indexed, not rolled up: " +
				(result.branch === "E" ? "Radiotherapy and Radiotherapy, Intensity-Modulated" : "Cisplatin and Platinum Compounds") +
				" are separate rows, and a paper with several topics counts in each.",
			share
				? "Each cell is the share of that year's " + name + " papers indexed with the topic, so rows can be compared across years even as papers grow. Years with fewer than " + MIN_SHARE_PAPERS + " " + name + " papers are left blank, since one paper would swing them."
				: "Each cell is papers that year. Counts grow with PubMed, so recent years are darker for most topics; switch Show to a share to compare years fairly.",
			"Shading runs on a square-root scale, so a few dark cells do not wash out the rest.",
		];

		if (chosen.majorOnly) {
			notes.push("Major topic only applies to " + name + ": a paper counts when the term is one of its main subjects, whatever the topic's place on the paper.");
		}

		if (chartParts.hasProvisional(years, state.provisionalFrom)) {
			notes.push("From " + state.provisionalFrom + " on, the numbers are provisional (marked above the chart): many recent papers are not indexed yet.");
		}

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.topicsNotes.appendChild(item);
		});

		renderTopicsTable(result);
	}

	function renderTopicsTable(result) {
		elements.topicsTableTitle.textContent = (result.branch === "E" ? "Techniques" : "Drugs and chemicals") + " studied with " +
			result.term.name + ", " + result.start_year + " to " + result.end_year;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Topic", "Papers", "Share of the Term"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		result.topics.forEach(function (topic) {
			var row = body.insertRow();
			addCell(row, "td", topic.name);
			addCell(row, "td", util.formatNumber(topic.total));
			addCell(row, "td", util.formatPercent((100 * topic.total) / result.total));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", "100%");

		elements.topicsTable.appendChild(table);
	}

	// ---- Funding ----

	async function refreshFunding() {
		writeAddress();

		var chosen = options();
		var number = ++fundingLoad;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			return; // refresh() says so.
		}

		elements.fundingMessage.textContent = "Loading…";
		elements.fundingMessage.classList.remove("error");

		try {
			var body = await api.funding(state.term.ui, {
				by: chosen.fundersBy,
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
			});
		} catch (error) {
			if (number === fundingLoad) {
				state.funding = null;
				renderFunding();
				elements.fundingMessage.textContent = "Could not load the funding: " + error.message;
				elements.fundingMessage.classList.add("error");
			}

			return;
		}

		if (number !== fundingLoad) {
			return;
		}

		state.funding = body;
		renderFunding();
	}

	function renderFunding() {
		var result = state.funding;

		elements.fundingChart.innerHTML = "";
		elements.fundingLegend.innerHTML = "";
		elements.fundingNotes.innerHTML = "";
		elements.fundingTable.innerHTML = "";
		elements.fundingSection.hidden = !result || !result.total;

		if (!result || !result.total) {
			return;
		}

		var chosen = options();
		var share = chosen.fundingMeasure === "share";
		var name = result.term.name;
		var kind = result.by === "country" ? "countries" : "agencies";

		elements.fundingMessage.textContent =
			util.formatPercent((100 * result.with_grant) / result.total) + " of " + name + " papers (" +
			util.formatNumber(result.with_grant) + " of " + util.formatNumber(result.total) + ") list at least one grant in PubMed." +
			(result.funders.length ? " These are the " + result.funders.length + " funding " + kind + " on the most papers" +
				(result.other_funders ? "; " + util.formatNumber(result.other_funders) + " more are not shown." : ".") : "");

		function valueOf(papers, index) {
			if (!share) {
				return papers;
			}

			var whole = result.counts[index].papers;
			return whole >= MIN_SHARE_PAPERS ? (100 * papers) / whole : null;
		}

		var lines = result.funders.map(function (funder, index) {
			return {
				name: funder.name,
				color: util.colorFor(index + 1),
				values: funder.counts.map(function (item, i) { return {year: item.year, value: valueOf(item.papers, i)}; }),
			};
		});

		lineChart.draw(elements.fundingChart, lines, {
			yLabel: share ? "% of " + name + " papers" : "Papers per year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			provisionalFrom: state.provisionalFrom,
			reference: {
				name: "Any grant",
				values: result.counts.map(function (item, i) { return {year: item.year, value: valueOf(item.with_grant, i)}; }),
			},
		});

		var legend = [{name: "Any grant", color: null}].concat(lines);

		legend.forEach(function (line) {
			var item = document.createElement("li");
			var swatch = document.createElement("span");
			swatch.className = line.color ? "swatch" : "swatch reference";
			swatch.style.background = line.color || null;
			item.appendChild(swatch);
			item.appendChild(document.createTextNode(line.name));
			elements.fundingLegend.appendChild(item);
		});

		var notes = [
			"PubMed's grant lists are far from complete. NIH grants have been recorded for decades, while most other funders appear only when a journal sends them, so NIH agencies (such as NCI NIH HHS) and the United States look bigger than they are, and the gray line is a lower bound on how much of the research is funded.",
			"Each line is the " + (share ? "share of " + name + " papers" : "number of " + name + " papers") + " listing that funder. A paper listing several funders counts for each, so the lines are not stacked and can add up to more than the gray line." +
				(result.by === "country" ? " Countries are those of the agencies, as PubMed records them, not of the authors." : " Agencies are named as PubMed records them."),
		];

		if (share) {
			notes.push("Years with fewer than " + MIN_SHARE_PAPERS + " " + name + " papers are left out of the shares, since one paper would swing them.");
		}

		if (chosen.majorOnly) {
			notes.push("Major topic only applies to " + name + ": a paper counts when the term is one of its main subjects.");
		}

		if (chartParts.hasProvisional(result.counts.map(function (item) { return item.year; }), state.provisionalFrom)) {
			notes.push("From " + state.provisionalFrom + " on, the numbers are provisional (shaded): grants and MeSH terms are still being added to recent papers.");
		}

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.fundingNotes.appendChild(item);
		});

		renderFundingTable(result, lines);
	}

	function renderFundingTable(result, lines) {
		elements.fundingTableTitle.textContent = (result.by === "country" ? "Funding countries" : "Funding agencies") + " for " +
			result.term.name + ", " + result.start_year + " to " + result.end_year;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		[result.by === "country" ? "Country" : "Agency", "Papers", "Share of the Term"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		result.funders.forEach(function (funder, index) {
			var row = body.insertRow();
			var cell = document.createElement("td");
			var swatch = document.createElement("span");

			swatch.className = "swatch";
			swatch.style.background = lines[index].color;
			cell.appendChild(swatch);
			cell.appendChild(document.createTextNode(" " + funder.name));
			row.appendChild(cell);

			addCell(row, "td", util.formatNumber(funder.total));
			addCell(row, "td", util.formatPercent((100 * funder.total) / result.total));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "Any grant");
		addCell(total, "td", util.formatNumber(result.with_grant));
		addCell(total, "td", util.formatPercent((100 * result.with_grant) / result.total));

		elements.fundingTable.appendChild(table);
	}

	// ---- NIH dollars ----

	async function refreshDollars() {
		var chosen = options();
		var number = ++dollarsLoad;

		if (chosen.startYear && chosen.endYear && chosen.startYear > chosen.endYear) {
			return; // refresh() says so.
		}

		elements.dollarsMessage.textContent = "Loading…";
		elements.dollarsMessage.classList.remove("error");

		try {
			var answers = await Promise.all([
				api.termDollars(state.term.ui, chosen),
				chosen.dollarsBy ? api.termDollarsBy(state.term.ui, chosen.dollarsBy, chosen) : null,
			]);
		} catch (error) {
			if (number === dollarsLoad) {
				state.dollars = null;
				state.dollarsBy = null;
				renderDollars();
				elements.dollarsMessage.textContent = "Could not load NIH dollars: " + error.message;
				elements.dollarsMessage.classList.add("error");
			}

			return;
		}

		if (number !== dollarsLoad) {
			return;
		}

		state.dollars = answers[0];
		state.dollarsBy = answers[1];
		renderDollars();
	}

	// The term's share of NIH's dollars in a fiscal year, or null when NIH's are not known.
	function nihShare(item) {
		var whole = state.nihDollars && state.nihDollars[item.fiscal_year];
		return whole ? (100 * item.dollars) / whole : null;
	}

	function renderDollars() {
		var result = state.dollars;

		elements.dollarsChart.innerHTML = "";
		elements.dollarsLegend.innerHTML = "";
		elements.dollarsNotes.innerHTML = "";
		elements.dollarsTable.innerHTML = "";

		if (!result) {
			return;
		}

		var name = result.term.name;

		if (!result.total) {
			elements.dollarsMessage.textContent = "No NIH project lists a " + name + " paper in these years.";
			return;
		}

		var chosen = options();
		var share = chosen.dollarsMeasure === "share" && state.nihDollars !== null;
		var nihTotal = 0;

		if (state.nihDollars) {
			result.dollars.forEach(function (item) { nihTotal += state.nihDollars[item.fiscal_year] || 0; });
		}

		elements.dollarsMessage.textContent =
			"NIH spent " + util.formatDollars(result.total) + " on " + name + " from FY" + result.start_year + " to FY" + result.end_year +
			(nihTotal ? ", " + util.formatPercent((100 * result.total) / nihTotal) + " of all its dollars," : "") +
			" through " + util.formatNumber(result.projects) + " projects that list " + util.formatNumber(result.papers) + " of its papers.";

		var split = state.dollarsBy && state.dollarsBy.by === chosen.dollarsBy ? state.dollarsBy : null;
		var chartOptions = {
			yLabel: share ? "% of NIH dollars" : "NIH dollars per fiscal year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : util.formatDollars,
			formatValue: share ? util.formatPercent : util.formatDollars,
			provisionalFrom: state.provisionalFrom,
		};
		var layers = split ? dollarLayers(split, share) : [];

		if (split) {
			stackedChart.draw(elements.dollarsChart, layers, Object.assign({totalName: name}, chartOptions));
			renderDollarsLegend(layers);
		} else {
			lineChart.draw(elements.dollarsChart, [{
				name: name,
				color: util.colorFor(1),
				values: result.dollars.map(function (item) {
					return {year: item.fiscal_year, value: share ? nihShare(item) : item.dollars};
				}),
			}], chartOptions);
		}

		var notes = [
			"A project has no MeSH terms of its own, so its dollars are traced through its papers. Each fiscal year, a project's dollars are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. " + name + " gets the part that falls on it" + (chosen.includeNarrower ? " and its narrower terms." : ", not on its narrower terms."),
			"Dollars reach a term only through papers, so a project that has not published yet adds nothing, and the newest fiscal years show less than they will." +
				(state.provisionalFrom ? " From FY" + state.provisionalFrom + " on they are shaded, as the papers' provisional years are above." : ""),
			"Dollars are NIH's alone, in the dollars of each year (not adjusted for inflation). Years are NIH fiscal years, October to September: FY2024 began in October 2023.",
		];

		if (split) {
			notes.splice(1, 0, DOLLAR_SPLITS[split.by].note + " The layers add up to the dollars for " + name + " each year.");
		}

		if (chosen.dollarsMeasure === "share" && state.nihDollars === null) {
			notes.push("NIH's dollars per year could not be loaded, so the chart shows dollars.");
		}

		if (chosen.majorOnly) {
			notes.push("Major topic only takes a paper's cancer terms to be its major topics, for " + name + " and for the split alike.");
		}

		notes.forEach(function (text) {
			var item = document.createElement("li");
			item.textContent = text;
			elements.dollarsNotes.appendChild(item);
		});

		if (split) {
			renderSplitTable(split, layers);
		} else {
			renderDollarsTable(result);
		}
	}

	// The split's groups as stacked layers, first group at the bottom and the rest (gray) on top.
	function dollarLayers(split, share) {
		function values(dollars) {
			return dollars.map(function (item) {
				var value = share ? nihShare(item) : item.dollars;
				return {year: item.fiscal_year, value: value === null ? 0 : value};
			});
		}

		var layers = split.groups.map(function (group, index) {
			return {name: group.name, color: util.colorFor(index + 1), total: group.total, values: values(group.dollars)};
		});

		if (split.other_total) {
			layers.push({name: DOLLAR_SPLITS[split.by].other, color: null, total: split.other_total, values: values(split.other_dollars)});
		}

		return layers;
	}

	function renderDollarsLegend(layers) {
		layers.slice().reverse().forEach(function (layer) {
			var item = document.createElement("li");
			var swatch = document.createElement("span");
			swatch.className = layer.color ? "swatch" : "swatch reference";
			swatch.style.background = layer.color || null;
			item.appendChild(swatch);
			item.appendChild(document.createTextNode(layer.name));
			elements.dollarsLegend.appendChild(item);
		});
	}

	function renderSplitTable(split, layers) {
		elements.dollarsTableTitle.textContent = "NIH dollars for " + split.term.name + " by " +
			DOLLAR_SPLITS[split.by].column.toLowerCase() + ", FY" + split.start_year + " to FY" + split.end_year;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		[DOLLAR_SPLITS[split.by].column, "Dollars", "Share of the Term"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		layers.forEach(function (layer) {
			var row = body.insertRow();
			var cell = document.createElement("td");
			var swatch = document.createElement("span");

			swatch.className = layer.color ? "swatch" : "swatch reference";
			swatch.style.background = layer.color || null;
			cell.appendChild(swatch);
			cell.appendChild(document.createTextNode(" " + layer.name));
			row.appendChild(cell);

			addCell(row, "td", util.formatDollars(layer.total));
			addCell(row, "td", split.total ? util.formatPercent((100 * layer.total) / split.total) : "");
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All of " + split.term.name);
		addCell(total, "td", util.formatDollars(split.total));
		addCell(total, "td", util.formatPercent(100));

		elements.dollarsTable.appendChild(table);
	}

	function renderDollarsTable(result) {
		elements.dollarsTableTitle.textContent = "NIH dollars for " + result.term.name + ", FY" + result.start_year + " to FY" + result.end_year;

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Fiscal Year", "Dollars", "% of NIH Dollars", "Projects"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		result.dollars.slice().reverse().forEach(function (item) {
			var row = body.insertRow();
			var part = nihShare(item);

			addCell(row, "td", "FY" + item.fiscal_year);
			addCell(row, "td", util.formatDollars(item.dollars));
			addCell(row, "td", part === null ? "" : util.formatPercent(part));
			addCell(row, "td", util.formatNumber(item.projects));
		});

		elements.dollarsTable.appendChild(table);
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
		elements.branch.value = params.get("branch") === "E" ? "E" : "D";
		elements.topicMeasure.value = params.get("tmeasure") === "papers" ? "papers" : "share";
		elements.fundersBy.value = params.get("funders") === "country" ? "country" : "agency";
		elements.fundingMeasure.value = params.get("fmeasure") === "papers" ? "papers" : "share";
		elements.dollarsBy.value = DOLLAR_SPLITS[params.get("dby")] ? params.get("dby") : "";
		elements.dollarsMeasure.value = params.get("dmeasure") === "share" ? "share" : "dollars";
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

		if (chosen.branch !== "D") {
			params.set("branch", chosen.branch);
		}

		if (chosen.topicMeasure !== "share") {
			params.set("tmeasure", chosen.topicMeasure);
		}

		if (chosen.fundersBy !== "agency") {
			params.set("funders", chosen.fundersBy);
		}

		if (chosen.fundingMeasure !== "share") {
			params.set("fmeasure", chosen.fundingMeasure);
		}

		if (chosen.dollarsBy) {
			params.set("dby", chosen.dollarsBy);
		}

		if (chosen.dollarsMeasure !== "dollars") {
			params.set("dmeasure", chosen.dollarsMeasure);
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
