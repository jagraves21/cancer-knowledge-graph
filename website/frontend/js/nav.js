/*
 * The site navigation: one link per page, with the current page marked.
 *
 *   nav.render(container, currentId)
 *
 * Links carry the chosen terms to the next page, so they stay chosen when
 * you switch pages. Call nav.render again after the terms change, to update
 * the links. nav.onRender(fn) calls fn after each time.
 *
 * The address bar holds the chosen terms: term=... for each, up to
 * nav.maxTerms, and show=... for the marked one, which is the term that a
 * page about one term shows. Without show it is the last term. A page with
 * no terms starts with nav.topTerm, Neoplasms.
 *
 *   nav.chosen()                         {terms: ["D008175", ...], shown: "D008175"} from the
 *                                        address bar; shown is null without terms
 *   nav.setChosen(params, terms, shown)  puts them in a URLSearchParams
 *
 * A page is listed here only once it exists, so no link leads to an
 * empty page.
 *
 *   nav.treeHref(ui)                     the Tree page at every place of a term
 *   nav.termMenu(term, at)               an Open In menu for a place (at) in the tree: links to
 *                                        the term on every page about one term, and on two
 *                                        tabs of Landscape, Cancer Map and Ranks
 *
 * A link to a term keeps the others: it adds the term, as a search does,
 * and marks it. Only the Tree page has such links, since it lists every
 * term. Elsewhere the navigation bar takes the marked term along.
 */

var nav = (function () {
	var PAGES = [
		{id: "trends", title: "Trends", href: "trends.html", description: "Compare Terms Over Time"},
		{id: "breakdown", title: "Breakdown", href: "breakdown.html", description: "Which Subterms Drive a Term's Trend"},
		{id: "profile", title: "Profile", href: "profile.html", description: "What Kind of Research a Term Has"},
		{id: "landscape", title: "Landscape", href: "landscape.html", description: "Where Cancer Research Is Moving"},
		{id: "tree", title: "Tree", href: "tree.html", description: "Where Terms Sit in the MeSH Tree"},
	];

	// Tabs of Landscape that show the place of one term, for the Open In menus.
	var VIEWS = [
		{id: "map", title: "Cancer Map", href: "landscape.html", tab: "map", description: "Where a Term Sits on the Cancer Map"},
		{id: "ranks", title: "Ranks", href: "landscape.html", tab: "ranks", description: "How a Term's Subterms Rank by Decade"},
	];

	// The top of the cancer tree, which a page starts with when no term is chosen.
	var TOP_TERM = {ui: "D009369", name: "Neoplasms"};

	// Trends has eight line colors (--series-1 to --series-8 in style.css).
	var MAX_TERMS = 8;

	var listeners = [];

	function onRender(fn) {
		listeners.push(fn);
	}

	// ---- The chosen terms ----

	function chosen() {
		var params = new URLSearchParams(window.location.search);
		var terms = params.getAll("term").filter(function (ui, index, all) {
			return /^D\d+$/.test(ui) && all.indexOf(ui) === index;
		}).slice(0, MAX_TERMS);
		var shown = params.get("show");

		return {terms: terms, shown: terms.indexOf(shown) !== -1 ? shown : terms[terms.length - 1] || null};
	}

	function setChosen(params, terms, shown) {
		params.delete("term");
		params.delete("show");
		terms.forEach(function (ui) { params.append("term", ui); });

		if (terms.indexOf(shown) !== -1 && shown !== terms[terms.length - 1]) {
			params.set("show", shown);
		}
	}

	// The chosen terms with one more, for a link to it. Neoplasms on its own is only
	// what a page starts with, so the term takes its place.
	function addTerm(params, ui) {
		var now = chosen();
		var terms = now.terms.filter(function (item) { return now.terms.length > 1 || item !== TOP_TERM.ui; });

		if (terms.indexOf(ui) === -1) {
			terms.push(ui);
		}

		setChosen(params, terms.slice(-MAX_TERMS), ui);
	}

	function isFull(ui) {
		var terms = chosen().terms;
		return terms.length === MAX_TERMS && terms.indexOf(ui) === -1;
	}

	// ---- Links ----

	function render(container, currentId) {
		var now = chosen();
		var list = document.createElement("ul");

		PAGES.forEach(function (page) {
			var item = document.createElement("li");
			var link = document.createElement("a");
			var params = new URLSearchParams();

			setChosen(params, now.terms, now.shown);

			link.textContent = page.title;
			link.title = page.description;
			link.href = page.href + (now.terms.length ? "?" + params.toString() : "");

			if (page.id === currentId) {
				link.setAttribute("aria-current", "page");
			}

			item.appendChild(link);
			list.appendChild(item);
		});

		list.className = "scroll-x";
		container.innerHTML = "";
		container.appendChild(list);
		layout.watchEdges(list);

		var current = list.querySelector('[aria-current="page"]');

		if (current) {
			layout.keepInView(list, current);
		}

		listeners.forEach(function (fn) { fn(); });
	}

	function treeHref(ui) {
		var params = new URLSearchParams();
		addTerm(params, ui);

		return "tree.html?" + params.toString();
	}

	// Links to a term on every page and view that shows one term. The Cancer Map
	// opens at one of the term's places (at).
	function termLinks(term, at) {
		// Landscape has a link for each view instead, and the menu is on the Tree page.
		return PAGES.filter(function (page) {
			return page.id !== "landscape" && page.id !== "tree";
		}).concat(VIEWS).map(function (page) {
			var link = document.createElement("a");
			var params = new URLSearchParams();

			if (page.tab) {
				params.set("tab", page.tab);
			}

			addTerm(params, term.ui);

			if (page.id === "map") {
				params.set("map", at);
			}

			link.href = page.href + "?" + params.toString();
			link.textContent = page.title;
			link.title = page.description + ": " + term.name;
			return link;
		});
	}

	function termMenu(term, at) {
		return layout.menuButton("Open In", "Open " + term.name + " on another page", function () {
			if (!isFull(term.ui)) {
				return termLinks(term, at);
			}

			var note = document.createElement("p");
			note.tabIndex = -1;
			note.textContent = "You have chosen " + MAX_TERMS + " terms. Remove one to add " + term.name + ".";
			return [note];
		});
	}

	return {
		pages: PAGES,
		topTerm: TOP_TERM,
		maxTerms: MAX_TERMS,
		chosen: chosen,
		setChosen: setChosen,
		render: render,
		onRender: onRender,
		treeHref: treeHref,
		termMenu: termMenu,
	};
})();
