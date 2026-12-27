/*
 * Warnings about problems in the sources themselves, such as years when
 * PubMed or ClinicalTrials.gov recorded less, so that every page words them
 * the same way. Each one shows only when the years or numbers on screen run
 * into the problem.
 *
 *   var found = cautions.find([cautions.indexing(years), ...])
 *                              the ones that apply, most serious first
 *   cautions.marks(found)      the years to mark on the chart: [{year, label}, ...]
 *   panel.notes(element, notes, found)
 *                              lists them under the chart, in Data Warnings
 *
 *   cautions.loadTerms(redraw) gets the years terms were added to MeSH, then draws
 *                              the page again; until then no term counts as new
 *   cautions.yearAdded(ui, from)
 *                              the year a term was added, or null when that was
 *                              before the year from
 *
 * Each caution takes the years shown, oldest first, and is null when it
 * does not apply:
 *
 *   cautions.abstracts(years)      few abstracts before 1975, for genes
 *   cautions.added(terms, years, options)
 *                                  the terms ({ui, name}, the ones to name first)
 *                                  added to MeSH after the years start; options are
 *                                  {narrower, share}: whether narrower terms count,
 *                                  and whether the chart shows parts of the term
 *   cautions.approvals(name)       approval years are for any disease, and what a drug
 *                                  acts on is not always why it works
 *   cautions.covid(years)          COVID-19 papers, for shares of all papers
 *   cautions.dollars(years)        dollars not adjusted for inflation
 *   cautions.funders()             funders other than NIH are missing
 *   cautions.geneDollars(name)     genes' dollars do not add up to the term's
 *   cautions.genes(name)           natural language processing found the genes
 *   cautions.indexing(years)       natural language processing took over MeSH indexing
 *   cautions.newestDollars(years, from)
 *                                  dollars whose papers are still being written, from the
 *                                  fiscal year from on
 *   cautions.phases(years)         no trial phases before the early 1990s
 *   cautions.trials(years, kind)   few trials registered before 2005; kind is
 *                                  "count", "share", or "total" (not by year)
 */

