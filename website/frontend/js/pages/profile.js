/*
 * The Profile page: what kind of research one cancer term has.
 *
 * The timeline: the term's NIH dollars (term-dollars), papers
 * (publication-types-per-year), clinical trials started (term-trials-by),
 * and drugs first approved (drugs/approvals-per-year) each year, as four
 * rows of bars over the same years. A row whose data cannot be loaded is
 * left out, and a warning says so.
 *
 * The evidence pipeline: the term's papers per year by kind of research,
 * from MeSH publication types (publication-types-per-year). A paper with
 * several types counts once, in its strongest group, so the groups never
 * overlap and are drawn as a stacked area: meta-analyses on top of
 * trials by phase, randomized trials, other trials, reviews, and case
 * reports. "Other papers", most original research, is left out unless
 * Include other papers is checked, since it would dwarf the rest.
 *
 * Genes: a heatmap of the genes that the most of the term's papers tie to it
 * (genes/term-genes), by year, as for drugs and techniques. Choosing a gene, or
 * one of its years, opens its panel: those papers, newest first, a page at a
 * time, with links to PubMed (genes/gene-papers). A triangle marks a year that a
 * drug approved for the term that acts on the gene was first approved
 * (drugs/term-targets), and the gene's panel lists those drugs. When they cannot
 * be loaded, a warning says so, and the rest still shows. NIH Dollars shades the
 * same rows by the dollars NIH spent on each gene per fiscal year
 * (genes/gene-dollars), and the gene's panel draws them as a line. They load
 * after the rest, since they take longer.
 *
 * Drugs and techniques: a heatmap of the MeSH descriptors from the drugs
 * (D) or techniques (E) branch indexed on the most of the term's papers
 * (co-topics), by year, shaded by their share of the term's papers or by
 * papers.
 *
 * Clinical trials: the term's trials started per year, stacked by phase,
 * status, or sponsor (term-trials-by), as trials or as shares of the
 * term's trials that year. Treatments tested: a heatmap of the drugs or
 * techniques tested in the most of those trials (term-treatments). Where
 * trials are run: a line for each of the eight countries with a site in
 * the most of them (term-countries). Results reported: the trials that
 * finished each year, stacked by whether their results are on
 * ClinicalTrials.gov, in a paper, or neither (term-results).
 * All trials: the same trials as a list, latest first, a page at a time
 * (term-trials). Clicking one opens its trial panel (trials): dates, sponsor,
 * treatments, grants, and papers, with a link to ClinicalTrials.gov.
 *
 * Approved drugs: the drugs approved for the term (drugs/term-drugs), latest
 * first approval first, a page at a time, with links to Drugs@FDA and ChEMBL.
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
 * Where NIH's dollars go (term-recipients): the same dollars by the
 * organizations that received them, the US states (a map and a table),
 * the countries, or the principal investigators, who share each award
 * equally. Investigators per fiscal year (term-investigators): how many
 * PIs lead the term's awards each year, or how many of them lead an NIH
 * award for the first time.
 *
 * Papers and their NIH grants (term-papers): the term's papers that NIH
 * projects list, newest first, a page at a time, each with its PubMed
 * link and the projects that list it. Clicking a project's number opens
 * its grant panel (reporter/projects): its title, people, organization,
 * dates, dollars per fiscal year, trials (projects/trials), and papers,
 * with a link to RePORTER. A trial's ID opens the trial panel under it.
 *
 * The sections are in eight tabs: the timeline, research types, genes, drugs and
 * techniques, clinical trials, approved drugs, funding (with NIH's dollars),
 * and papers and grants. A tab loads when it is first opened, and again only after the term or the filters change.
 *
 * The view is kept in the address bar
 * (profile.html?term=D008175&tab=research&measure=share&other=1&genes=papers&branch=E&tmeasure=papers&tby=status&trials=share&tbranch=E&treatments=trials&countries=trials&results=trials&funders=country&fmeasure=papers&dby=institute&dmeasure=share&places=state&imeasure=new&narrower=0&major=1&from=2000&to=2020).
 * Without a term, the page shows Neoplasms. A link can end with a section
 * of its tab to open there, such as #countries-panel.
 */

