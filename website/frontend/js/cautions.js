/*
 * Warnings about problems in the sources themselves, such as years when
 * PubMed or ClinicalTrials.gov recorded less, so that every page words them
 * the same way. Each one shows only when the years or numbers on screen run
 * into the problem.
 *
 *   var found = cautions.find([cautions.indexing(years), ...])
 *                              the ones that apply, most serious first
 *   cautions.marks(found)      the years to mark on the chart: [{year, label}, ...]
 *   cautions.show(section, found, notes)
 *                              puts them in boxes above the chart; those past
 *                              MAX_BOXES go near the top of notes instead
 *
 * Each caution takes the years shown, oldest first, and is null when it
 * does not apply:
 *
 *   cautions.abstracts(years)      few abstracts before 1975, for genes
 *   cautions.covid(years)          COVID-19 papers, for shares of all papers
 *   cautions.dollars(years)        dollars not adjusted for inflation
 *   cautions.funders()             funders other than NIH are missing
 *   cautions.genes(name)           a computer found the genes
 *   cautions.indexing(years)       computers took over MeSH indexing
 *   cautions.phases(years)         no trial phases before the early 1990s
 *   cautions.trials(years, kind)   few trials registered before 2005; kind is
 *                                  "count", "share", or "total" (not by year)
 */

var cautions = (function () {
	var MAX_BOXES = 2;
	var ABSTRACTS_FROM = 1975;
	var PHASES_FROM = 1992; // the first year with a phase III trial
	var PHASES_SETTLED = 1993;
	var REGISTRY_FROM = 2005;
	var COVID_YEARS = [2020, 2022];
	var INDEXING_FROM = 2022;
	var INFLATION_YEARS = 10;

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

	function genes(name) {
		return {
			text: "A computer found these genes, and it is sometimes wrong. PubTator3, from the National Center for Biotechnology Information, reads each paper's title and abstract, " +
				"and a paper counts for a gene when it ties the gene to " + name + " in any way: as a cause, a marker, or a drug's target, for example.",
		};
	}

	function indexing(years) {
		return last(years) >= INDEXING_FROM ? {
			text: "Computers have assigned most topics since 2022, with a new program in 2024. A sudden jump or drop in those years may not be real.",
			mark: {year: INDEXING_FROM, label: "Automated Indexing"},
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

	function show(section, found, notes) {
		var left = [];

		found.forEach(function (caution) {
			if (section.warnings() < MAX_BOXES) {
				section.warn(caution.text);
			} else {
				left.push(caution.text);
			}
		});

		// The first note is always in view, so it stays first.
		notes.splice.apply(notes, [1, 0].concat(left));
	}

	return {
		abstracts: abstracts,
		covid: covid,
		dollars: dollars,
		find: find,
		funders: funders,
		genes: genes,
		indexing: indexing,
		marks: marks,
		phases: phases,
		show: show,
		trials: trials,
	};
})();