var cautions = (function () {
	var ABSTRACTS_FROM = 1975;
	var PHASES_FROM = 1992; // the first year with a phase III trial
	var PHASES_SETTLED = 1993;
	var REGISTRY_FROM = 2005;
	var COVID_YEARS = [2020, 2022];
	var INDEXING_FROM = 2022;
	var INFLATION_YEARS = 10;
	var FIRST_TERMS = 1966; // most of the first terms have this year, whatever they replaced
	var MAX_NAMES = 3;

	var termYears = {}; // by UI: {year, oldest_narrower}

	var TRIAL_EFFECTS = {
		count: "early growth is partly better record keeping.",
		share: "early shares are of only the trials that were.",
		total: "these years show fewer trials than there were.",
	};

	function first(years) {
		return years[0];
	}

	function last(years) {
		return years[years.length - 1];
	}

	function abstracts(years) {
		return first(years) < ABSTRACTS_FROM ? {
			text: "Few papers before 1975 have abstracts, so their genes are mostly missing.",
			mark: {year: ABSTRACTS_FROM, label: "Abstracts Begin"},
		} : null;
	}

	async function loadTerms(redraw) {
		try {
			var body = await api.termsAdded();
		} catch (error) {
			return; // The charts still work; new terms are just not pointed out.
		}

		body.terms.forEach(function (term) { termYears[term.ui] = term; });
		redraw();
	}

	function yearAdded(ui, from) {
		var known = termYears[ui];

		return known && known.year > FIRST_TERMS && known.year > from ? known.year : null;
	}

	function added(terms, years, options) {
		var found = terms.filter(function (term) { return yearAdded(term.ui, first(years)); });

		if (!found.length) {
			return null;
		}

		if (found.length > 1) {
			return {text: listTerms(found) + " were added to MeSH after these years start. Many earlier papers are under other terms, so any rise is partly new labeling."};
		}

		var known = termYears[found[0].ui];
		var older = options.narrower && known.oldest_narrower !== null && known.oldest_narrower < known.year;
		var effect = older
			? "Earlier years count papers on its older, narrower terms, but may be missing others."
			: "Many earlier papers are under broader terms, so " + (options.share ? "early years are missing them." : "its rise is partly new labeling.");

		return {
			text: found[0].name + " was added to MeSH in " + known.year + ". " + effect,
			mark: {year: known.year, label: "Term Added"},
		};
	}

	// "A (2014), B (2019), and 4 others".
	function listTerms(terms) {
		var names = terms.slice(0, MAX_NAMES).map(function (term) {
			return term.name + " (" + termYears[term.ui].year + ")";
		});
		var left = terms.length - names.length;

		if (left) {
			names.push(left + (left === 1 ? " other" : " others"));
		}

		return names.length === 2 ? names.join(" and ") : names.slice(0, -1).join(", ") + ", and " + names[names.length - 1];
	}

	function approvals(name) {
		return {
			text: "A drug is marked in the year it was first approved for any disease, which can be years before its approval for " + name + ". " +
				"It is marked on every gene it acts on, even one that is not why it works. Imatinib, for example, is marked on KIT as well as ABL1, but ABL1 is what matters in chronic myeloid leukemia.",
		};
	}

	function covid(years) {
		return first(years) <= COVID_YEARS[1] && last(years) >= COVID_YEARS[0] ? {
			text: "COVID-19 papers made PubMed much larger from 2020 to 2022, so other topics' shares dip.",
			mark: {year: COVID_YEARS[0], label: "COVID-19"},
		} : null;
	}

	function dollars(years) {
		return last(years) - first(years) >= INFLATION_YEARS ? {
			text: "These dollars are not adjusted for inflation, so part of any rise is rising prices.",
		} : null;
	}

	function funders() {
		return {text: "Other funders look smaller here than they are. PubMed has recorded NIH grants for decades, but most others only when a journal reports them."};
	}

	function geneDollars(name) {
		return {
			text: "Do not add up the genes' dollars or compare them with the NIH Dollars chart for " + name + ". That chart shares a project's dollars among all of its papers, " +
				"while a gene gets dollars only from the four years up to each paper. Projects without a paper in those years are left out.",
		};
	}

	function genes(name) {
		return {
			text: "These genes were found with natural language processing, which is sometimes wrong. PubTator3, from the National Center for Biotechnology Information, reads each paper's title and abstract, " +
				"and a paper counts for a gene when it ties the gene to " + name + " in any way: as a cause, a marker, or a drug's target, for example.",
		};
	}

	function indexing(years) {
		return last(years) >= INDEXING_FROM ? {
			text: "The way papers get their MeSH terms has changed twice. In 2022, natural language processing took over most of the work from people, and in 2024, a new program replaced the first one. " +
				"A sudden jump or drop around either year may come from those changes, not from the research.",
			mark: {year: INDEXING_FROM, label: "Automated Indexing"},
		} : null;
	}

	function newestDollars(years, from) {
		return from && last(years) >= from ? {
			text: "Dollars from FY" + from + " on look low, because many of the papers they paid for are not out yet.",
		} : null;
	}

	function phases(years) {
		return first(years) < PHASES_SETTLED ? {
			text: "PubMed did not record trial phases before the early 1990s. Earlier trials are in other groups.",
			mark: {year: PHASES_FROM, label: "Trial Phases Begin"},
		} : null;
	}

	function trials(years, kind) {
		return first(years) < REGISTRY_FROM ? {
			text: "Many trials that started before 2005 were never registered, so " + TRIAL_EFFECTS[kind],
		} : null;
	}

	function find(list) {
		return list.filter(function (caution) { return caution; });
	}

	function marks(found) {
		return found
			.filter(function (caution) { return caution.mark; })
			.map(function (caution) { return caution.mark; });
	}

	return {
		abstracts: abstracts,
		added: added,
		approvals: approvals,
		covid: covid,
		dollars: dollars,
		find: find,
		funders: funders,
		geneDollars: geneDollars,
		genes: genes,
		indexing: indexing,
		loadTerms: loadTerms,
		marks: marks,
		newestDollars: newestDollars,
		phases: phases,
		trials: trials,
		yearAdded: yearAdded,
	};
})();