(function () {
	// Split by choices for NIH dollars: the table's group column and a note on what the groups are.
	var DOLLAR_SPLITS = {
		institute: {
			column: "Institute",
			other: "Other Institutes",
			note: "Each award's dollars are split among the institutes and centers that paid for it, by their shares. Other holds the institutes past the eight with the most dollars, and any part of an award NIH lists no institute for.",
		},
		kind: {
			column: "Kind of Grant",
			other: "Other",
			note: "Kinds come from each award's activity code: research projects (R and DP), centers and program projects (P), cooperative agreements such as trial networks (U), small business (R41 to R44, U43, U44, SB1), training and careers (T, F, K, D), NIH's own intramural research (Z), and contracts (N, Y).",
		},
		activity: {
			column: "Activity Code",
			other: "Other Codes",
			note: "Activity codes are NIH's names for kinds of award, such as R01 (a research project), P30 (a center core grant), or U10 (a cooperative clinical trials network). Other holds the codes past the eight with the most dollars.",
		},
		award: {
			column: "Award Type",
			other: "Other",
			note: "A new award is a project's first year; a renewal is a project that competed again for more years; a continuing year is one of the years already promised. Supplements and other changes are added money and changes of institution or institute. New awards show where NIH is moving.",
		},
	};

	// Split by choices for clinical trials: the table's group column, each group's color,
	// and a note on what the groups are. A color is a series slot, with a shift toward
	// black (negative) or white; phases share one hue, darkest for phase 4, as papers' do.
	// A group with no color is drawn in gray.
	var TRIAL_SPLITS = {
		phase: {
			column: "Phase",
			colors: {
				"phase-4": [1, -0.55],
				"phase-3": [1, -0.25],
				"phase-2-3": [1, 0],
				"phase-2": [1, 0.25],
				"phase-1-2": [1, 0.45],
				"phase-1": [1, 0.63],
				"early-phase-1": [1, 0.8],
			},
			note: "Phase 1 tests whether a treatment is safe, Phase 2 whether it seems to work, and Phase 3 whether it works better than the usual care. Phase 4 follows treatments already approved. Phase 1/2 and Phase 2/3 trials combine two phases, and count only there. No Phase is mostly trials of devices, procedures, and behavior, which have no phases.",
		},
		status: {
			column: "Status",
			colors: {
				"completed": [1, 0],
				"active": [3, 0],
				"recruiting": [4, 0],
				"not-yet-recruiting": [5, 0],
				"suspended": [6, 0],
				"terminated": [2, 0],
				"withdrawn": [7, 0],
			},
			note: "Status is each trial's status now, not in the year it started, so recent years are mostly trials still under way. A terminated trial stopped early, and a withdrawn one stopped before enrolling anyone. Unknown means the trial is past its planned end and its status has not been confirmed for two years.",
		},
		sponsor: {
			column: "Sponsor",
			colors: {
				"industry": [2, 0],
				"nih": [1, 0],
				"federal": [3, 0],
				"other-government": [5, 0],
				"network": [4, 0],
				"institution": [7, 0],
			},
			note: "The sponsor is the one organization that leads the trial, not everyone who pays for it: a university's trial can run on an NIH grant or a company's drug. ClinicalTrials.gov puts universities, hospitals, and foundations in one class, so they cannot be told apart here.",
		},
	};

	// Show choices for Where NIH's dollars go: the table's columns and a note on what is counted.
	var PLACES = {
		organization: {
			column: "Organization",
			other: "Other Organizations",
			unknown: "No Organization Recorded",
			note: "Organizations are told apart by NIH's own ID for them, since their names change over the years, and each is shown with its most recent name. NIH recorded that ID from FY2006; an older award takes the ID recorded with its organization's name, or with its project in later years. NIH's own labs are listed by their division.",
		},
		state: {
			column: "State",
			other: "",
			unknown: "US Awards with No State (Almost All NIH's Own Labs)",
			note: "States include DC and the territories, such as Puerto Rico and Guam, which the map does not show. NIH's own labs, in Maryland, North Carolina, Montana, and elsewhere, have no state in NIH's records.",
		},
		country: {
			column: "Country",
			other: "Other Countries",
			unknown: "No Country Recorded",
			note: "The country is the receiving organization's. NIH's own labs are counted in the United States. A foreign award can still pay for work in the US, and a US award for work abroad.",
		},
		investigator: {
			column: "Investigator",
			other: "Other Investigators",
			unknown: "Awards with No Investigator Recorded",
			note: "An award led by several principal investigators shares its dollars among them equally. Each investigator is shown with the organization of their latest award for the term.",
		},
	};

	var PLACE_LIMIT = 20;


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

	// Shares of trials start in the first year with this many of the term's trials,
	// and Treatments Tested and Where Trials Are Run leave years with fewer blank.
	var MIN_SHARE_TRIALS = 10;

	var GENE_LIMIT = 20;
	var GENE_DOLLAR_YEARS = 3; // a fiscal year's dollars go to papers up to this many years later, as in the API
	var TOPIC_LIMIT = 20;
	var TREATMENT_LIMIT = 20;

	// Countries drawn as lines, one per color; the table lists more.
	var COUNTRY_LINES = 8;

	// Groups of Results Reported, as in TRIAL_SPLITS: posted results share one hue.
	var RESULT_COLORS = {
		"posted-and-paper": [1, -0.25],
		"posted": [1, 0.35],
		"paper": [2, 0],
	};

	// How far each phase's color goes toward black (negative) or white.
	var PHASES = {"phase-4": -0.4, "phase-3": 0, "phase-2": 0.35, "phase-1": 0.65};

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		includeNarrower: document.getElementById("include-narrower"),
		majorOnly: document.getElementById("major-only"),
		startYear: document.getElementById("start-year"),
		endYear: document.getElementById("end-year"),
		measure: document.getElementById("measure"),
		includeOther: document.getElementById("include-other"),
		yearError: document.getElementById("year-error"),
		title: document.getElementById("page-title"),
		message: document.getElementById("message"),
		legend: document.getElementById("legend"),
		timelineMessage: document.getElementById("timeline-message"),
		timelineChart: document.getElementById("timeline-chart"),
		timelineTable: document.getElementById("timeline-table"),
		timelineTableTitle: document.getElementById("timeline-table-title"),
		timelineNotes: document.getElementById("timeline-notes"),
		chart: document.getElementById("chart"),
		notes: document.getElementById("notes"),
		table: document.getElementById("table"),
		tableTitle: document.getElementById("table-title"),
		genesMeasure: document.getElementById("genes-measure"),
		genesMessage: document.getElementById("genes-message"),
		genesChart: document.getElementById("genes-chart"),
		genesTable: document.getElementById("genes-table"),
		genesTableTitle: document.getElementById("genes-table-title"),
		genesNotes: document.getElementById("genes-notes"),
		genePanel: document.getElementById("gene-panel"),
		geneTitle: document.getElementById("gene-title"),
		geneClose: document.getElementById("gene-close"),
		geneDrugs: document.getElementById("gene-drugs"),
		geneDrugsTitle: document.getElementById("gene-drugs-title"),
		geneDrugsMessage: document.getElementById("gene-drugs-message"),
		geneDrugsTable: document.getElementById("gene-drugs-table"),
		geneDollarsMessage: document.getElementById("gene-dollars-message"),
		geneDollarsChart: document.getElementById("gene-dollars-chart"),
		geneDollarsNotes: document.getElementById("gene-dollars-notes"),
		geneMessage: document.getElementById("gene-message"),
		geneLinks: document.getElementById("gene-links"),
		geneTable: document.getElementById("gene-table"),
		genePrevious: document.getElementById("gene-previous"),
		geneNext: document.getElementById("gene-next"),
		genePage: document.getElementById("gene-page"),
		branch: document.getElementById("branch"),
		topicMeasure: document.getElementById("topic-measure"),
		topicsMessage: document.getElementById("topics-message"),
		topicsChart: document.getElementById("topics-chart"),
		topicsNotes: document.getElementById("topics-notes"),
		topicsTable: document.getElementById("topics-table"),
		topicsTableTitle: document.getElementById("topics-table-title"),
		trialsBy: document.getElementById("trials-by"),
		trialsMeasure: document.getElementById("trials-measure"),
		trialsMessage: document.getElementById("trials-message"),
		trialsLegend: document.getElementById("trials-legend"),
		trialsChart: document.getElementById("trials-chart"),
		trialsNotes: document.getElementById("trials-notes"),
		trialsTable: document.getElementById("trials-table"),
		trialsTableTitle: document.getElementById("trials-table-title"),
		treatmentsBranch: document.getElementById("treatments-branch"),
		treatmentsMeasure: document.getElementById("treatments-measure"),
		treatmentsMessage: document.getElementById("treatments-message"),
		treatmentsChart: document.getElementById("treatments-chart"),
		treatmentsNotes: document.getElementById("treatments-notes"),
		treatmentsTable: document.getElementById("treatments-table"),
		treatmentsTableTitle: document.getElementById("treatments-table-title"),
		resultsMeasure: document.getElementById("results-measure"),
		resultsMessage: document.getElementById("results-message"),
		resultsLegend: document.getElementById("results-legend"),
		resultsChart: document.getElementById("results-chart"),
		resultsNotes: document.getElementById("results-notes"),
		resultsTable: document.getElementById("results-table"),
		resultsTableTitle: document.getElementById("results-table-title"),
		countriesMeasure: document.getElementById("countries-measure"),
		countriesMessage: document.getElementById("countries-message"),
		countriesLegend: document.getElementById("countries-legend"),
		countriesChart: document.getElementById("countries-chart"),
		countriesNotes: document.getElementById("countries-notes"),
		countriesTable: document.getElementById("countries-table"),
		countriesTableTitle: document.getElementById("countries-table-title"),
		trialListPanel: document.getElementById("trial-list-panel"),
		trialListPhase: document.getElementById("trial-list-phase"),
		trialListStatus: document.getElementById("trial-list-status"),
		trialListMessage: document.getElementById("trial-list-message"),
		trialListTable: document.getElementById("trial-list-table"),
		trialListPrevious: document.getElementById("trial-list-previous"),
		trialListNext: document.getElementById("trial-list-next"),
		trialListPage: document.getElementById("trial-list-page"),
		trialListNotes: document.getElementById("trial-list-notes"),
		trialPanel: document.getElementById("trial-panel"),
		trialTitle: document.getElementById("trial-title"),
		trialClose: document.getElementById("trial-close"),
		trialMessage: document.getElementById("trial-message"),
		trialDetails: document.getElementById("trial-details"),
		trialLinks: document.getElementById("trial-links"),
		trialTreatmentsTitle: document.getElementById("trial-treatments-title"),
		trialTreatments: document.getElementById("trial-treatments"),
		trialGrantsTitle: document.getElementById("trial-grants-title"),
		trialGrants: document.getElementById("trial-grants"),
		trialPapersTitle: document.getElementById("trial-papers-title"),
		trialPapers: document.getElementById("trial-papers"),
		trialPrevious: document.getElementById("trial-previous"),
		trialNext: document.getElementById("trial-next"),
		trialPage: document.getElementById("trial-page"),
		approvedMessage: document.getElementById("approved-message"),
		approvedTable: document.getElementById("approved-table"),
		approvedPrevious: document.getElementById("approved-previous"),
		approvedNext: document.getElementById("approved-next"),
		approvedPage: document.getElementById("approved-page"),
		approvedNotes: document.getElementById("approved-notes"),
		fundersBy: document.getElementById("funders-by"),
		fundingMeasure: document.getElementById("funding-measure"),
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
		placesBy: document.getElementById("places-by"),
		placesMessage: document.getElementById("places-message"),
		placesMap: document.getElementById("places-map"),
		placesTable: document.getElementById("places-table"),
		placesNotes: document.getElementById("places-notes"),
		investigatorsMeasure: document.getElementById("investigators-measure"),
		investigatorsMessage: document.getElementById("investigators-message"),
		investigatorsChart: document.getElementById("investigators-chart"),
		investigatorsNotes: document.getElementById("investigators-notes"),
		papersPanel: document.getElementById("papers-panel"),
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
		grantTrials: document.getElementById("grant-trials"),
		grantTrialsTitle: document.getElementById("grant-trials-title"),
		grantTrialsTable: document.getElementById("grant-trials-table"),
		grantTrialsPrevious: document.getElementById("grant-trials-previous"),
		grantTrialsNext: document.getElementById("grant-trials-next"),
		grantTrialsPage: document.getElementById("grant-trials-page"),
		grantTrialsNotes: document.getElementById("grant-trials-notes"),
		grantPapersTitle: document.getElementById("grant-papers-title"),
		grantPapers: document.getElementById("grant-papers"),
		grantPrevious: document.getElementById("grant-previous"),
		grantNext: document.getElementById("grant-next"),
		grantPage: document.getElementById("grant-page"),
	};

	var state = {
		term: nav.topTerm, // {ui, name}
		timeline: null, // the last answers of the timeline: {papers, dollars, trials, drugs}
		result: null, // the last publication-types-per-year response
		provisionalFrom: null,
		genes: null, // the last term-genes response
		geneDrugs: null, // by gene symbol, the approved drugs that act on it: [{drug, mechanisms, genes}]; null when not known
		geneDollars: undefined, // the last gene-dollars response; undefined while it loads, null when it could not
		gene: null, // what the open gene panel lists: {id, year}, where year is null for every year
		geneBody: null, // the last gene-papers response
		topics: null, // the last co-topics response
		trials: null, // the last term-trials-by response
		treatments: null, // the last term-treatments response
		countries: null, // the last term-countries response
		results: null, // the last term-results response
		trialList: null, // the last term-trials response
		trial: null, // NCT ID of the open trial panel
		trialBody: null, // the last trials response
		approved: null, // the last term-drugs response
		funding: null, // the last funding response
		dollars: null, // the last term-dollars response
		dollarsBy: null, // the last term-dollars-by response, when Split by is chosen
		nihDollars: null, // NIH's dollars by fiscal year, from dollars-per-year
		places: null, // the last term-recipients response
		investigators: null, // the last term-investigators response
		papers: null, // the last term-papers response
		papersOffset: 0,
		grant: null, // core project number of the open grant panel
		grantBody: null, // the last projects response
		grantTrials: null, // the last projects/trials response
	};

	var REPORTER_URL = "https://reporter.nih.gov/project-details/";

	var TRIAL_URL = "https://clinicaltrials.gov/study/";

	var DRUGSFDA_URL = "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=";

	var CHEMBL_URL = "https://www.ebi.ac.uk/chembl/explore/compound/";

	var DRUGS_PER_PAGE = 25;

	// The first fiscal year of NIH's records. The timeline starts here unless From says otherwise.
	var FIRST_NIH_YEAR = 1985;

	// Papers per page of Papers and their NIH grants, and of the grant and trial panels.
	var PAPERS_PER_PAGE = 25;

	var TRIALS_PER_PAGE = 25;

	// Fewer in the grant panel, so that the grant's papers stay in reach.
	var GRANT_TRIALS_PER_PAGE = 10;

	var PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov/";

	var MAX_TIP_DRUGS = 4; // the drugs a tooltip names
	var GENE_URL = "https://www.ncbi.nlm.nih.gov/gene/";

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

	// ---- Sections, by tab ----

	function section(id, options) {
		options.onError = nameUnknown;
		return panel.create(document.getElementById(id), options);
	}

	var nihGroup = panel.group(document.getElementById("funding-nih"));
	var NIH_DATA = "NIH Funding Data";
	var trialsGroup = panel.group(document.getElementById("trials-tab-panel"));
	var TRIAL_DATA = "Clinical Trial Data";

	var timeline = section("timeline-panel", {label: "the Timeline", data: "PubMed Data", render: renderTimeline});
	var evidence = section("evidence-panel", {label: "Kinds of Research", data: "PubMed Data", render: render});
	var genes = section("genes-panel", {label: "Genes", data: "Gene Data", render: renderGenes});
	var gene = section("gene-panel", {label: "the Gene's Papers", data: "Gene Data", render: renderGene});
	var topics = section("topics-panel", {label: "Drugs and Techniques", data: "PubMed Data", render: renderTopics});
	var trials = section("trials-panel", {label: "Clinical Trials", data: TRIAL_DATA, group: trialsGroup, render: renderTrials});
	var treatments = section("treatments-panel", {label: "Treatments Tested", data: TRIAL_DATA, group: trialsGroup, render: renderTreatments});
	var countries = section("countries-panel", {label: "Where Trials Are Run", data: TRIAL_DATA, group: trialsGroup, render: renderCountries});
	var results = section("results-panel", {label: "Results Reported", data: TRIAL_DATA, group: trialsGroup, render: renderResults});
	var trialList = section("trial-list-panel", {label: "Trials", data: TRIAL_DATA, group: trialsGroup, render: renderTrialList});
	var trial = section("trial-panel", {label: "the Trial", data: TRIAL_DATA, render: renderTrial});
	var approved = section("approved-panel", {label: "Approved Drugs", data: "Drug Approval Data", render: renderApproved});
	var funding = section("funding-panel", {label: "Funders", data: "PubMed Data", render: renderFunding});
	var dollars = section("dollars-panel", {label: "NIH Dollars", data: NIH_DATA, group: nihGroup, render: renderDollars});
	var places = section("places-panel", {label: "Where NIH's Dollars Go", data: NIH_DATA, group: nihGroup, render: renderPlaces});
	var investigators = section("investigators-panel", {label: "Investigators", data: NIH_DATA, group: nihGroup, render: renderInvestigators});
	var papers = section("papers-panel", {label: "Papers and Grants", data: NIH_DATA, render: renderPapers});
	var grant = section("grant-panel", {label: "the Grant", data: NIH_DATA, render: renderGrant});
	var grantTrials = section("grant-trials", {label: "the Grant's Trials", data: NIH_DATA, render: renderGrantTrials});

	// What each tab loads, what it shows, and the options in the address bar
	// that belong to it: a link without a tab opens the one its options are for.
	var TABS = {
		timeline: {loads: [refreshTimeline], sections: [timeline], params: []},
		research: {loads: [refreshEvidence], sections: [evidence], params: ["measure", "other"]},
		genes: {loads: [refreshGenes], sections: [genes, gene], params: ["genes"]},
		drugs: {loads: [refreshTopics], sections: [topics], params: ["branch", "tmeasure"]},
		trials: {
			loads: [refreshTrials, refreshTreatments, refreshCountries, refreshResults, function () { refreshTrialList(0); }],
			sections: [trials, treatments, countries, results, trialList, trial],
			params: ["tby", "trials", "tbranch", "treatments", "countries", "results", "phase", "status"],
		},
		approved: {loads: [function () { refreshApproved(0); }], sections: [approved], params: []},
		funding: {
			loads: [loadNihDollars, refreshFunding, refreshDollars, refreshPlaces, refreshInvestigators],
			sections: [funding, dollars, places, investigators],
			params: ["funders", "fmeasure", "dby", "dmeasure", "places", "imeasure"],
		},
		papers: {loads: [function () { refreshPapers(0); }], sections: [papers, grant], params: []},
	};

	var stale = new Set(Object.keys(TABS)); // tabs to load when next opened
	var tabs = layout.tabs(document.querySelector(".tabs"), openTab);
	var updateFilters = layout.filters();
	var startTab = "timeline"; // from the address bar

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		readAddress();

		[elements.includeNarrower, elements.majorOnly, elements.startYear, elements.endYear].forEach(function (input) {
			input.addEventListener("change", refresh);
		});
		elements.measure.addEventListener("change", redraw);
		elements.includeOther.addEventListener("change", redraw);
		elements.genesMeasure.addEventListener("change", function () {
			writeAddress();
			genes.redraw();
		});
		elements.geneClose.addEventListener("click", closeGene);
		elements.genePrevious.addEventListener("click", function () {
			loadGene(Math.max(0, state.geneBody.offset - PAPERS_PER_PAGE));
		});
		elements.geneNext.addEventListener("click", function () {
			loadGene(state.geneBody.offset + PAPERS_PER_PAGE);
		});
		elements.branch.addEventListener("change", refreshTopics);
		elements.topicMeasure.addEventListener("change", function () {
			writeAddress();
			topics.redraw();
		});

		elements.trialsBy.addEventListener("change", function () {
			writeAddress();
			refreshTrials();
		});
		elements.trialsMeasure.addEventListener("change", function () {
			writeAddress();
			trials.redraw();
		});
		elements.treatmentsBranch.addEventListener("change", function () {
			writeAddress();
			refreshTreatments();
		});
		elements.treatmentsMeasure.addEventListener("change", function () {
			writeAddress();
			treatments.redraw();
		});
		elements.countriesMeasure.addEventListener("change", function () {
			writeAddress();
			countries.redraw();
		});
		elements.resultsMeasure.addEventListener("change", function () {
			writeAddress();
			results.redraw();
		});
		elements.fundersBy.addEventListener("change", refreshFunding);
		elements.fundingMeasure.addEventListener("change", function () {
			writeAddress();
			funding.redraw();
		});
		elements.dollarsBy.addEventListener("change", function () {
			writeAddress();
			refreshDollars();
		});
		elements.dollarsMeasure.addEventListener("change", function () {
			writeAddress();
			dollars.redraw();
		});
		elements.placesBy.addEventListener("change", function () {
			writeAddress();
			refreshPlaces();
		});
		elements.investigatorsMeasure.addEventListener("change", function () {
			writeAddress();
			investigators.redraw();
		});
		elements.papersPrevious.addEventListener("click", function () {
			refreshPapers(Math.max(0, state.papersOffset - PAPERS_PER_PAGE));
		});
		elements.papersNext.addEventListener("click", function () {
			refreshPapers(state.papersOffset + PAPERS_PER_PAGE);
		});
		[elements.trialListPhase, elements.trialListStatus].forEach(function (select) {
			select.addEventListener("change", function () {
				writeAddress();
				refreshTrialList(0);
			});
		});
		elements.trialListPrevious.addEventListener("click", function () {
			refreshTrialList(Math.max(0, state.trialList.offset - TRIALS_PER_PAGE));
		});
		elements.trialListNext.addEventListener("click", function () {
			refreshTrialList(state.trialList.offset + TRIALS_PER_PAGE);
		});
		elements.trialClose.addEventListener("click", closeTrial);
		elements.approvedPrevious.addEventListener("click", function () {
			refreshApproved(Math.max(0, state.approved.offset - DRUGS_PER_PAGE));
		});
		elements.approvedNext.addEventListener("click", function () {
			refreshApproved(state.approved.offset + DRUGS_PER_PAGE);
		});
		elements.trialPrevious.addEventListener("click", function () {
			openTrial(state.trial, Math.max(0, state.trialBody.offset - PAPERS_PER_PAGE));
		});
		elements.trialNext.addEventListener("click", function () {
			openTrial(state.trial, state.trialBody.offset + PAPERS_PER_PAGE);
		});
		elements.grantClose.addEventListener("click", closeGrant);
		elements.grantPrevious.addEventListener("click", function () {
			openGrant(state.grant, Math.max(0, state.grantBody.offset - PAPERS_PER_PAGE));
		});
		elements.grantNext.addEventListener("click", function () {
			openGrant(state.grant, state.grantBody.offset + PAPERS_PER_PAGE);
		});
		elements.grantTrialsPrevious.addEventListener("click", function () {
			refreshGrantTrials(Math.max(0, state.grantTrials.offset - GRANT_TRIALS_PER_PAGE));
		});
		elements.grantTrialsNext.addEventListener("click", function () {
			refreshGrantTrials(state.grantTrials.offset + GRANT_TRIALS_PER_PAGE);
		});

		util.onRedraw(redrawTab);
		util.checkStores(elements.message);
		loadProvisional();
		cautions.loadTerms(redrawTab);
		var anchor = window.location.hash.slice(1); // Before writeAddress drops it.
		tabs.show(startTab);
		layout.scrollToSection(anchor);
	}

	function openTab(id) {
		writeAddress();
		layout.turnOff(elements.majorOnly, {
			trials: "Trials have no major topics, so this does not apply to them.",
			approved: "Drug approvals have no major topics, so this does not apply to them.",
		}[id] || "");
		updateFilters();

		if (stale.has(id)) {
			if (yearsFit()) {
				stale.delete(id);
				TABS[id].loads.forEach(function (load) { load(); });
			}
		} else {
			redrawTab(); // The window may have changed size since it was last shown.
		}
	}

	function redrawTab() {
		TABS[tabs.current()].sections.forEach(function (part) { part.redraw(); });
	}

	function yearsFit() {
		return util.checkYears(elements.yearError, [[elements.startYear, elements.endYear]]);
	}

	// The page title.
	function showTerm() {
		util.showTerm(elements.title, state.term, "Profile");
	}

	// Every answer names the term, which matters for one read from the address bar.
	function nameTerm(term) {
		if (term.ui === state.term.ui) {
			state.term = {ui: term.ui, name: term.name};
			picker.setNames([term]);
			showTerm();
		}
	}

	// A term that could not be loaded is shown by its ID.
	function nameUnknown() {
		if (!state.term.name) {
			nameTerm({ui: state.term.ui, name: state.term.ui});
		}
	}

	// Which years are provisional does not depend on the term.
	async function loadProvisional() {
		try {
			var body = await api.papersPerYear(false);
		} catch (error) {
			return; // The charts still work; the newest years are just not marked.
		}

		state.provisionalFrom = body.provisional_from;
		redrawTab();
	}

	// NIH's dollars per fiscal year, for the term's share of them; they do not depend on the term.
	async function loadNihDollars() {
		if (state.nihDollars) {
			return;
		}

		try {
			var body = await api.dollarsPerYear({limit: 1});
		} catch (error) {
			return; // The dollars still show; only their share of NIH's cannot.
		}

		state.nihDollars = {};
		body.dollars.forEach(function (item) { state.nihDollars[item.fiscal_year] = item.dollars; });
		dollars.redraw();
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
			genesMeasure: geneMeasure(elements.genesMeasure.value),
			branch: elements.branch.value === "E" ? "E" : "D",
			topicMeasure: elements.topicMeasure.value === "papers" ? "papers" : "share",
			trialsBy: TRIAL_SPLITS[elements.trialsBy.value] ? elements.trialsBy.value : "phase",
			trialsMeasure: elements.trialsMeasure.value === "share" ? "share" : "trials",
			treatmentsBranch: elements.treatmentsBranch.value === "E" ? "E" : "D",
			treatmentsMeasure: elements.treatmentsMeasure.value === "trials" ? "trials" : "share",
			countriesMeasure: elements.countriesMeasure.value === "trials" ? "trials" : "share",
			resultsMeasure: elements.resultsMeasure.value === "trials" ? "trials" : "share",
			trialPhase: elements.trialListPhase.value,
			trialStatus: elements.trialListStatus.value,
			fundersBy: elements.fundersBy.value === "country" ? "country" : "agency",
			fundingMeasure: elements.fundingMeasure.value === "papers" ? "papers" : "share",
			dollarsBy: DOLLAR_SPLITS[elements.dollarsBy.value] ? elements.dollarsBy.value : "",
			dollarsMeasure: elements.dollarsMeasure.value === "share" ? "share" : "dollars",
			placesBy: PLACES[elements.placesBy.value] ? elements.placesBy.value : "organization",
			investigatorsMeasure: elements.investigatorsMeasure.value === "new" ? "new" : "all",
		};
	}

	// The term or the filters changed: load the open tab, and the others when they are opened.
	function refresh() {
		showTerm();

		if (!yearsFit()) {
			return;
		}

		stale = new Set(Object.keys(TABS));
		openTab(tabs.current());
	}

	// ---- Timeline ----

	function refreshTimeline() {
		var term = state.term.ui;
		var chosen = options();

		// Only the papers are needed: the site has none of its pages without them.
		function orNull(request) {
			return request.catch(function () { return null; });
		}

		timeline.load(function () {
			return Promise.all([
				api.publicationTypesPerYear(term, chosen),
				orNull(api.termDollars(term, chosen)),
				orNull(api.termTrialsBy(term, "phase", chosen)),
				orNull(api.approvalsPerYear(term, chosen)),
			]);
		}, function (answers) {
			nameTerm(answers[0].term);
			state.timeline = {papers: answers[0], dollars: answers[1], trials: answers[2], drugs: answers[3], chosen: chosen};
		});
	}

	// The rows of the timeline, each with byYear, its values, and missing, the value of a year not in them.
	function timelineRows(data) {
		function byYear(items, year, value) {
			var values = {};
			items.forEach(function (item) { values[item[year]] = item[value]; });
			return values;
		}

		var rows = [];

		if (data.dollars) {
			rows.push({
				name: "NIH Dollars", unit: "in NIH dollars", color: util.colorFor(1), format: util.formatDollars, missing: null,
				byYear: byYear(data.dollars.dollars.filter(function (item) { return item.fiscal_year >= FIRST_NIH_YEAR; }), "fiscal_year", "dollars"),
			});
		}

		rows.push({name: "Papers", one: "paper", unit: "papers", color: util.colorFor(3), missing: 0, byYear: byYear(data.papers.counts, "year", "papers")});

		if (data.trials) {
			rows.push({name: "Clinical Trials Started", one: "clinical trial", unit: "clinical trials", color: util.colorFor(4), missing: 0, byYear: byYear(data.trials.counts, "year", "trials")});
		}

		if (data.drugs) {
			var names = {};
			var counts = {};

			data.drugs.years.forEach(function (item) {
				names[item.year] = item.drugs.map(titleCase);
				counts[item.year] = item.drugs.length;
			});
			rows.push({name: "Drugs First Approved", one: "newly approved drug", unit: "newly approved drugs", color: util.colorFor(2), missing: 0, byYear: counts, names: names});
		}

		return rows;
	}

	function renderTimeline() {
		var data = state.timeline;
		var name = data.papers.term.name;
		var rows = timelineRows(data);
		var known = [];

		elements.timelineChart.innerHTML = "";
		elements.timelineTable.innerHTML = "";

		rows.forEach(function (row) {
			Object.keys(row.byYear).forEach(function (year) {
				if (row.byYear[year]) {
					known.push(Number(year));
				}
			});
		});

		var last = data.chosen.endYear || d3.max(known);
		var first = data.chosen.startYear || Math.min(last, Math.max(FIRST_NIH_YEAR, d3.min(known) || 0));

		if (!known.length) {
			timeline.empty("There is nothing to show for " + name + " in these years.");
			return;
		}

		var missing = [[data.dollars, "NIH dollars"], [data.trials, "clinical trials"], [data.drugs, "drug approvals"]]
			.filter(function (pair) { return !pair[0]; })
			.map(function (pair) { return pair[1]; });

		if (missing.length) {
			var text = missing.length === 3 ? missing[0] + ", " + missing[1] + ", and " + missing[2] : missing.join(" and ");
			timeline.warn("The server could not load the data on " + text + ", so the timeline leaves them out.");
		}

		var years = d3.range(first, last + 1);

		rows.forEach(function (row) {
			row.values = years.map(function (year) {
				return {year: year, value: row.byYear[year] === undefined ? row.missing : row.byYear[year], names: row.names && row.names[year]};
			});
			row.total = d3.sum(row.values, function (d) { return d.value; });
		});

		var totals = rows.map(function (row) {
			return (row.format || util.formatNumber)(row.total) + " " + (row.total === 1 && row.one ? row.one : row.unit);
		});

		elements.timelineMessage.textContent = name + ", " + (first === last ? "in " + first : first + " to " + last) + ": " +
			(totals.length > 1 ? totals.slice(0, -1).join(", ") + (totals.length > 2 ? "," : "") + " and " : "") + totals[totals.length - 1] + ".";

		timelineChart.draw(elements.timelineChart, rows, {
			label: rows.map(function (row) { return row.name; }).join(", ") + " per year for " + name,
			provisionalFrom: state.provisionalFrom,
		});
		renderTimelineTable(rows, years, name);
		renderTimelineNotes(data, name, first, years);
	}

	function renderTimelineTable(rows, years, name) {
		elements.timelineTableTitle.textContent = name + " by Year";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		addCell(head, "th", "Year");
		rows.forEach(function (row) { addCell(head, "th", row.name, row.names ? "text" : ""); });

		var body = table.createTBody();

		years.forEach(function (year, index) {
			// Newest first, as in the other tables of years.
			var line = body.insertRow(0);

			addCell(line, "td", String(year));
			rows.forEach(function (row) {
				var item = row.values[index];
				var value = item.value === null ? "–" : (row.format || util.formatNumber)(item.value);

				addCell(line, "td", item.names ? value + ": " + item.names.join(", ") : value, row.names ? "text" : "");
			});
		});

		elements.timelineTable.appendChild(table);
	}

	function renderTimelineNotes(data, name, first, years) {
		var notes = [
			"The rows share the same years, so you can see what came before what. That alone does not show that one led to another: research takes many years to become a drug, and companies and other countries pay for much of it.",
		];

		if (data.dollars) {
			notes.push("NIH Dollars are by fiscal year, traced through the papers NIH's projects list, and are not adjusted for inflation. NIH's records start in FY" + FIRST_NIH_YEAR + ".");
		}

		if (data.trials) {
			notes.push("Clinical trials are those on ClinicalTrials.gov, which opened in 2000, so earlier years are missing many.");
		}

		if (data.drugs) {
			notes.push("A drug counts once, in the year it was first approved for any disease. If that was for another disease, it came to " + name + " later. The Approved Drugs tab lists every one.");

			var earlier = d3.sum(data.drugs.years, function (item) { return item.year < first ? item.drugs.length : 0; });

			if (earlier) {
				notes.push(util.formatNumber(earlier) + (earlier === 1 ? " drug was" : " drugs were") + " first approved before " + first + ". To see " + (earlier === 1 ? "it" : "them") + ", set From to an earlier year.");
			}

			if (data.drugs.undated) {
				notes.push(util.formatNumber(data.drugs.undated) + (data.drugs.undated === 1 ? " approved drug has" : " approved drugs have") + " no known year, so the timeline leaves " + (data.drugs.undated === 1 ? "it" : "them") + " out.");
			}
		}

		if (data.chosen.majorOnly) {
			notes.push("Major Topic Only applies to the papers and the dollars. Trials and drug approvals have no major topics.");
		}

		panel.notes(elements.timelineNotes, notes, cautions.find([
			cautions.added([data.papers.term], years, {narrower: data.chosen.includeNarrower}),
			data.trials && cautions.trials(years, "count"),
			data.dollars && cautions.dollars(years),
			cautions.indexing(years),
		]));
	}

	// ---- Research types ----

	function refreshEvidence() {
		var term = state.term.ui;
		var chosen = options();

		evidence.load(function () { return api.publicationTypesPerYear(term, chosen); }, function (body) {
			nameTerm(body.term);
			state.result = body;
		});
	}

	// The measure or Include other papers changed: same counts, another view.
	function redraw() {
		writeAddress();
		evidence.redraw();
	}

	// ---- Chart, legend, notes and table ----

	function colorOf(group) {
		if (PHASES[group.id] !== undefined) {
			var shift = PHASES[group.id];

			return d3.interpolateLab(util.colorFor(1), shift < 0 ? "#000000" : "#ffffff")(Math.abs(shift));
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

		if (!result.total) {
			evidence.empty("No papers for " + result.term.name + " in this range.");
			return;
		}

		var chosen = options();
		var share = chosen.measure === "share";
		var groups = drawn(result, chosen);
		var years = result.counts.map(function (item) { return item.year; });
		var found = cautions.find([
			cautions.added([result.term], years, {narrower: chosen.includeNarrower, share: share}),
			cautions.phases(years),
			cautions.indexing(years),
		]);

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
			yLabel: share ? "% of " + result.term.name + " Papers" : "Papers per Year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			totalName: chosen.includeOther ? "All " + result.term.name + " Papers" : "These Kinds Together",
			provisionalFrom: state.provisionalFrom,
			marks: cautions.marks(found),
		});

		renderLegend(groups.slice().reverse());
		renderNotes(result, chosen, found);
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
			name.title = group.types.length ? "MeSH Publication Types: " + group.types.join("; ") : "";
			item.appendChild(name);

			elements.legend.appendChild(item);
		});
	}

	function renderNotes(result, chosen, found) {
		var name = result.term.name;
		var other = result.groups.filter(function (group) { return group.id === "other"; })[0];
		var notes = [
			"Each paper counts once, in the strongest group it belongs to, in the order of the table: a randomized phase III trial counts as a phase III trial, and a meta-analysis that is also a review counts as a meta-analysis. So the groups never overlap and add up to the term's papers.",
			"The groups come from the MeSH publication types NLM's indexers give each paper. A trial reported without a phase counts under Other Randomized Controlled Trials or Other Clinical Trials.",
		];

		if (!chosen.includeOther && other && result.total) {
			notes.unshift(
				"Other papers are hidden: " + util.formatPercent((100 * other.total) / result.total) + " of " + name +
				" papers (" + util.formatNumber(other.total) + ") have none of these types, mostly original research. " +
				"Check Include Other Papers to stack them under the rest."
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
			notes.push("Major Topic Only: a paper counts only when the term, or a narrower one, is one of its main subjects, as marked by NLM's indexers.");
		}

		var years = result.counts.map(function (item) { return item.year; });

		if (state.provisionalFrom !== null && state.provisionalFrom <= years[years.length - 1]) {
			notes.push(
				"From " + state.provisionalFrom + " on, the numbers are provisional (shaded): " +
				"many recent papers are not indexed with MeSH terms or publication types yet, so their counts will still rise."
			);
		}

		panel.notes(elements.notes, notes, found);
	}

	// One row per group, strongest evidence first, over the whole range.
	function renderTable(result) {
		elements.tableTitle.textContent = "Kinds of Research in " + result.term.name +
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

			addCell(row, "td", group.types.length ? group.types.join("; ") : "None of These", "text");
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
		return colorSwatch(colorOf(group));
	}

	// A group's color, or gray without one.
	function colorSwatch(color) {
		var element = document.createElement("span");

		element.className = color ? "swatch" : "swatch reference";
		element.style.background = color || null;

		return element;
	}

	function addCell(row, tag, text, className) {
		var cell = document.createElement(tag);
		cell.textContent = text;
		cell.className = className || "";
		row.appendChild(cell);

		return cell;
	}

	// ---- Papers and their NIH grants ----

	function refreshPapers(offset) {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		papers.load(function () {
			return api.termPapers(term, {
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: PAPERS_PER_PAGE,
				offset: offset,
			});
		}, function (body) {
			nameTerm(body.term);
			state.papers = body;
			state.papersOffset = body.offset;
		});
	}

	function renderPapers() {
		var body = state.papers;

		elements.papersTable.innerHTML = "";
		elements.papersPage.textContent = "";
		elements.papersPrevious.hidden = true;
		elements.papersNext.hidden = true;

		var years = "";

		if (body.start_year && body.end_year) {
			years = " from " + body.start_year + " to " + body.end_year;
		} else if (body.start_year) {
			years = " from " + body.start_year + " on";
		} else if (body.end_year) {
			years = " up to " + body.end_year;
		}

		if (!body.total) {
			papers.empty("No NIH project lists a paper on " + body.term.name + years + ".");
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

			cell.appendChild(util.outsideLink(PUBMED_URL + paper.pmid + "/", "PMID " + paper.pmid, "Open the Paper on PubMed"));
			row.appendChild(cell);

			addCell(row, "td", paper.year === null ? "–" : String(paper.year)).dataset.label = "Year";
			addCell(row, "td", paper.journal || "–").dataset.label = "Journal";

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

		panel.notes(elements.papersNotes, [
			"A paper is listed when an NIH project names it in RePORTER, with the projects that name it, most dollars first. Years are the papers' publication years.",
			"A project's dollars are all its dollars over every fiscal year, not only the part traced to this term. Its institute is the one that paid the most for it.",
		]);
	}

	// One project: its number and title, then its activity code, institute, organization, years, and dollars.
	function grantItem(grant) {
		var item = document.createElement("li");
		var number = document.createElement("button");

		number.type = "button";
		number.className = "link";
		number.textContent = grant.core_project_num;
		number.title = "Show This Grant's Years, Dollars, Trials, and Papers";
		number.addEventListener("click", function () { openGrant(grant.core_project_num, 0, elements.papersPanel); });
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

	// Opens under the section it was opened from (after), which can be on another tab.
	function openGrant(number, offset, after) {
		var opened = Boolean(after);

		if (opened) {
			after.after(elements.grantPanel);
		}

		state.grant = number;
		elements.grantPanel.hidden = false;
		elements.grantTitle.textContent = number;

		grant.load(function () {
			return api.project(number, {limit: PAPERS_PER_PAGE, offset: offset});
		}, function (body) {
			state.grantBody = body;
		});

		if (opened) {
			state.grantTrials = null;
			elements.grantTrialsTitle.textContent = "Clinical Trials";
			elements.grantTrialsTable.innerHTML = "";
			elements.grantTrialsPage.textContent = "";
			refreshGrantTrials(0);
			elements.grantPanel.scrollIntoView({behavior: "smooth", block: "start"});
		}
	}

	function closeGrant() {
		state.grant = null;
		state.grantBody = null;
		state.grantTrials = null;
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

		if (!body) {
			return; // Closed while it was loading.
		}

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
			["Activity Code", body.activity],
			["Institute", body.institute],
			["Organization", body.organization ? body.organization + (place ? " (" + place + ")" : "") : null],
			["Investigators", body.investigators.length ? body.investigators.join("; ") : null],
			["Project Dates", dates],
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
			elements.grantLinks.appendChild(util.outsideLink(REPORTER_URL + body.application_id, "Open in NIH RePORTER"));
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

		elements.grantPapers.appendChild(paperTable(body.papers));

		var last = body.offset + body.papers.length;

		elements.grantPage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.papers_total);
		elements.grantPrevious.hidden = body.offset === 0;
		elements.grantNext.hidden = last >= body.papers_total;
	}

	function refreshGrantTrials(offset) {
		var number = state.grant;

		grantTrials.load(function () {
			return api.projectTrials(number, {limit: GRANT_TRIALS_PER_PAGE, offset: offset});
		}, function (body) {
			state.grantTrials = state.grant === number ? body : null;
		});
	}

	function renderGrantTrials() {
		var body = state.grantTrials;

		if (!body) {
			return; // Closed while it was loading.
		}

		var last = body.offset + body.trials.length;

		elements.grantTrialsTitle.textContent = "Clinical Trials (" + util.formatNumber(body.total) + ")";
		elements.grantTrialsTable.innerHTML = "";
		elements.grantTrialsTable.hidden = !body.trials.length;
		elements.grantTrialsPage.textContent = body.trials.length
			? util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.total)
			: "";
		elements.grantTrialsPrevious.hidden = body.offset === 0;
		elements.grantTrialsNext.hidden = last >= body.total;

		if (body.trials.length) {
			elements.grantTrialsTable.appendChild(grantTrialTable(body.trials));
		}

		var others = util.formatNumber(body.other_studies) + (body.other_studies === 1 ? " study that is" : " studies that are");

		panel.notes(elements.grantTrialsNotes, body.trials.length ? [
			"Listed By says who ties the trial to the grant: the trial's sponsor on ClinicalTrials.gov, NIH in RePORTER, or both.",
			"A center or network grant can list every trial run with its help, so it can have hundreds, on many diseases.",
		].concat(body.other_studies ? ["The grant also has " + others + " not a trial, such as an observational study, and not listed here."] : [])
			: body.other_studies ? ["The grant has " + others + " not a trial, such as an observational study."] : []);
	}

	// A trial ClinicalTrials.gov's data has opens in the trial panel, under the grant.
	function grantTrialTable(list) {
		var table = document.createElement("table");
		table.className = "papers trial-list";
		var head = table.createTHead().insertRow();

		["Trial", "Phase", "Status", "Start", "Listed By"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		list.forEach(function (item) {
			var row = rows.insertRow();
			var cell = row.insertCell();
			var link;

			cell.className = "grants-cell";

			if (item.in_clinicaltrials) {
				link = document.createElement("button");
				link.type = "button";
				link.className = "link";
				link.textContent = item.nct_id;
				link.title = "Show This Trial's Details, Papers, and Grants";
				link.addEventListener("click", function () { openTrial(item.nct_id, 0, elements.grantPanel); });
			} else {
				link = util.outsideLink(TRIAL_URL + item.nct_id, item.nct_id, "Open the Trial on ClinicalTrials.gov");
			}

			cell.appendChild(link);
			cell.appendChild(document.createTextNode(" " + (item.title || "")));

			addCell(row, "td", item.phase || "–").dataset.label = "Phase";
			addCell(row, "td", item.status || "–").dataset.label = "Status";
			addCell(row, "td", item.start ? trialDate(item.start) : "–").dataset.label = "Start";
			addCell(row, "td", item.listed_by_sponsor && item.listed_by_reporter ? "Both" : item.listed_by_sponsor ? "Sponsor" : "NIH").dataset.label = "Listed By";
		});

		return table;
	}

	// Papers with their year and journal, and what extra says about each, if given: {label, text(paper)}.
	function paperTable(list, extra) {
		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Paper", "Year", "Journal"].concat(extra ? [extra.label] : []).forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		list.forEach(function (paper) {
			var row = rows.insertRow();
			var cell = document.createElement("td");

			cell.appendChild(util.outsideLink(PUBMED_URL + paper.pmid + "/", "PMID " + paper.pmid, "Open the Paper on PubMed"));
			row.appendChild(cell);

			addCell(row, "td", paper.year === null ? "–" : String(paper.year)).dataset.label = "Year";
			addCell(row, "td", paper.journal || "–").dataset.label = "Journal";

			if (extra) {
				addCell(row, "td", extra.text(paper)).dataset.label = extra.label;
			}
		});

		return table;
	}

	// ---- Genes ----

	function geneMeasure(text) {
		return ["papers", "dollars"].includes(text) ? text : "share";
	}

	function refreshGenes() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		closeGene(); // Its papers are those of the last term and filters.

		genes.load(function () {
			return Promise.all([
				api.termGenes(term, {
					includeNarrower: chosen.includeNarrower,
					majorOnly: chosen.majorOnly,
					startYear: chosen.startYear,
					endYear: chosen.endYear,
					limit: GENE_LIMIT,
				}),
				api.termTargets(term, {includeNarrower: chosen.includeNarrower}).catch(function () { return null; }),
			]);
		}, function (answers) {
			nameTerm(answers[0].term);
			state.genes = answers[0];
			state.geneDrugs = answers[1] && drugsByGene(answers[1].drugs);
			loadGeneDollars();
		});
	}

	// The dollars of the genes listed, for the chart, the table, and the gene panel.
	async function loadGeneDollars() {
		var listed = state.genes;
		var body = null;
		var chosen = options();

		state.geneDollars = undefined;

		if (!listed.genes.length) {
			return;
		}

		try {
			body = await api.geneDollars(listed.term.ui, listed.genes.map(function (item) { return item.gene_id; }), {
				includeNarrower: listed.include_narrower,
				majorOnly: listed.major_only,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
			});
		} catch (error) {
			// The papers still show; what needs the dollars says they are missing.
		}

		if (state.genes === listed) {
			state.geneDollars = body;
			genes.redraw();
			gene.redraw();
		}
	}

	// One gene's part of the gene-dollars response.
	function dollarsOf(id) {
		return state.geneDollars.genes.find(function (item) { return item.gene_id === id; });
	}

	// The first fiscal year whose papers are not all out and indexed.
	function dollarsProvisionalFrom() {
		return state.provisionalFrom ? state.provisionalFrom - GENE_DOLLAR_YEARS : null;
	}

	// By gene symbol: the drugs that act on it, how, and how many genes each acts on in all.
	function drugsByGene(drugs) {
		var found = {};

		drugs.forEach(function (drug) {
			var all = new Set(drug.targets.flatMap(function (target) { return target.genes; }));

			all.forEach(function (symbol) {
				(found[symbol] = found[symbol] || []).push({
					drug: drug,
					mechanisms: drug.targets
						.filter(function (target) { return target.genes.includes(symbol) && target.mechanism; })
						.map(function (target) { return target.mechanism; }),
					genes: all.size,
				});
			});
		});

		return found;
	}

	function renderGenes() {
		var result = state.genes;
		var name = result.term.name;

		elements.genesChart.innerHTML = "";
		elements.genesTable.innerHTML = "";

		if (!result.total) {
			genes.empty("No papers for " + name + " in this range.");
			return;
		}

		if (!result.genes.length) {
			genes.empty("None of the " + name + " papers in this range tie a gene to it in their titles or abstracts.");
			return;
		}

		var chosen = options();
		var money = chosen.genesMeasure === "dollars" && state.geneDollars !== null;

		if (money && !state.geneDollars) {
			genes.empty("Adding up NIH's dollars for these genes. This can take a few seconds.");
			return;
		}

		if (money && !state.geneDollars.start_year) {
			genes.empty("NIH has no records from these years.");
			return;
		}

		if (money && state.geneDollars.genes.every(function (item) { return !item.dollars; })) {
			genes.empty("Each of these genes has fewer than " + state.geneDollars.min_papers + " " + name + " papers with NIH dollars, which is too few to show any.");
			return;
		}

		var share = !money && chosen.genesMeasure !== "papers";
		var years = money
			? d3.range(state.geneDollars.start_year, state.geneDollars.end_year + 1)
			: result.counts.map(function (item) { return item.year; });
		var newest = money ? dollarsProvisionalFrom() : state.provisionalFrom;
		var drugs = state.geneDrugs || {};

		// The drugs that act on a gene, first approved in a year.
		function approvedIn(item, year) {
			return (drugs[item.symbol] || []).filter(function (entry) { return entry.drug.year === year; });
		}

		var marked = result.genes.some(function (item) { return years.some(function (year) { return approvedIn(item, year).length; }); });
		var found = cautions.find([
			cautions.genes(name),
			cautions.added([result.term], years, {narrower: chosen.includeNarrower, share: share}),
			marked && cautions.approvals(name),
			money && cautions.newestDollars(years, newest),
			money && cautions.dollars(years),
			money && cautions.geneDollars(name),
			!money && cautions.abstracts(years),
			!money && cautions.indexing(years),
		]);
		var few = money ? state.geneDollars.genes.filter(function (item) { return !item.dollars; }).length : 0;

		elements.genesMessage.textContent =
			util.formatPercent((100 * result.with_gene) / result.total) + " of " + name + " papers (" +
			util.formatNumber(result.with_gene) + " of " + util.formatNumber(result.total) + ") tie at least one gene to it in their titles or abstracts. " +
			(result.genes.length < result.all_genes
				? "These are the " + result.genes.length + " genes in the most papers, of " + util.formatNumber(result.all_genes) + "."
				: "These are all of the genes.") +
			(few ? " " + few + (few === 1 ? " is" : " are") + " blank, with fewer than " + state.geneDollars.min_papers + " papers that got NIH dollars." : "") +
			(state.geneDrugs ? " Choose one to see its papers, NIH dollars, and approved drugs." : " Choose one to see its papers and NIH dollars.");

		if (chosen.genesMeasure === "dollars" && !money) {
			genes.warn("The server could not load NIH's dollars for these genes, so the chart shows papers.");
		}

		if (!state.geneDrugs) {
			genes.warn("The server could not load the data on drug approvals, so none are marked.");
		}

		var rows = result.genes.map(function (item) {
			var spent = money ? dollarsOf(item.gene_id) : null;

			if (money) {
				var byYear = {};
				(spent.dollars || []).forEach(function (entry) { byYear[entry.fiscal_year] = entry.dollars; });
			}

			return {
				name: item.symbol,
				gene: item,
				spent: spent,
				values: money ? years.map(function (year) { return year in byYear ? byYear[year] : null; }) : item.counts.map(function (count, index) {
					var whole = result.counts[index].papers;

					if (!share) {
						return count.papers;
					}

					return whole >= MIN_SHARE_PAPERS ? (100 * count.papers) / whole : null;
				}),
			};
		});

		heatmapChart.draw(elements.genesChart, years, rows, {
			formatValue: money ? util.formatDollars : (share ? util.formatPercent : d3.format(",d")),
			legendLabel: money ? "NIH Dollars That Fiscal Year" : (share ? "of the Term's Papers That Year" : "Papers That Year"),
			provisionalFrom: newest,
			marks: cautions.marks(found),
			details: function (row, index) {
				if (money) {
					return [
						{name: "All Years", value: row.spent.dollars ? util.formatDollars(row.spent.total) : "Too Few Papers"},
						{name: "Papers with NIH Dollars", value: util.formatNumber(row.spent.papers)},
					].concat(firstApproved(approvedIn(row.gene, years[index])));
				}

				var papers = row.gene.counts[index].papers;
				var whole = result.counts[index].papers;

				return [
					{name: share ? "Papers" : "Share", value: share
						? util.formatNumber(papers)
						: (whole ? util.formatPercent((100 * papers) / whole) : "–")},
					{name: name + " Papers", value: util.formatNumber(whole)},
				].concat(firstApproved(approvedIn(row.gene, years[index])));
			},
			flags: marked ? {
				color: util.colorFor(2),
				label: "A Drug That Acts on the Gene Was First Approved",
				has: function (row, index) { return approvedIn(row.gene, years[index]).length > 0; },
			} : null,
			onSelect: function (row, index) { openGene(row.gene, index === undefined || money ? null : years[index]); },
			selectTitle: function (row) { return row.gene.symbol + ": " + row.gene.name; },
			label: money
				? "NIH dollars for each of the top genes in " + name + ", by fiscal year"
				: (share ? "Share" : "Papers") + " of " + name + " papers that tie each of the top genes to it, by year",
		});

		var notes = [
			share
				? "Each cell is the share of that year's " + name + " papers that tie the gene to it. Years with fewer than " + MIN_SHARE_PAPERS + " " + name + " papers are left blank, since one paper would swing them."
				: "Each cell is papers that year. Counts grow with PubMed, so recent years are darker for most genes; switch Show to a share to compare years fairly.",
			"Real numbers are higher. A paper that names a gene only in its full text is not counted, and neither is one without an abstract unless its title is enough.",
			"Genes go by their official symbols, so HER2 is ERBB2, and PD-L1 is CD274. The table has their full names.",
			"A paper with several genes counts for each. A name that covers several genes counts for one of them: MEK as MAP2K1, and AKT as AKT1. Only human genes count, so many studies in mice are missing.",
			"Shading runs on a square-root scale, so a few dark cells do not wash out the rest.",
		];

		if (marked) {
			notes.splice(1, 0, "A triangle marks a year when a drug that acts on the gene was first approved. Only drugs approved for " + name + " count." + (money ? "" : " Papers before a triangle show what came first, not what led to the drug."));
		}

		if (money) {
			notes = [
				"Each cell is the dollars NIH spent on the gene in " + name + " that fiscal year. The genes are those of the other views, in the same order, by papers."
			].concat(marked ? [notes[1]] : [], geneDollarNotes(name), notes.slice(marked ? 3 : 2));
		}

		if (chosen.majorOnly) {
			notes.push("Major Topic Only applies to " + name + ": a paper counts when the term is one of its main subjects, whatever the gene's place in the paper.");
		}

		if (!money && chartParts.hasProvisional(years, state.provisionalFrom)) {
			notes.push("From " + state.provisionalFrom + " on, the numbers are provisional (marked above the chart): many recent papers are not indexed yet.");
		}

		panel.notes(elements.genesNotes, notes, found);
		renderGenesTable(result);
	}

	// How dollars reach a gene, for the chart and the gene panel.
	function geneDollarNotes(name) {
		return [
			"This shows what came first, not what caused what. Only NIH's dollars count, so what drug companies and other funders spent is missing.",
			"Projects do not say which genes they study, so their dollars are traced through their papers. Each fiscal year of a project's dollars is shared equally among the papers it published from that year through three years later. A paper's share is split equally among its cancers, and the part for " + name + " equally among the genes it ties to " + name + ".",
			"A gene with fewer than " + state.geneDollars.min_papers + " papers that got NIH dollars shows none, since one project could make up most of them.",
			"Years are NIH fiscal years, October to September: FY2024 began in October 2023.",
		];
	}

	// Rows for the tooltip: the names of the drugs, or of the first few.
	function firstApproved(list) {
		var rows = list.slice(0, MAX_TIP_DRUGS).map(function (entry, index) {
			return {name: index ? "" : "First Approved", color: index ? "transparent" : util.colorFor(2), value: titleCase(entry.drug.name)};
		});

		if (list.length > MAX_TIP_DRUGS) {
			rows.push({name: "", color: "transparent", value: "and " + (list.length - MAX_TIP_DRUGS) + " More"});
		}

		return rows;
	}

	function renderGenesTable(result) {
		elements.genesTableTitle.textContent = "Genes Tied to " + result.term.name + ", " + result.start_year + " to " + result.end_year;

		var table = document.createElement("table");
		table.className = "places";
		var head = table.createTHead().insertRow();

		["Gene", "Full Name", "Papers", "Share of the Term"].concat(state.geneDollars ? ["NIH Dollars"] : [], state.geneDrugs ? ["Approved Drugs"] : [])
			.forEach(function (text, index) { addCell(head, "th", text, index > 1 ? "number" : null); });

		var body = table.createTBody();

		result.genes.forEach(function (item) {
			var row = body.insertRow();
			var button = document.createElement("button");

			button.type = "button";
			button.className = "link";
			button.textContent = item.symbol;
			button.title = state.geneDrugs ? "Show This Gene's Papers, NIH Dollars, and Approved Drugs" : "Show This Gene's Papers and NIH Dollars";
			button.addEventListener("click", function () { openGene(item, null); });
			row.insertCell().appendChild(button);

			addCell(row, "td", item.name);
			addCell(row, "td", util.formatNumber(item.total), "number");
			addCell(row, "td", util.formatPercent((100 * item.total) / result.total), "number");

			if (state.geneDollars) {
				var spent = dollarsOf(item.gene_id);
				addCell(row, "td", spent.dollars ? util.formatDollars(spent.total) : "–", "number");
			}

			if (state.geneDrugs) {
				addCell(row, "td", util.formatNumber((state.geneDrugs[item.symbol] || []).length), "number");
			}
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", "");
		addCell(total, "td", util.formatNumber(result.total), "number");
		addCell(total, "td", "100%", "number");

		if (state.geneDollars) {
			addCell(total, "td", ""); // The genes' dollars do not add up to the term's.
		}

		if (state.geneDrugs) {
			addCell(total, "td", "");
		}

		elements.genesTable.appendChild(table);
	}

	// ---- Gene panel ----

	// The papers behind one gene's count: of every year shown, or of one.
	function openGene(item, year) {
		state.gene = {id: item.gene_id, year: year};
		elements.genePanel.hidden = false;
		elements.geneTitle.textContent = item.symbol + ": " + item.name;
		loadGene(0);
		elements.genePanel.scrollIntoView({behavior: "smooth", block: "start"});
	}

	function loadGene(offset) {
		var listed = state.genes; // The panel lists what the chart counts, whatever is typed in the filters since.
		var asked = state.gene;

		gene.load(function () {
			return api.genePapers(listed.term.ui, asked.id, {
				includeNarrower: listed.include_narrower,
				majorOnly: listed.major_only,
				startYear: asked.year || listed.start_year,
				endYear: asked.year || listed.end_year,
				limit: PAPERS_PER_PAGE,
				offset: offset,
			});
		}, function (body) {
			state.geneBody = state.gene ? body : null; // Null when closed while it was loading.
		});
	}

	function closeGene() {
		state.gene = null;
		state.geneBody = null;
		elements.genePanel.hidden = true;
	}

	function renderGene() {
		var body = state.geneBody;

		if (!body) {
			return;
		}

		var one = body.total === 1;

		renderGeneDrugs(body);
		renderGeneDollars(body);
		elements.geneTitle.textContent = body.gene.symbol + ": " + body.gene.name;
		elements.geneMessage.textContent = util.formatNumber(body.total) + (one ? " paper ties " : " papers tie ") + body.gene.symbol + " to " + body.term.name +
			(body.start_year === body.end_year ? " in " + body.start_year : " from " + body.start_year + " to " + body.end_year) + (one ? "." : ", newest first.");

		elements.geneLinks.innerHTML = "";

		if (body.papers.length > 1) {
			elements.geneLinks.appendChild(util.outsideLink(
				PUBMED_URL + "?term=" + body.papers.map(function (paper) { return paper.pmid; }).join(","),
				"Open These " + body.papers.length + " Papers in PubMed"
			));
		}

		elements.geneLinks.appendChild(util.outsideLink(GENE_URL + body.gene.gene_id, "About This Gene"));

		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Paper", "Year", "Journal", "Tied To"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.papers.forEach(function (paper) {
			var row = rows.insertRow();

			row.insertCell().appendChild(util.outsideLink(PUBMED_URL + paper.pmid + "/", "PMID " + paper.pmid, "Open the Paper on PubMed"));
			addCell(row, "td", String(paper.year)).dataset.label = "Year";
			addCell(row, "td", paper.journal || "–").dataset.label = "Journal";
			addCell(row, "td", paper.cancers.map(function (cancer) { return cancer.name; }).join("; ")).dataset.label = "Tied To";
		});

		elements.geneTable.innerHTML = "";
		elements.geneTable.appendChild(table);

		var last = body.offset + body.papers.length;

		elements.genePage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.total);
		elements.genePrevious.hidden = body.offset === 0;
		elements.geneNext.hidden = last >= body.total;
	}

	// The drugs approved for the term that act on the gene, whatever years are shown.
	function renderGeneDrugs(body) {
		elements.geneDrugs.hidden = !state.geneDrugs;
		elements.geneDrugsTable.innerHTML = "";

		if (!state.geneDrugs) {
			return;
		}

		var list = state.geneDrugs[body.gene.symbol] || [];
		var symbol = body.gene.symbol;
		var name = body.term.name;

		if (!list.length) {
			elements.geneDrugsMessage.textContent = "No drug approved for " + name + " is known to act on " + symbol + ".";
			return;
		}

		elements.geneDrugsMessage.textContent = util.formatNumber(list.length) + (list.length === 1 ? " drug" : " drugs") + " approved for " + name +
			(list.length === 1 ? " acts on " : " act on ") + symbol + (list.length === 1 ? "." : ", newest first.") +
			" First Approved is for any disease.";

		var table = document.createElement("table");
		table.className = "papers trial-list";
		var head = table.createTHead().insertRow();

		["Drug", "How It Works", "First Approved", "Approved For"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		list.forEach(function (entry) {
			var row = rows.insertRow();
			var how = entry.mechanisms.join("; ") || "–";

			addDrugName(row, entry.drug);
			addCell(row, "td", entry.genes > 1 ? how + " (" + symbol + " is one of " + entry.genes + " genes it acts on)" : how, "sponsor-cell")
				.dataset.label = "How It Works";
			addDrugDate(row, entry.drug);
			addCell(row, "td", entry.drug.cancers.map(function (cancer) { return cancer.name; }).join("; "), "sponsor-cell").dataset.label = "Approved For";
		});

		elements.geneDrugsTable.appendChild(table);
	}

	// NIH's dollars for the gene per fiscal year, over the years the page shows, whatever year was chosen.
	function renderGeneDollars(body) {
		var symbol = body.gene.symbol;
		var name = body.term.name;
		var result = state.geneDollars;

		elements.geneDollarsChart.innerHTML = "";
		elements.geneDollarsNotes.innerHTML = "";
		elements.geneDollarsChart.hidden = true;

		if (!result) {
			elements.geneDollarsMessage.textContent = result === null
				? "The server could not load NIH's dollars."
				: "Adding up NIH's dollars…";
			return;
		}

		if (!result.start_year) {
			elements.geneDollarsMessage.textContent = "NIH has no records from these years.";
			return;
		}

		var spent = dollarsOf(body.gene.gene_id);

		if (!spent.dollars) {
			elements.geneDollarsMessage.textContent = (spent.papers
				? "Only " + util.formatNumber(spent.papers) + (spent.papers === 1 ? " paper that ties " : " papers that tie ")
				: "No papers that tie ") + symbol + " to " + name + " got NIH dollars" +
				(spent.papers ? ". That is too few to show any, since one project could make up most of them." : ".");
			return;
		}

		elements.geneDollarsMessage.textContent = "NIH spent " + util.formatDollars(spent.total) + " on " + symbol + " in " + name +
			" from FY" + result.start_year + " to FY" + result.end_year + ", traced through its papers.";
		elements.geneDollarsChart.hidden = false;

		lineChart.draw(elements.geneDollarsChart, [{
			name: symbol,
			color: util.colorFor(1),
			values: spent.dollars.map(function (item) { return {year: item.fiscal_year, value: item.dollars}; }),
		}], {
			yLabel: "NIH Dollars per Fiscal Year",
			formatAxis: util.formatDollars,
			provisionalFrom: dollarsProvisionalFrom(),
		});

		var years = spent.dollars.map(function (item) { return item.fiscal_year; });
		var top = spent.top_project;

		panel.notes(elements.geneDollarsNotes, geneDollarNotes(name), cautions.find([
			top && top.share > 0.5 && {
				text: "One project got " + util.formatPercent(100 * top.share) + " of these dollars: " + top.core_project_num +
					(top.title ? ", " + top.title : "") + ". The chart mostly shows when it was funded.",
			},
			cautions.newestDollars(years, dollarsProvisionalFrom()),
			cautions.dollars(years),
			cautions.geneDollars(name),
		]));
	}

	// ---- Drugs and techniques ----

	function refreshTopics() {
		writeAddress();

		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		topics.load(function () {
			return api.coTopics(term, {
				branch: chosen.branch,
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: TOPIC_LIMIT,
			});
		}, function (body) {
			nameTerm(body.term);
			state.topics = body;
		});
	}

	function renderTopics() {
		var result = state.topics;

		elements.topicsChart.innerHTML = "";
		elements.topicsTable.innerHTML = "";

		if (!result.total) {
			topics.empty("No papers for " + result.term.name + " in this range.");
			return;
		}

		var chosen = options();
		var share = chosen.topicMeasure === "share";
		var name = result.term.name;
		var kind = result.branch === "E" ? "techniques" : "drugs and chemicals";
		var years = result.counts.map(function (item) { return item.year; });
		var found = cautions.find([
			cautions.added([result.term], years, {narrower: chosen.includeNarrower, share: share}),
			cautions.indexing(years),
		]);

		if (!result.topics.length) {
			topics.empty("None of the " + name + " papers in this range are indexed with " + kind + ".");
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
			legendLabel: share ? "of the Term's Papers That Year" : "Papers That Year",
			provisionalFrom: state.provisionalFrom,
			marks: cautions.marks(found),
			details: function (row, index) {
				return [
					{name: share ? "Papers" : "Share", value: share
						? util.formatNumber(row.topic.counts[index].papers)
						: (result.counts[index].papers ? util.formatPercent((100 * row.topic.counts[index].papers) / result.counts[index].papers) : "–")},
					{name: name + " Papers", value: util.formatNumber(result.counts[index].papers)},
				];
			},
			label: (share ? "Share" : "Papers") + " of " + name + " papers indexed with each of the top " + kind + ", by year",
		});

		var notes = [
			share
				? "Each cell is the share of that year's " + name + " papers indexed with the topic, so rows can be compared across years even as papers grow. Years with fewer than " + MIN_SHARE_PAPERS + " " + name + " papers are left blank, since one paper would swing them."
				: "Each cell is papers that year. Counts grow with PubMed, so recent years are darker for most topics; switch Show to a share to compare years fairly.",
			"A topic is a MeSH descriptor from the " + result.branch_name + " branch indexed on the same paper as " + name + ". Topics count as indexed, not rolled up: " +
				(result.branch === "E" ? "Radiotherapy and Radiotherapy, Intensity-Modulated" : "Cisplatin and Platinum Compounds") +
				" are separate rows, and a paper with several topics counts in each.",
			"Shading runs on a square-root scale, so a few dark cells do not wash out the rest.",
		];

		if (chosen.majorOnly) {
			notes.push("Major Topic Only applies to " + name + ": a paper counts when the term is one of its main subjects, whatever the topic's place on the paper.");
		}

		if (chartParts.hasProvisional(years, state.provisionalFrom)) {
			notes.push("From " + state.provisionalFrom + " on, the numbers are provisional (marked above the chart): many recent papers are not indexed yet.");
		}

		panel.notes(elements.topicsNotes, notes, found);

		renderTopicsTable(result);
	}

	function renderTopicsTable(result) {
		elements.topicsTableTitle.textContent = (result.branch === "E" ? "Techniques" : "Drugs and Chemicals") + " Studied with " +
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

	// ---- Clinical trials ----

	function refreshTrials() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		trials.load(function () { return api.termTrialsBy(term, chosen.trialsBy, chosen); }, function (body) {
			nameTerm(body.term);
			state.trials = body;
		});
	}

	function renderTrials() {
		var result = state.trials;
		var name = result.term.name;

		if (!result.total) {
			trials.empty("No clinical trials for " + name + " in this range.");
			return;
		}

		var share = options().trialsMeasure === "share";
		var first = 0;

		if (share) {
			first = result.counts.findIndex(function (item) { return item.trials >= MIN_SHARE_TRIALS; });

			if (first === -1) {
				trials.empty("No year in this range has " + MIN_SHARE_TRIALS + " or more trials on " + name + ", too few for a share to mean much. Show Trials instead.");
				return;
			}
		}

		// Groups without trials take no room in the chart, the legend, or the table.
		var groups = result.groups.filter(function (group) { return group.total > 0; }).map(function (group) {
			return {
				name: group.name,
				color: groupColor(TRIAL_SPLITS[result.by].colors[group.id]),
				total: group.total,
				values: group.counts.slice(first).map(function (item, index) {
					var whole = result.counts[first + index].trials;
					return {year: item.year, value: share ? (whole ? (100 * item.trials) / whole : null) : item.trials};
				}),
			};
		});

		elements.trialsMessage.textContent = util.formatNumber(result.total) + (result.total === 1 ? " trial" : " trials") + " on " + name +
			" started from " + result.start_year + " to " + result.end_year + ".";

		// First group on top, as in the legend and the table.
		stackedChart.draw(elements.trialsChart, groups.slice().reverse(), {
			yLabel: share ? "% of " + name + " Trials" : "Trials Started per Year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			totalName: "All " + name + " Trials",
			provisionalFrom: result.provisional_from,
		});

		renderGroupLegend(elements.trialsLegend, groups);
		renderTrialsNotes(result, share, first);
		elements.trialsTableTitle.textContent = name + " Trials by " + TRIAL_SPLITS[result.by].column + ", " + result.start_year + " to " + result.end_year;
		renderGroupTable(elements.trialsTable, groups, [TRIAL_SPLITS[result.by].column, "Trials", "Share of the Term"], "All " + name, result.total);
	}

	// The years a chart of trials shows, from the one at index first on.
	function shownYears(result, first) {
		return result.counts.slice(first).map(function (item) { return item.year; });
	}

	// The color of a group given its [slot, shade]: how far the series color goes
	// toward black (negative) or white. A group without one is gray.
	function groupColor(color) {
		return color ? d3.interpolateLab(util.colorFor(color[0]), color[1] < 0 ? "#000000" : "#ffffff")(Math.abs(color[1])) : null;
	}

	function renderGroupLegend(element, groups) {
		element.innerHTML = "";

		groups.forEach(function (group) {
			var item = document.createElement("li");

			item.appendChild(colorSwatch(group.color));
			item.appendChild(document.createTextNode(group.name));
			element.appendChild(item);
		});
	}

	function renderTrialsNotes(result, share, first) {
		var name = result.term.name;
		var notes = [
			TRIAL_SPLITS[result.by].note,
			"Trials come from ClinicalTrials.gov, by the year they started. Only interventional trials are counted, the ones that assign a treatment or other intervention to people. Trials whose conditions have no MeSH term are left out, and so are those with no start date or one still to come.",
			"These are registered trials, whether or not they have published anything. The Evidence Pipeline on the Research Types tab counts papers that report trials instead.",
		];

		if (share) {
			notes.push("Shares are of all " + name + " trials started each year, and begin in the first year with " + MIN_SHARE_TRIALS + " of them.");
		}

		if (!result.include_narrower) {
			notes.push("Narrower terms are left out: only trials whose conditions include " + name + " itself count.");
		}

		if (result.provisional_from !== null && result.provisional_from <= result.end_year) {
			notes.push(
				"From " + result.provisional_from + " on, the numbers are provisional (shaded): " +
				"the newest year is not over, and many trials are registered after they start, so their counts will still rise."
			);
		}

		panel.notes(elements.trialsNotes, notes, cautions.find([cautions.trials(shownYears(result, first), share ? "share" : "count")]));
	}

	// One row per group, over the whole range, and a total row.
	function renderGroupTable(element, groups, columns, totalName, sum) {
		element.innerHTML = "";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		columns.forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		groups.forEach(function (group) {
			var row = body.insertRow();
			var cell = row.insertCell();

			cell.appendChild(colorSwatch(group.color));
			cell.appendChild(document.createTextNode(" " + group.name));
			addCell(row, "td", util.formatNumber(group.total));
			addCell(row, "td", util.formatPercent((100 * group.total) / sum));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", totalName);
		addCell(total, "td", util.formatNumber(sum));
		addCell(total, "td", "100%");

		element.appendChild(table);
	}

	// ---- Treatments tested ----

	function refreshTreatments() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		treatments.load(function () {
			return api.termTreatments(term, {
				branch: chosen.treatmentsBranch,
				includeNarrower: chosen.includeNarrower,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: TREATMENT_LIMIT,
			});
		}, function (body) {
			nameTerm(body.term);
			state.treatments = body;
		});
	}

	// MeSH writes new drugs in lowercase (pembrolizumab) and the rest with a capital.
	function treatmentName(item) {
		return /^[a-z]+\b/.test(item.name) ? item.name.charAt(0).toUpperCase() + item.name.slice(1) : item.name;
	}

	function renderTreatments() {
		var result = state.treatments;
		var name = result.term.name;
		var kind = result.branch === "E" ? "techniques" : "drugs and chemicals";

		if (!result.total) {
			treatments.empty("No clinical trials for " + name + " in this range.");
			return;
		}

		if (!result.treatments.length) {
			treatments.empty("None of the " + name + " trials in this range are matched to " + kind + ".");
			return;
		}

		var share = options().treatmentsMeasure === "share";
		var years = result.counts.map(function (item) { return item.year; });

		if (share && !result.counts.some(function (item) { return item.trials >= MIN_SHARE_TRIALS; })) {
			share = false; // Shares are what the page opens with, so show something for a rare cancer.
			treatments.warn("This shows trials, not shares: no year in this range has " + MIN_SHARE_TRIALS + " or more trials on " + name + ", too few for a share to mean much.");
		}

		elements.treatmentsMessage.textContent =
			util.formatPercent((100 * result.with_treatment) / result.total) + " of " + name + " trials (" +
			util.formatNumber(result.with_treatment) + " of " + util.formatNumber(result.total) + ") test at least one of the " + kind +
			" in MeSH. " + (result.treatments.length === 1 ? "This is the only one." : "These are the " + result.treatments.length + " in the most trials.");

		var rows = result.treatments.map(function (item) {
			return {
				name: treatmentName(item),
				treatment: item,
				values: item.counts.map(function (count, index) {
					var whole = result.counts[index].trials;
					return share ? (whole >= MIN_SHARE_TRIALS ? (100 * count.trials) / whole : null) : count.trials;
				}),
			};
		});

		heatmapChart.draw(elements.treatmentsChart, years, rows, {
			formatValue: share ? util.formatPercent : d3.format(",d"),
			legendLabel: share ? "of the Term's Trials That Year" : "Trials That Year",
			provisionalFrom: result.provisional_from,
			details: function (row, index) {
				var trials = row.treatment.counts[index].trials;
				var whole = result.counts[index].trials;

				return [
					{name: share ? "Trials" : "Share", value: share ? util.formatNumber(trials) : (whole ? util.formatPercent((100 * trials) / whole) : "–")},
					{name: name + " Trials", value: util.formatNumber(whole)},
				];
			},
			label: (share ? "Share" : "Trials") + " of " + name + " trials testing each of the top " + kind + ", by year",
		});

		renderTreatmentsNotes(result, share, years);
		renderTreatmentsTable(result);
	}

	function renderTreatmentsNotes(result, share, years) {
		var name = result.term.name;
		var notes = [
			share
				? "Each cell is the share of the " + name + " trials started that year that test the treatment. Years with fewer than " + MIN_SHARE_TRIALS + " " + name + " trials are left blank, since one trial would swing them."
				: "Each cell is the trials started that year. More trials are registered every year, so recent years are darker for most treatments; switch Show to a share to compare years fairly.",
			"Treatments are the MeSH terms ClinicalTrials.gov matched to what each trial tests, so a treatment MeSH has no term for is missing, and some matches are wrong. A drug given to every group for comparison counts too.",
			"Treatments count as matched, not rolled up to broader terms, and a trial of several counts in each row.",
			"Shading runs on a square-root scale, so a few dark cells do not wash out the rest.",
		];

		if (chartParts.hasProvisional(years, result.provisional_from)) {
			notes.push(
				"From " + result.provisional_from + " on, the numbers are provisional (marked above the chart): " +
				"the newest year is not over, and many trials are registered after they start."
			);
		}

		panel.notes(elements.treatmentsNotes, notes, cautions.find([cautions.trials(years, share ? "share" : "count")]));
	}

	function renderTreatmentsTable(result) {
		elements.treatmentsTableTitle.textContent = (result.branch === "E" ? "Techniques" : "Drugs and Chemicals") + " Tested for " +
			result.term.name + ", " + result.start_year + " to " + result.end_year;
		elements.treatmentsTable.innerHTML = "";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Treatment", "Trials", "Share of the Term"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		result.treatments.forEach(function (item) {
			var row = body.insertRow();
			addCell(row, "td", treatmentName(item));
			addCell(row, "td", util.formatNumber(item.total));
			addCell(row, "td", util.formatPercent((100 * item.total) / result.total));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", "100%");

		elements.treatmentsTable.appendChild(table);
	}

	// ---- Where trials are run ----

	function refreshCountries() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		countries.load(function () { return api.termCountries(term, chosen); }, function (body) {
			nameTerm(body.term);
			state.countries = body;
		});
	}

	function renderCountries() {
		var result = state.countries;
		var name = result.term.name;

		if (!result.total) {
			countries.empty("No clinical trials for " + name + " in this range.");
			return;
		}

		if (!result.countries.length) {
			countries.empty("None of the " + name + " trials in this range list a site.");
			return;
		}

		var share = options().countriesMeasure === "share";
		var first = 0;

		if (share) {
			first = result.counts.findIndex(function (item) { return item.trials >= MIN_SHARE_TRIALS; });

			if (first === -1) {
				share = false; // Shares are what the page opens with, so show something for a rare cancer.
				first = 0;
				countries.warn("This shows trials, not shares: no year in this range has " + MIN_SHARE_TRIALS + " or more trials on " + name + ", too few for a share to mean much.");
			}
		}

		var lines = result.countries.slice(0, COUNTRY_LINES).map(function (country, index) {
			return {
				name: country.name,
				color: util.colorFor(index + 1),
				values: country.counts.slice(first).map(function (item, i) {
					var whole = result.counts[first + i].trials;
					return {year: item.year, value: share ? (whole >= MIN_SHARE_TRIALS ? (100 * item.trials) / whole : null) : item.trials};
				}),
			};
		});
		var more = result.countries.length + result.other_countries - lines.length;

		elements.countriesMessage.textContent =
			util.formatNumber(result.with_country) + " of " + util.formatNumber(result.total) + " " + name + " trials list where they are run, " +
			util.formatNumber(result.several_countries) + " of them in more than one country. " +
			(lines.length === 1 ? "This is the only country." : "These are the " + lines.length + " countries with the most trials" +
				(more ? "; " + util.formatNumber(more) + " more are not drawn." : "."));

		lineChart.draw(elements.countriesChart, lines, {
			yLabel: share ? "% of " + name + " Trials" : "Trials Started per Year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			provisionalFrom: result.provisional_from,
		});

		elements.countriesLegend.innerHTML = "";

		lines.forEach(function (line) {
			var item = document.createElement("li");

			item.appendChild(colorSwatch(line.color));
			item.appendChild(document.createTextNode(line.name));
			elements.countriesLegend.appendChild(item);
		});

		renderCountriesNotes(result, share, first);
		renderCountriesTable(result, lines);
	}

	function renderCountriesNotes(result, share, first) {
		var name = result.term.name;
		var notes = [
			"Each line is the " + (share ? "share of the " + name + " trials started each year that have" : name + " trials started each year with") +
				" a site in that country. A trial with sites in several countries counts for each, so the lines are not stacked and can add up to more than all the trials.",
			"Countries are where the trials are run, not where their sponsors are. Trials that list no site, such as those withdrawn before they opened, count for no country" + (share ? ", but are in the total the shares are of." : "."),
			"ClinicalTrials.gov is a United States registry. Trials in other countries may be registered only elsewhere, so those countries can look smaller than they are.",
		];

		if (share) {
			notes.push("Years with fewer than " + MIN_SHARE_TRIALS + " " + name + " trials are left out of the shares, since one trial would swing them.");
		}

		if (result.provisional_from !== null && result.provisional_from <= result.end_year) {
			notes.push(
				"From " + result.provisional_from + " on, the numbers are provisional (shaded): " +
				"the newest year is not over, and many trials are registered after they start."
			);
		}

		panel.notes(elements.countriesNotes, notes, cautions.find([cautions.trials(shownYears(result, first), share ? "share" : "count")]));
	}

	// Every country in the answer, with a swatch for those the chart draws.
	function renderCountriesTable(result, lines) {
		elements.countriesTableTitle.textContent = result.term.name + " Trials by Country, " + result.start_year + " to " + result.end_year;
		elements.countriesTable.innerHTML = "";

		var table = document.createElement("table");
		var head = table.createTHead().insertRow();

		["Country", "Trials", "Share of the Term"].forEach(function (text) {
			addCell(head, "th", text);
		});

		var body = table.createTBody();

		result.countries.forEach(function (country, index) {
			var row = body.insertRow();
			var cell = row.insertCell();

			if (lines[index]) {
				cell.appendChild(colorSwatch(lines[index].color));
				cell.appendChild(document.createTextNode(" "));
			}

			cell.appendChild(document.createTextNode(country.name));
			addCell(row, "td", util.formatNumber(country.total));
			addCell(row, "td", util.formatPercent((100 * country.total) / result.total));
		});

		var total = table.createTFoot().insertRow();
		addCell(total, "td", "All " + result.term.name);
		addCell(total, "td", util.formatNumber(result.total));
		addCell(total, "td", "100%");

		elements.countriesTable.appendChild(table);
	}

	// ---- Results reported ----

	function refreshResults() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		results.load(function () { return api.termResults(term, chosen); }, function (body) {
			nameTerm(body.term);
			state.results = body;
		});
	}

	function renderResults() {
		var result = state.results;
		var name = result.term.name;

		if (!result.total) {
			results.empty("No clinical trials for " + name + " finished in this range.");
			return;
		}

		var share = options().resultsMeasure === "share";
		var first = 0;

		if (share) {
			first = result.counts.findIndex(function (item) { return item.trials >= MIN_SHARE_TRIALS; });

			if (first === -1) {
				share = false; // Shares are what the page opens with, so show something for a rare cancer.
				first = 0;
				results.warn("This shows trials, not shares: no year in this range has " + MIN_SHARE_TRIALS + " or more finished trials on " + name + ", too few for a share to mean much.");
			}
		}

		var totals = {};

		result.groups.forEach(function (group) { totals[group.id] = group.total; });

		var groups = result.groups.filter(function (group) { return group.total > 0; }).map(function (group) {
			return {
				name: group.name,
				color: groupColor(RESULT_COLORS[group.id]),
				total: group.total,
				values: group.counts.slice(first).map(function (item, index) {
					var whole = result.counts[first + index].trials;
					return {year: item.year, value: share ? (whole ? (100 * item.trials) / whole : null) : item.trials};
				}),
			};
		});

		elements.resultsMessage.textContent =
			util.formatNumber(result.total) + " " + name + (result.total === 1 ? " trial" : " trials") + " finished from " + result.start_year + " to " + result.end_year + ". " +
			util.formatPercent((100 * (totals["posted-and-paper"] + totals.posted)) / result.total) + " have results on ClinicalTrials.gov, " +
			util.formatPercent((100 * totals.paper) / result.total) + " have only a paper, and " +
			util.formatPercent((100 * totals.none) / result.total) + " have neither.";

		// First group on top, as in the legend and the table.
		stackedChart.draw(elements.resultsChart, groups.slice().reverse(), {
			yLabel: share ? "% of Finished " + name + " Trials" : "Trials Finished per Year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			totalName: "All Finished " + name + " Trials",
			provisionalFrom: result.provisional_from,
		});

		renderGroupLegend(elements.resultsLegend, groups);
		renderResultsNotes(result, share, first);
		elements.resultsTableTitle.textContent = "Results of " + name + " Trials Finished from " + result.start_year + " to " + result.end_year;
		renderGroupTable(elements.resultsTable, groups, ["Results", "Trials", "Share of Finished Trials"], "All Finished", result.total);
	}

	function renderResultsNotes(result, share, first) {
		var name = result.term.name;
		var notes = [
			"Years here are when a trial finished, not when it started: the day the last person was measured for its main outcome. A finished trial is completed or was stopped early (terminated), and those with no finish date are left out.",
			"United States law has required results on ClinicalTrials.gov within about a year for many trials of drugs and devices that finished after December 26, 2007, which is why they jump in 2008. Many other trials, such as those run only in other countries, do not have to post them.",
			"A paper is one the sponsor lists as reporting the trial, or one ClinicalTrials.gov found because it names the trial, which may not give its results. A paper that never mentions the trial's ID is missing, so Neither does not always mean unpublished.",
		];

		if (share) {
			notes.push("Shares are of all " + name + " trials that finished each year, and begin in the first year with " + MIN_SHARE_TRIALS + " of them.");
		}

		if (result.provisional_from !== null && result.provisional_from <= result.end_year) {
			notes.push(
				"From " + result.provisional_from + " on, the numbers are provisional (shaded): " +
				"results usually come a year or more after a trial finishes, so more of these trials will report them."
			);
		}

		panel.notes(elements.resultsNotes, notes, cautions.find([cautions.trials(shownYears(result, first), share ? "share" : "count")]));
	}

	// ---- All trials ----

	function refreshTrialList(offset) {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		trialList.load(function () {
			return api.termTrials(term, {
				includeNarrower: chosen.includeNarrower,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				phase: chosen.trialPhase,
				status: chosen.trialStatus,
				limit: TRIALS_PER_PAGE,
				offset: offset,
			});
		}, function (body) {
			nameTerm(body.term);
			state.trialList = body;
		});
	}

	// The names of the phase and status the list is of, as in "Phase 3 and Recruiting".
	function trialFilters(body) {
		return [[elements.trialListPhase, body.phase], [elements.trialListStatus, body.status]].filter(function (pair) {
			return pair[1];
		}).map(function (pair) {
			return pair[0].querySelector('option[value="' + pair[1] + '"]').textContent;
		}).join(" and ");
	}

	function renderTrialList() {
		var body = state.trialList;
		var name = body.term.name;
		var filters = trialFilters(body);

		elements.trialListTable.innerHTML = "";

		if (!body.total) {
			trialList.empty("No clinical trials for " + name + " in this range" + (filters ? " match " + filters : "") + ".");
			return;
		}

		var one = body.total === 1;
		var count = util.formatNumber(body.total) + (one ? " trial on " : " trials on ") + name;

		elements.trialListMessage.textContent =
			(filters ? count + (one ? " matches " : " match ") + filters : (one ? "There is " : "There are ") + count) +
			(one ? "." : ", latest start first.") + " Click a trial's ID to see more about it.";

		var table = document.createElement("table");
		table.className = "papers trial-list";
		var head = table.createTHead().insertRow();

		["Trial", "Phase", "Status", "Start", "Sponsor", "People"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.trials.forEach(function (item) {
			var row = rows.insertRow();
			var cell = row.insertCell();
			var button = document.createElement("button");

			cell.className = "grants-cell";
			button.type = "button";
			button.className = "link";
			button.textContent = item.nct_id;
			button.title = "Show This Trial's Details, Papers, and Grants";
			button.addEventListener("click", function () { openTrial(item.nct_id, 0, elements.trialListPanel); });
			cell.appendChild(button);
			cell.appendChild(document.createTextNode(" " + (item.title || "")));

			addCell(row, "td", item.phase).dataset.label = "Phase";
			addCell(row, "td", item.status || "–").dataset.label = "Status";
			addCell(row, "td", item.start.date).dataset.label = "Start";
			addCell(row, "td", item.sponsor || "–", "sponsor-cell").dataset.label = "Sponsor";
			addCell(row, "td", item.enrollment === null ? "–" : util.formatNumber(item.enrollment)).dataset.label = "People";
		});

		elements.trialListTable.appendChild(table);

		var last = body.offset + body.trials.length;

		elements.trialListPage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.total);
		elements.trialListPrevious.hidden = body.offset === 0;
		elements.trialListNext.hidden = last >= body.total;

		panel.notes(elements.trialListNotes, [
			"The list comes from the trials the charts above count, which Phase and Status here do not change. People is how many enrolled, or for a trial still under way, how many the sponsor expects.",
			"Phase and Status use the same groups as Trials per Year. Phase 1/2 and Phase 2/3 are groups of their own, so Phase 2 leaves them out. Recruiting includes trials enrolling by invitation.",
		]);
	}

	// ---- Approved drugs ----

	// A drug's name, with its brand when that differs.
	function addDrugName(row, drug) {
		var cell = row.insertCell();
		var brand = drug.fda && drug.fda.brand;

		cell.className = "grants-cell";
		cell.appendChild(util.outsideLink(CHEMBL_URL + drug.chembl_id, titleCase(drug.name), "Open the Drug on ChEMBL"));

		if (brand && brand.toUpperCase() !== drug.name.toUpperCase()) {
			cell.appendChild(document.createTextNode(" (" + titleCase(brand) + ")"));
		}
	}

	// The FDA's day, or else ChEMBL's year.
	function addDrugDate(row, drug) {
		var when = addCell(row, "td", drug.fda ? "" : (drug.year === null ? "–" : String(drug.year)));
		when.dataset.label = "First Approved";

		if (drug.fda) {
			when.appendChild(util.outsideLink(DRUGSFDA_URL + drug.fda.appl_no, drug.fda.date, "Open the Approval on Drugs@FDA"));
		}
	}

	function refreshApproved(offset) {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		approved.load(function () {
			return api.termDrugs(term, {
				includeNarrower: chosen.includeNarrower,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
				limit: DRUGS_PER_PAGE,
				offset: offset,
			});
		}, function (body) {
			nameTerm(body.term);
			state.approved = body;
		});
	}

	function renderApproved() {
		var body = state.approved;
		var name = body.term.name;
		var ranged = body.start_year !== null || body.end_year !== null;

		elements.approvedTable.innerHTML = "";

		if (!body.total) {
			approved.empty("No drugs approved for " + name + (ranged ? " were first approved in this range." : " are in ChEMBL's records."));
			return;
		}

		var one = body.total === 1;

		elements.approvedMessage.textContent = util.formatNumber(body.total) + (one ? " drug" : " drugs") + " approved for " + name +
			(ranged ? (one ? " was" : " were") + " first approved in this range" : "") + (one ? "." : ", newest first.");

		var table = document.createElement("table");
		table.className = "papers trial-list";
		var head = table.createTHead().insertRow();

		["Drug", "Kind", "First Approved", "Approved For"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.drugs.forEach(function (drug) {
			var row = rows.insertRow();

			addDrugName(row, drug);
			addCell(row, "td", drug.kind || "–").dataset.label = "Kind";
			addDrugDate(row, drug);
			addCell(row, "td", drug.cancers.map(function (cancer) { return cancer.name; }).join("; "), "sponsor-cell").dataset.label = "Approved For";
		});

		elements.approvedTable.appendChild(table);

		var last = body.offset + body.drugs.length;

		elements.approvedPage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(last) + " of " + util.formatNumber(body.total);
		elements.approvedPrevious.hidden = body.offset === 0;
		elements.approvedNext.hidden = last >= body.total;

		var notes = [
			"First Approved is when the drug was first approved for any disease, which can be years before it was approved for " + name + ". Neither source says when each later use was added.",
			body.fda_available
				? "A full date is the FDA's, from Drugs@FDA. A year alone is ChEMBL's, for a drug Drugs@FDA does not have: one approved only in another country, or a cell or gene therapy, which another part of the FDA approves."
				: "The Drugs@FDA database is not available, so every year is ChEMBL's, which can be that of an approval in another country.",
			"Approved For comes from ChEMBL, which reads it from US drug labels, the FDA, the European Medicines Agency, and the World Health Organization's list of cancer drugs. It can miss some uses.",
			"Some drugs, such as cisplatin, are listed only for Neoplasms (cancer in general), so they do not show under a single cancer. The list also has drugs for the side effects of cancer and for finding tumors on scans, and Neoplasms has a few conditions MeSH files there, such as Myasthenia Gravis.",
		];

		if (body.undated) {
			notes.push(util.formatNumber(body.undated) + (body.undated === 1 ? " drug has" : " drugs have") + " no known year" +
				(ranged ? ", so " + (body.undated === 1 ? "it is" : "they are") + " left out of this range." : " and " + (body.undated === 1 ? "comes" : "come") + " last."));
		}

		panel.notes(elements.approvedNotes, notes);
	}

	// ---- Trial panel ----

	// Opens under the section it was opened from (after).
	function openTrial(nctId, offset, after) {
		var opened = Boolean(after);

		if (opened) {
			after.after(elements.trialPanel);
		}

		state.trial = nctId;
		elements.trialPanel.hidden = false;
		elements.trialTitle.textContent = nctId;

		trial.load(function () {
			return api.trial(nctId, {limit: PAPERS_PER_PAGE, offset: offset});
		}, function (body) {
			state.trialBody = body;
		});

		if (opened) {
			elements.trialPanel.scrollIntoView({behavior: "smooth", block: "start"});
		}
	}

	function closeTrial() {
		state.trial = null;
		state.trialBody = null;
		elements.trialPanel.hidden = true;
	}

	function renderTrial() {
		var body = state.trialBody;

		if (!body) {
			return; // Closed while it was loading.
		}

		[elements.trialDetails, elements.trialLinks, elements.trialTreatments, elements.trialGrants, elements.trialPapers].forEach(function (element) {
			element.innerHTML = "";
		});

		elements.trialTitle.textContent = body.nct_id + (body.title ? ": " + body.title : "");
		elements.trialMessage.textContent = body.official_title && body.official_title !== body.title ? body.official_title : "";

		var places = body.sites ? util.formatNumber(body.sites) + (body.sites === 1 ? " site" : " sites") : "";

		if (body.countries.length) {
			places += (places ? " in " : "") + body.countries.join(", ");
		}

		[
			["Acronym", body.acronym],
			["Study Type", body.study_type === "Interventional" ? null : body.study_type],
			["Phase", body.phase],
			["Status", body.status],
			["Why It Stopped", body.why_stopped],
			["Purpose", body.purpose],
			["Start", trialDate(body.start)],
			["Primary Completion", trialDate(body.primary_completion)],
			["Completion", trialDate(body.completion)],
			["People", body.enrollment === null ? null : util.formatNumber(body.enrollment) + (body.enrollment_estimated ? " (Expected)" : "")],
			["Sponsor", body.sponsor],
			["Collaborators", body.collaborators.join("; ")],
			["Conditions", body.conditions.join("; ")],
			["Places", places],
			["Results", body.has_results ? "Posted on ClinicalTrials.gov" : "Not Posted on ClinicalTrials.gov"],
		].forEach(function (pair) {
			if (pair[1]) {
				var term = document.createElement("dt");
				var value = document.createElement("dd");

				term.textContent = pair[0];
				value.textContent = pair[1];
				elements.trialDetails.appendChild(term);
				elements.trialDetails.appendChild(value);
			}
		});

		elements.trialLinks.appendChild(util.outsideLink(TRIAL_URL + body.nct_id, "Open in ClinicalTrials.gov"));

		renderTrialTreatments(body);
		renderTrialGrants(body);
		renderTrialPapers(body);
	}

	function trialDate(value) {
		return value ? value.date + (value.estimated ? " (Expected)" : "") : null;
	}

	function renderTrialTreatments(body) {
		elements.trialTreatmentsTitle.textContent = "Treatments (" + body.treatments.length + ")";

		elements.trialTreatments.hidden = !body.treatments.length;

		if (!body.treatments.length) {
			return;
		}

		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Treatment", "Kind"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.treatments.forEach(function (item) {
			var row = rows.insertRow();
			addCell(row, "td", item.name);
			addCell(row, "td", item.type || "–").dataset.label = "Kind";
		});

		elements.trialTreatments.appendChild(table);
	}

	// A grant RePORTER has opens in the grant panel, under the trial.
	function renderTrialGrants(body) {
		elements.trialGrantsTitle.textContent = "Grants and Contracts (" + body.grants.length + ")";

		elements.trialGrants.hidden = !body.grants.length;

		if (!body.grants.length) {
			return;
		}

		var table = document.createElement("table");
		table.className = "papers";
		var head = table.createTHead().insertRow();

		["Grant", "Agency", "Title"].forEach(function (text) { addCell(head, "th", text); });

		var rows = table.createTBody();

		body.grants.forEach(function (item) {
			var row = rows.insertRow();
			var cell = row.insertCell();

			if (item.in_reporter) {
				var button = document.createElement("button");

				button.type = "button";
				button.className = "link";
				button.textContent = item.grant_id;
				button.title = "Show This Grant's Years, Dollars, Trials, and Papers";
				button.addEventListener("click", function () { openGrant(item.core_project_num, 0, elements.trialPanel); });
				cell.appendChild(button);
			} else {
				cell.textContent = item.grant_id;
			}

			addCell(row, "td", item.agency || "–").dataset.label = "Agency";
			addCell(row, "td", item.title || "–", "grants-cell").dataset.label = "Title";
		});

		elements.trialGrants.appendChild(table);
	}

	function renderTrialPapers(body) {
		elements.trialPapersTitle.textContent = "Papers (" + util.formatNumber(body.papers_total) + ")";
		elements.trialPage.textContent = "";
		elements.trialPrevious.hidden = body.offset === 0;
		elements.trialNext.hidden = body.offset + body.papers.length >= body.papers_total;

		elements.trialPapers.hidden = !body.papers.length;

		if (!body.papers.length) {
			return;
		}

		elements.trialPapers.appendChild(paperTable(body.papers, {
			label: "Link to the Trial",
			text: function (paper) { return paper.reports_results ? "Reports Results" : "Names the Trial"; },
		}));

		elements.trialPage.textContent = util.formatNumber(body.offset + 1) + "–" + util.formatNumber(body.offset + body.papers.length) +
			" of " + util.formatNumber(body.papers_total);
	}

	// ---- Funding ----

	function refreshFunding() {
		writeAddress();

		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		funding.load(function () {
			return api.funding(term, {
				by: chosen.fundersBy,
				includeNarrower: chosen.includeNarrower,
				majorOnly: chosen.majorOnly,
				startYear: chosen.startYear,
				endYear: chosen.endYear,
			});
		}, function (body) {
			nameTerm(body.term);
			state.funding = body;
		});
	}

	function renderFunding() {
		var result = state.funding;

		elements.fundingChart.innerHTML = "";
		elements.fundingLegend.innerHTML = "";
		elements.fundingTable.innerHTML = "";

		if (!result.total) {
			funding.empty("No papers for " + result.term.name + " in this range.");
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

		var years = result.counts.map(function (item) { return item.year; });
		var found = cautions.find([
			cautions.funders(),
			cautions.added([result.term], years, {narrower: chosen.includeNarrower, share: share}),
			cautions.indexing(years),
		]);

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
			yLabel: share ? "% of " + name + " Papers" : "Papers per Year",
			formatAxis: share ? function (v) { return d3.format("~g")(v) + "%"; } : d3.format(",~g"),
			formatValue: share ? util.formatPercent : d3.format(",d"),
			provisionalFrom: state.provisionalFrom,
			marks: cautions.marks(found),
			reference: {
				name: "Any Grant",
				values: result.counts.map(function (item, i) { return {year: item.year, value: valueOf(item.with_grant, i)}; }),
			},
		});

		var legend = [{name: "Any Grant", color: null}].concat(lines);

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
			"Each line is the " + (share ? "share of " + name + " papers" : "number of " + name + " papers") + " listing that funder. A paper listing several funders counts for each, so the lines are not stacked and can add up to more than the gray line." +
				(result.by === "country" ? " Countries are those of the agencies, as PubMed records them, not of the authors." : " Agencies are named as PubMed records them."),
			"NIH agencies (such as NCI NIH HHS) and the United States look bigger than they are, and the gray line is a lower bound on how much of the research is funded.",
		];

		if (share) {
			notes.push("Years with fewer than " + MIN_SHARE_PAPERS + " " + name + " papers are left out of the shares, since one paper would swing them.");
		}

		if (chosen.majorOnly) {
			notes.push("Major Topic Only applies to " + name + ": a paper counts when the term is one of its main subjects.");
		}

		if (chartParts.hasProvisional(years, state.provisionalFrom)) {
			notes.push("From " + state.provisionalFrom + " on, the numbers are provisional (shaded): grants and MeSH terms are still being added to recent papers.");
		}

		panel.notes(elements.fundingNotes, notes, found);

		renderFundingTable(result, lines);
	}

	function renderFundingTable(result, lines) {
		elements.fundingTableTitle.textContent = (result.by === "country" ? "Funding Countries" : "Funding Agencies") + " for " +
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
		addCell(total, "td", "Any Grant");
		addCell(total, "td", util.formatNumber(result.with_grant));
		addCell(total, "td", util.formatPercent((100 * result.with_grant) / result.total));

		elements.fundingTable.appendChild(table);
	}

	// ---- NIH dollars ----

	function refreshDollars() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		dollars.load(function () {
			return Promise.all([
				api.termDollars(term, chosen),
				chosen.dollarsBy ? api.termDollarsBy(term, chosen.dollarsBy, chosen) : null,
			]);
		}, function (answers) {
			nameTerm(answers[0].term);
			state.dollars = answers[0];
			state.dollarsBy = answers[1];
		});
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
		elements.dollarsTable.innerHTML = "";

		var name = result.term.name;

		if (!result.total) {
			dollars.empty("No NIH project lists a " + name + " paper in these years.");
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
			yLabel: share ? "% of NIH Dollars" : "NIH Dollars per Fiscal Year",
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
			"Dollars reach a term only through papers, so a project that has not published yet adds nothing, and the newest fiscal years show less than they will." +
				(state.provisionalFrom ? " From FY" + state.provisionalFrom + " on they are shaded, as papers' provisional years are on the other charts." : ""),
			"A project has no MeSH terms of its own, so its dollars are traced through its papers. Each fiscal year, a project's dollars are shared equally among the papers it lists, whatever their year, and each paper's share among its cancer terms. " + name + " gets the part that falls on it" + (chosen.includeNarrower ? " and its narrower terms." : ", not on its narrower terms."),
			"Dollars are NIH's alone, in the dollars of each year (not adjusted for inflation). Years are NIH fiscal years, October to September: FY2024 began in October 2023.",
		];

		if (split) {
			notes.unshift(DOLLAR_SPLITS[split.by].note + " The layers add up to the dollars for " + name + " each year.");
		}

		if (chosen.dollarsMeasure === "share" && state.nihDollars === null) {
			notes.push("NIH's dollars per year could not be loaded, so the chart shows dollars.");
		}

		if (chosen.majorOnly) {
			notes.push("Major Topic Only takes a paper's cancer terms to be its major topics, for " + name + " and for the split alike.");
		}

		panel.notes(elements.dollarsNotes, notes, cautions.find([
			!share && cautions.dollars(result.dollars.map(function (item) { return item.fiscal_year; })),
		]));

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
		elements.dollarsTableTitle.textContent = "NIH Dollars for " + split.term.name + " by " +
			DOLLAR_SPLITS[split.by].column + ", FY" + split.start_year + " to FY" + split.end_year;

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
		elements.dollarsTableTitle.textContent = "NIH Dollars for " + result.term.name + ", FY" + result.start_year + " to FY" + result.end_year;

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

	// ---- Where NIH's dollars go ----

	function refreshPlaces() {
		if (!yearsFit()) {
			return;
		}

		var term = state.term.ui;
		var chosen = options();

		places.load(function () {
			return api.termRecipients(term, chosen.placesBy, Object.assign({limit: PLACE_LIMIT}, chosen));
		}, function (body) {
			nameTerm(body.term);
			state.places = body;
		});
	}

	function renderPlaces() {
		var result = state.places;

		elements.placesMap.innerHTML = "";
		elements.placesTable.innerHTML = "";

		var name = result.term.name;
		var kind = PLACES[result.by];

		if (!result.total) {
			places.empty("No NIH project lists a " + name + " paper in these years.");
			return;
		}

		var top = result.recipients[0];
		var years = " from FY" + result.start_year + " to FY" + result.end_year;
		var share = function (dollars) { return util.formatPercent((100 * dollars) / result.total); };
		var counts = {
			organization: "organizations",
			state: "states",
			country: "countries",
			investigator: "investigators",
		};
		var listed = result.recipients.length + result.other_recipients;

		elements.placesMessage.textContent = top
			? util.formatDollars(result.total) + " of NIH's dollars for " + name + years + " went to " +
				util.formatNumber(listed) + " " + counts[result.by] + ". The most, " +
				util.formatDollars(top.dollars) + " (" + share(top.dollars) + "), went to " + displayName(result.by, top) + "."
			: "None of NIH's dollars for " + name + years + " have a " + kind.column.toLowerCase() + " recorded.";

		// Only the states have a map to switch to.
		places.setChart(result.by === "state");

		if (result.by === "state") {
			var values = {};
			var byName = {};

			result.recipients.forEach(function (item) {
				values[item.name] = item.dollars;
				byName[item.name] = item;
			});

			stateMap.draw(elements.placesMap, values, {
				formatValue: util.formatDollars,
				legendLabel: "NIH Dollars for " + name + years,
				label: "Map of NIH dollars for " + name + " by US state",
				details: function (stateName) {
					var item = byName[stateName];
					return item ? [
						{name: "Share of the Term", value: share(item.dollars)},
						{name: "Projects", value: util.formatNumber(item.projects)},
					] : [];
				},
			}).catch(function (error) {
				panel.show(elements.placesMap, {
					kind: "error",
					title: "Could Not Draw the Map",
					text: "Switch to Table to see the states.",
					details: error.message,
				});
			});
		}

		renderPlacesTable(result, kind, share);

		var notes = [
			kind.note,
			"Dollars are traced through papers, as above: each award's part for " + name + " goes to its " + kind.column.toLowerCase() + ".",
		];

		panel.notes(elements.placesNotes, notes);
	}

	// How a recipient reads in a sentence: an organization's or investigator's name as NIH writes it.
	function displayName(by, item) {
		if (by === "investigator" || by === "organization") {
			return item.name + (item.organization ? " (" + item.organization + ")" : "");
		}

		// The United States, the United Kingdom, the Netherlands.
		return /^(United |Netherlands)/.test(item.name) ? "the " + item.name : item.name;
	}

	function renderPlacesTable(result, kind, share) {
		var columns = [kind.column];

		if (result.by === "organization") {
			columns.push("Place");
		} else if (result.by === "investigator") {
			columns.push("Organization");
		}

		columns = columns.concat(["Dollars", "Share of the Term", "Projects"]);

		var table = document.createElement("table");
		table.className = "places";
		var head = table.createTHead().insertRow();

		columns.forEach(function (text, index) {
			addCell(head, "th", text, index >= columns.length - 3 ? "number" : null);
		});

		var body = table.createTBody();

		function addRow(section, label, detail, dollars, projects) {
			var row = section.insertRow();

			addCell(row, "td", label);

			if (columns.length === 5) {
				addCell(row, "td", detail || "");
			}

			addCell(row, "td", util.formatDollars(dollars), "number");
			addCell(row, "td", share(dollars), "number");
			addCell(row, "td", projects === null ? "" : util.formatNumber(projects), "number");
		}

		result.recipients.forEach(function (item) {
			var detail = null;

			if (result.by === "organization") {
				// NIH's own labs have no city or state, only the country.
				detail = [item.city ? titleCase(item.city) : null, item.state, item.country !== "United States" || !item.state ? item.country : null]
					.filter(Boolean)
					.join(", ");
			} else if (result.by === "investigator") {
				detail = item.organization;
			}

			addRow(body, item.name, detail, item.dollars, item.projects);
		});

		var foot = table.createTFoot();

		if (result.other_total) {
			addRow(foot, kind.other + " (" + util.formatNumber(result.other_recipients) + ")", null, result.other_total, null);
		}

		if (result.abroad_total) {
			addRow(foot, "Outside the United States", null, result.abroad_total, null);
		}

		if (result.unknown_total) {
			addRow(foot, kind.unknown, null, result.unknown_total, null);
		}

		addRow(foot, "All of " + result.term.name, null, result.total, null);

		elements.placesTable.appendChild(table);
	}

	// ExPORTER writes cities in capitals: BOSTON as Boston.
	function titleCase(text) {
		return text.toLowerCase().replace(/(^|[\s\-'.])([a-z])/g, function (match, before, letter) {
			return before + letter.toUpperCase();
		});
	}

	// ---- Investigators per fiscal year ----

	function refreshInvestigators() {
		var term = state.term.ui;
		var chosen = options();

		investigators.load(function () { return api.termInvestigators(term, chosen); }, function (body) {
			nameTerm(body.term);
			state.investigators = body;
		});
	}

	function renderInvestigators() {
		var result = state.investigators;

		elements.investigatorsChart.innerHTML = "";

		var name = result.term.name;

		if (!result.investigators) {
			investigators.empty("No NIH award with dollars for " + name + " lists an investigator in these years.");
			return;
		}

		var showNew = options().investigatorsMeasure === "new";
		var busiest = result.years.reduce(function (best, item) { return item.investigators > best.investigators ? item : best; }, result.years[0]);

		elements.investigatorsMessage.textContent =
			util.formatNumber(result.investigators) + " principal investigators led NIH awards with dollars for " + name +
			" from FY" + result.start_year + " to FY" + result.end_year + ", the most in FY" + busiest.fiscal_year +
			" (" + util.formatNumber(busiest.investigators) + ").";

		lineChart.draw(elements.investigatorsChart, [{
			name: showNew ? "New Investigators" : "Investigators",
			color: util.colorFor(showNew ? 3 : 1),
			values: result.years.map(function (item) {
				return {year: item.fiscal_year, value: showNew ? item.new_investigators : item.investigators};
			}),
		}], {
			yLabel: showNew ? "New Investigators per Fiscal Year" : "Investigators per Fiscal Year",
			formatAxis: d3.format(",d"),
			provisionalFrom: state.provisionalFrom,
		});

		var notes = [
			"An investigator counts in a fiscal year when they lead an award whose dollars reach " + name + " through its papers that year. So, as with the dollars, the newest years show fewer than they will.",
		];

		if (showNew && result.new_from) {
			notes.push("A new investigator leads an NIH award, for any term, for the first time that year. NIH's records here start in FY" +
				(result.new_from - 5) + ", so new investigators are counted from FY" + result.new_from + ": before then, a first year in the records is often not a first award.");
		}

		panel.notes(elements.investigatorsNotes, notes);
	}

	// ---- Address bar ----

	// Chooses a menu's option by value, or its first when there is no such option.
	function chooseOption(select, value) {
		select.value = value || "";

		if (select.selectedIndex === -1) {
			select.selectedIndex = 0;
		}
	}

	function readAddress() {
		var params = new URLSearchParams(window.location.search);

		// The name arrives with the first answer.
		picker.read();
		state.term = picker.current();
		showTerm();

		elements.measure.value = params.get("measure") === "share" ? "share" : "papers";
		elements.includeOther.checked = params.get("other") === "1";
		elements.genesMeasure.value = geneMeasure(params.get("genes"));
		elements.branch.value = params.get("branch") === "E" ? "E" : "D";
		elements.topicMeasure.value = params.get("tmeasure") === "papers" ? "papers" : "share";
		elements.trialsBy.value = TRIAL_SPLITS[params.get("tby")] ? params.get("tby") : "phase";
		elements.trialsMeasure.value = params.get("trials") === "share" ? "share" : "trials";
		elements.treatmentsBranch.value = params.get("tbranch") === "E" ? "E" : "D";
		elements.treatmentsMeasure.value = params.get("treatments") === "trials" ? "trials" : "share";
		elements.countriesMeasure.value = params.get("countries") === "trials" ? "trials" : "share";
		elements.resultsMeasure.value = params.get("results") === "trials" ? "trials" : "share";
		chooseOption(elements.trialListPhase, params.get("phase"));
		chooseOption(elements.trialListStatus, params.get("status"));
		elements.fundersBy.value = params.get("funders") === "country" ? "country" : "agency";
		elements.fundingMeasure.value = params.get("fmeasure") === "papers" ? "papers" : "share";
		elements.dollarsBy.value = DOLLAR_SPLITS[params.get("dby")] ? params.get("dby") : "";
		elements.dollarsMeasure.value = params.get("dmeasure") === "share" ? "share" : "dollars";
		elements.placesBy.value = PLACES[params.get("places")] ? params.get("places") : "organization";
		elements.investigatorsMeasure.value = params.get("imeasure") === "new" ? "new" : "all";
		elements.includeNarrower.checked = params.get("narrower") !== "0";
		elements.majorOnly.checked = params.get("major") === "1";
		elements.startYear.value = params.get("from") || "";
		elements.endYear.value = params.get("to") || "";
		updateFilters();

		startTab = TABS[params.get("tab")] ? params.get("tab") : Object.keys(TABS).find(function (id) {
			return TABS[id].params.some(function (name) { return params.has(name); });
		}) || "timeline";
	}

	function writeAddress() {
		var params = new URLSearchParams();
		var chosen = options();

		picker.write(params);
		params.set("tab", tabs.current() || startTab);

		if (chosen.measure !== "papers") {
			params.set("measure", chosen.measure);
		}

		if (chosen.includeOther) {
			params.set("other", "1");
		}

		if (chosen.genesMeasure !== "share") {
			params.set("genes", chosen.genesMeasure);
		}

		if (chosen.branch !== "D") {
			params.set("branch", chosen.branch);
		}

		if (chosen.topicMeasure !== "share") {
			params.set("tmeasure", chosen.topicMeasure);
		}

		if (chosen.trialsBy !== "phase") {
			params.set("tby", chosen.trialsBy);
		}

		if (chosen.trialsMeasure !== "trials") {
			params.set("trials", chosen.trialsMeasure);
		}

		if (chosen.treatmentsBranch !== "D") {
			params.set("tbranch", chosen.treatmentsBranch);
		}

		if (chosen.treatmentsMeasure !== "share") {
			params.set("treatments", chosen.treatmentsMeasure);
		}

		if (chosen.countriesMeasure !== "share") {
			params.set("countries", chosen.countriesMeasure);
		}

		if (chosen.resultsMeasure !== "share") {
			params.set("results", chosen.resultsMeasure);
		}

		if (chosen.trialPhase) {
			params.set("phase", chosen.trialPhase);
		}

		if (chosen.trialStatus) {
			params.set("status", chosen.trialStatus);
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

		if (chosen.placesBy !== "organization") {
			params.set("places", chosen.placesBy);
		}

		if (chosen.investigatorsMeasure !== "all") {
			params.set("imeasure", chosen.investigatorsMeasure);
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

		nav.writeAddress(params);

		// The navigation links carry the term to the other pages.
		nav.render(elements.nav, "profile");
	}

	addressTerms.check(elements.message, start);
})();
