/*
 * Checks the terms of the address bar (term=... and temp=...) before a page uses them.
 *
 *   addressTerms.check(message, start, {anyTerm})
 *
 * An address can be typed or be an old link, so a term in it may not be a
 * cancer term (Shock), or not be a MeSH term at all. Those are taken out of
 * the address, message (the page's message element) gets a note above it that
 * says why, and then start() runs with the terms that are left.
 *
 *   anyTerm   true when the page can show terms that are not cancer terms
 *
 * With no terms start() runs at once. When the server cannot say, a term is
 * left in, and the page's own request reports the problem. The notes go away
 * once other terms are chosen.
 */

var addressTerms = (function () {
	var CANCER_TREE = "C04";
	var LONGEST = 40; // characters of a mistyped term to repeat in a note

	function chosen() {
		var params = new URLSearchParams(window.location.search);
		return params.getAll("term").concat(params.getAll("temp"));
	}

	// The terms the page shows, which are in the address only after it has written them there.
	function shownTerms() {
		return chosen().join(" ") || nav.topTerm.ui;
	}

	function inCancerTree(body) {
		return body.locations.some(function (place) { return place.tree_number.split(".")[0] === CANCER_TREE; });
	}

	// Whether any term above this one, in any branch, is a cancer term. Breakdown and
	// Ranks list everything under a term, so they can lead to a subterm that is only
	// in another branch, and its link has to keep working.
	async function underCancerTerm(body) {
		var above = new Set(body.locations.flatMap(function (place) {
			return place.ancestors.map(function (ancestor) { return ancestor.ui; });
		}));
		var bodies = await Promise.all(Array.from(above).map(api.treeLocations));

		return bodies.some(inCancerTree);
	}

	// What is wrong with a term, as a message for panel.show, or null.
	async function problem(ui, anyTerm) {
		if (!/^D\d+$/.test(ui)) {
			return unknown(ui);
		}

		try {
			var body = await api.treeLocations(ui);
			var fits = anyTerm || inCancerTree(body) || await underCancerTerm(body);
		} catch (error) {
			return error.status === 404 ? unknown(ui) : null;
		}

		if (fits) {
			return null;
		}

		return {
			kind: "warning",
			title: body.name + " Is Not a Cancer Term",
			text: "This page only covers terms under Neoplasms in MeSH.",
			action: {label: "Show It in the Tree", run: function () { window.location.href = nav.treeHref(ui); }},
		};
	}

	function unknown(ui) {
		var name = ui.length > LONGEST ? ui.slice(0, LONGEST) + "…" : ui;

		return {
			kind: "warning",
			title: "“" + name + "” Is Not a MeSH Term",
			text: "The link may be mistyped, or the term may no longer be in use.",
		};
	}

	async function check(message, start, options) {
		var given = chosen();
		var terms = given.filter(function (ui, index) { return ui && given.indexOf(ui) === index; });

		if (!terms.length) {
			start();
			return;
		}

		var problems = await Promise.all(terms.map(function (ui) { return problem(ui, options && options.anyTerm); }));
		var kept = [];
		var found = [];

		terms.forEach(function (ui, index) {
			if (!problems[index]) {
				kept.push(ui);
			} else {
				found.push(problems[index]);
			}
		});

		if (found.length) {
			var params = new URLSearchParams(window.location.search);

			["term", "temp"].forEach(function (name) {
				var good = params.getAll(name).filter(function (ui) { return kept.indexOf(ui) !== -1; });

				params.delete(name);
				good.forEach(function (ui) { params.append(name, ui); });
			});

			var query = params.toString();
			history.replaceState(null, "", window.location.pathname + (query ? "?" + query : "") + window.location.hash);

			if (!kept.length) {
				found[found.length - 1].text += " " + nav.topTerm.name + " is shown instead.";
			}
		}

		start();

		if (found.length) {
			showNotes(message, found);
		}
	}

	// The notes, in elements of their own: the page clears and reuses its message.
	function showNotes(message, found) {
		var boxes = found.map(function (note) {
			var box = document.createElement("div");
			box.className = "page-message";
			message.before(box);
			panel.show(box, note);
			return box;
		});
		var before = shownTerms();

		nav.onRender(function () {
			if (shownTerms() !== before) {
				boxes.forEach(function (box) { box.remove(); });
			}
		});
	}

	return {
		check: check,
	};
})();
