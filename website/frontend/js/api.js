/*
 * Calls to the CKG API. Each function returns a Promise of the parsed JSON.
 * A request that fails throws an Error with status, the HTTP status (0 when
 * the server did not answer), and detail, the server's own words.
 *
 * The API's address comes from config.js (window.CKG_CONFIG.apiBase); it
 * defaults to /api/v1 on the server that served the page.
 */

var api = (function () {
	var DEFAULT_BASE = "/api/v1";
	var config = window.CKG_CONFIG || {};
	var BASE = (config.apiBase || DEFAULT_BASE).replace(/\/+$/, "");

	// The API's documentation page, on the server the API runs on.
	var DOCS_URL = new URL("/docs", new URL(BASE, window.location.href)).href;
	var locations = {}; // term -> promise of its places in the tree

	async function get(path, params) {
		var url = BASE + path;

		if (params) {
			url += "?" + params.toString();
		}

		try {
			var response = await fetch(url);
		} catch (error) {
			throw failure(0, error.message);
		}

		var body = await response.json().catch(function () {
			return {};
		});

		if (!response.ok) {
			var detail = typeof body.detail === "string" ? body.detail : response.statusText;
			throw failure(response.status, detail + " (HTTP " + response.status + ")");
		}

		return body;
	}

	function failure(status, detail) {
		var error = new Error(detail);
		error.status = status;
		error.detail = detail;

		return error;
	}

	// GET /api/v1/status: which stores are up.
	function getStatus() {
		return get("/status");
	}

	// GET /api/v1/pubmed/terms: cancer terms whose name contains text.
	function searchTerms(text, limit) {
		var params = new URLSearchParams();
		params.set("q", text);
		params.set("limit", String(limit || 20));

		return get("/pubmed/terms", params);
	}

	// GET /api/v1/pubmed/publications-per-year: one series per term UI.
	function publicationsPerYear(uis, options) {
		var params = new URLSearchParams();

		uis.forEach(function (ui) {
			params.append("term", ui);
		});

		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/pubmed/publications-per-year", params);
	}

	// GET /api/v1/pubmed/papers-per-year: all, indexed, and cancer papers per year,
	// counting major topics only when majorOnly is true.
	function papersPerYear(majorOnly) {
		var params = new URLSearchParams();
		params.set("major_only", majorOnly ? "true" : "false");

		return get("/pubmed/papers-per-year", params);
	}

	// GET /api/v1/pubmed/subterm-counts: a term's papers per year, by subterm.
	function subtermCounts(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		if (options.limit) {
			params.set("limit", String(options.limit));
		}

		return get("/pubmed/subterm-counts", params);
	}

	// GET /api/v1/pubmed/publication-types-per-year: a term's papers per year, by kind of research.
	function publicationTypesPerYear(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/pubmed/publication-types-per-year", params);
	}

	// GET /api/v1/pubmed/term-growth: every cancer term's growth between two periods.
	function termGrowth(options) {
		var params = new URLSearchParams();
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.earlier) {
			params.set("earlier", options.earlier[0] + "-" + options.earlier[1]);
		}

		if (options.recent) {
			params.set("recent", options.recent[0] + "-" + options.recent[1]);
		}

		if (options.minPapers) {
			params.set("min_papers", String(options.minPapers));
		}

		return get("/pubmed/term-growth", params);
	}

	// GET /api/v1/reporter/cancer-term-dollars: every cancer term's NIH dollars and papers over a span of years.
	function cancerTermDollars(options) {
		var params = new URLSearchParams();
		params.set("include_centers", options.includeCenters ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.years) {
			params.set("start_year", String(options.years[0]));
			params.set("end_year", String(options.years[1]));
		}

		return get("/reporter/cancer-term-dollars", params);
	}

	// GET /api/v1/clinicaltrials/cancer-term-trials: every cancer term's papers and trials over a span of years.
	function cancerTermTrials(options) {
		var params = new URLSearchParams();

		if (options.years) {
			params.set("start_year", String(options.years[0]));
			params.set("end_year", String(options.years[1]));
		}

		if (options.minPapers) {
			params.set("min_papers", String(options.minPapers));
		}

		return get("/clinicaltrials/cancer-term-trials", params);
	}

	// GET /api/v1/pubmed/co-topics: the drugs (branch D) or techniques (E) studied with a term.
	function coTopics(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("branch", options.branch === "E" ? "E" : "D");
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		if (options.limit) {
			params.set("limit", String(options.limit));
		}

		return get("/pubmed/co-topics", params);
	}

	// GET /api/v1/pubmed/funding: a term's papers with grants, and its funders, per year.
	function funding(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("by", options.by === "country" ? "country" : "agency");
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/pubmed/funding", params);
	}

	// GET /api/v1/reporter/dollars-per-year: NIH's dollars per fiscal year, in all and by institute.
	function dollarsPerYear(options) {
		var params = new URLSearchParams();
		options = options || {};

		if (options.limit) {
			params.set("limit", String(options.limit));
		}

		return get("/reporter/dollars-per-year", params);
	}

	// GET /api/v1/reporter/term-dollars: NIH's dollars for a term per fiscal year, through papers.
	function termDollars(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/reporter/term-dollars", params);
	}

	// GET /api/v1/reporter/term-dollars-by: a term's NIH dollars per fiscal year, split by institute, kind, activity, or award.
	function termDollarsBy(ui, by, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("by", by);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/reporter/term-dollars-by", params);
	}

	// GET /api/v1/reporter/term-recipients: who and where a term's NIH dollars went: organizations, states, countries, or investigators.
	function termRecipients(ui, by, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("by", by);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		if (options.limit) {
			params.set("limit", String(options.limit));
		}

		return get("/reporter/term-recipients", params);
	}

	// GET /api/v1/reporter/term-investigators: the principal investigators on a term's NIH awards per fiscal year.
	function termInvestigators(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/reporter/term-investigators", params);
	}

	// GET /api/v1/reporter/cancer-categories: NIH's dollars in its own cancer categories.
	function cancerCategories(options) {
		var params = new URLSearchParams();
		options = options || {};

		if (options.years) {
			params.set("start_year", String(options.years[0]));
			params.set("end_year", String(options.years[1]));
		}

		return get("/reporter/cancer-categories", params);
	}

	// GET /api/v1/reporter/term-papers: a page of a term's papers that NIH projects list, with those projects.
	function termPapers(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");
		params.set("limit", String(options.limit));
		params.set("offset", String(options.offset || 0));

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/reporter/term-papers", params);
	}

	// GET /api/v1/reporter/projects/{core_project_num}: one NIH project, with a page of its papers.
	function project(number, options) {
		var params = new URLSearchParams();
		options = options || {};
		params.set("limit", String(options.limit || 25));
		params.set("offset", String(options.offset || 0));

		return get("/reporter/projects/" + encodeURIComponent(number), params);
	}

	// GET /api/v1/reporter/projects/{core_project_num}/trials: a page of one NIH project's clinical trials.
	function projectTrials(number, options) {
		var params = new URLSearchParams();
		options = options || {};
		params.set("limit", String(options.limit || 25));
		params.set("offset", String(options.offset || 0));

		return get("/reporter/projects/" + encodeURIComponent(number) + "/trials", params);
	}

	// GET /api/v1/clinicaltrials/trials-per-year: trials started per year, one series per
	// term UI, and all cancer trials over the same years.
	function trialsPerYear(uis, options) {
		var params = new URLSearchParams();

		uis.forEach(function (ui) {
			params.append("term", ui);
		});

		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/clinicaltrials/trials-per-year", params);
	}

	// GET /api/v1/clinicaltrials/term-trials-by: a term's trials started per year, split
	// by phase, status, or sponsor.
	function termTrialsBy(ui, by, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("by", by);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/clinicaltrials/term-trials-by", params);
	}

	// GET /api/v1/clinicaltrials/term-treatments: the drugs or techniques tested in the most of
	// a term's trials, per year.
	function termTreatments(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("branch", options.branch);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		if (options.limit) {
			params.set("limit", String(options.limit));
		}

		return get("/clinicaltrials/term-treatments", params);
	}

	// GET /api/v1/clinicaltrials/term-countries: the countries with a site in the most of a
	// term's trials, per year.
	function termCountries(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/clinicaltrials/term-countries", params);
	}

	// GET /api/v1/clinicaltrials/term-results: a term's finished trials per year, by whether
	// their results were reported.
	function termResults(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/clinicaltrials/term-results", params);
	}

	// GET /api/v1/genes/term-genes: the genes in the most of a term's papers, per year.
	function termGenes(ui, options) {
		var params = geneParams(ui, options);
		params.set("limit", String(options.limit));

		return get("/genes/term-genes", params);
	}

	// GET /api/v1/genes/gene-papers: a page of the papers that tie a gene to a term, newest first.
	function genePapers(ui, gene, options) {
		var params = geneParams(ui, options);
		params.set("gene", gene);
		params.set("limit", String(options.limit));
		params.set("offset", String(options.offset));

		return get("/genes/gene-papers", params);
	}

	// GET /api/v1/genes/gene-dollars: NIH's dollars per fiscal year for each of some genes in a term.
	function geneDollars(ui, genes, options) {
		var params = geneParams(ui, options);
		genes.forEach(function (gene) { params.append("gene", gene); });

		return get("/genes/gene-dollars", params);
	}

	function geneParams(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");
		params.set("major_only", options.majorOnly ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return params;
	}

	// GET /api/v1/drugs/term-drugs: a page of the drugs approved for a term, latest first.
	function termDrugs(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		params.set("limit", String(options.limit));
		params.set("offset", String(options.offset));

		return get("/drugs/term-drugs", params);
	}

	// GET /api/v1/drugs/approvals-per-year: the drugs approved for a term, by the year each was first approved.
	function approvalsPerYear(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/drugs/approvals-per-year", params);
	}

	// GET /api/v1/drugs/term-targets: the drugs approved for a term that act on a human gene, with those genes.
	function termTargets(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		return get("/drugs/term-targets", params);
	}

	// GET /api/v1/clinicaltrials/term-trials: a page of a term's trials, latest start first.
	function termTrials(ui, options) {
		var params = new URLSearchParams();
		params.set("term", ui);
		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		if (options.phase) {
			params.set("phase", options.phase);
		}

		if (options.status) {
			params.set("status", options.status);
		}

		params.set("limit", String(options.limit || 25));
		params.set("offset", String(options.offset || 0));

		return get("/clinicaltrials/term-trials", params);
	}

	// GET /api/v1/clinicaltrials/trials/{nct_id}: one trial, with a page of its papers.
	function trial(nctId, options) {
		var params = new URLSearchParams();
		options = options || {};
		params.set("limit", String(options.limit || 25));
		params.set("offset", String(options.offset || 0));

		return get("/clinicaltrials/trials/" + encodeURIComponent(nctId), params);
	}

	// GET /api/v1/pubmed/tree/children: what sits directly under a tree number.
	function treeChildren(parent) {
		var params = new URLSearchParams();
		params.set("parent", parent);

		return get("/pubmed/tree/children", params);
	}

	// GET /api/v1/pubmed/tree/branch: the levels under a tree number that fit in a number of places.
	function treeBranch(root, limit) {
		var params = new URLSearchParams();
		params.set("root", root);
		params.set("limit", String(limit));

		return get("/pubmed/tree/branch", params);
	}

	// GET /api/v1/pubmed/tree/locations: every place a term sits in the tree.
	// Kept, since a page asks more than once: to check a term, name it, and place it.
	function treeLocations(ui) {
		if (!locations[ui]) {
			var params = new URLSearchParams();
			params.set("term", ui);

			locations[ui] = get("/pubmed/tree/locations", params).catch(function (error) {
				delete locations[ui];
				throw error;
			});
		}

		return locations[ui];
	}

	// GET /api/v1/pubmed/terms-added: the year each cancer term was added to MeSH.
	function termsAdded() {
		return get("/pubmed/terms-added");
	}

	return {
		docsUrl: DOCS_URL,
		termsAdded: termsAdded,
		treeBranch: treeBranch,
		treeChildren: treeChildren,
		treeLocations: treeLocations,
		funding: funding,
		dollarsPerYear: dollarsPerYear,
		cancerCategories: cancerCategories,
		termDollars: termDollars,
		termDollarsBy: termDollarsBy,
		termPapers: termPapers,
		termRecipients: termRecipients,
		termInvestigators: termInvestigators,
		project: project,
		projectTrials: projectTrials,
		termTrialsBy: termTrialsBy,
		termCountries: termCountries,
		approvalsPerYear: approvalsPerYear,
		termDrugs: termDrugs,
		termTargets: termTargets,
		termGenes: termGenes,
		geneDollars: geneDollars,
		genePapers: genePapers,
		termResults: termResults,
		termTreatments: termTreatments,
		termTrials: termTrials,
		trial: trial,
		trialsPerYear: trialsPerYear,
		coTopics: coTopics,
		termGrowth: termGrowth,
		cancerTermDollars: cancerTermDollars,
		cancerTermTrials: cancerTermTrials,
		publicationTypesPerYear: publicationTypesPerYear,
		subtermCounts: subtermCounts,
		papersPerYear: papersPerYear,
		getStatus: getStatus,
		searchTerms: searchTerms,
		publicationsPerYear: publicationsPerYear,
	};
})();
