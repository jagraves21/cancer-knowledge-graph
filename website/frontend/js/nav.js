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
 *   nav.treeHref({ui: "D008175", at})    the Tree page at every place of a term, or at
 *                                        one of them (at)
 *   nav.termLinks(term, {at, except})    links to a term on every page about one term, and
 *                                        on two tabs of Landscape, Cancer Map ("map") and
 *                                        Ranks ("ranks"), but for the ids listed in except
 *   nav.termMenu(term, {at, except, text})  the same links in a menu, for a row of a table,
 *                                        a page's heading, or a chosen term; its button
 *                                        reads text, or "Open In"
 *
 * A link to a term keeps the others: it marks the term if it is a chosen
 * one, and otherwise puts it in place of the marked one.
 *
 * Every list of links has the same pages, so leave out only the page that
 * already shows the term, and those that cannot show it.
 */

var nav = (function () {
	var PAGES = [
		{id: "trends", title: "Trends", href: "trends.html", description: "Compare Terms Over Time"},
		{id: "breakdown", title: "Breakdown", href: "breakdown.html", description: "Which Subterms Drive a Term's Trend"},
		{id: "profile", title: "Profile", href: "profile.html", description: "What Kind of Research a Term Has"},
		{id: "landscape", title: "Landscape", href: "landscape.html", description: "Where Cancer Research Is Moving"},
		{id: "tree", title: "Tree", href: "tree.html", description: "Where Terms Sit in the MeSH Tree"},
	];

	// Tabs of Landscape that show the place of one term, for the links beside a term.
	var VIEWS = [
		{id: "map", title: "Cancer Map", tab: "map", description: "Where a Term Sits on the Cancer Map"},
		{id: "ranks", title: "Ranks", tab: "ranks", description: "How a Term's Subterms Rank by Decade"},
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

	// The chosen terms for a link to one term.
	function setTerm(params, ui) {
		var now = chosen();
		var terms = now.terms.indexOf(ui) !== -1 ? now.terms : now.terms.map(function (item) {
			return item === now.shown ? ui : item;
		});

		setChosen(params, terms.length ? terms : [ui], ui);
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

	// The Tree page, opened at every place of a term (ui), or at one of them (at).
	function treeHref(where) {
		var params = new URLSearchParams();
		setTerm(params, where.ui);

		if (where.at) {
			params.set("at", where.at);
		}

		return "tree.html?" + params.toString();
	}

	// A tab of Landscape with a term chosen, and on the map one of its places (at).
	// From Landscape itself, the options already set there are kept.
	function viewHref(view, ui, at) {
		var here = /(^|\/)landscape\.html$/.test(window.location.pathname);
		var params = new URLSearchParams(here ? window.location.search : "");
		params.set("tab", view.tab);
		setTerm(params, ui);
		params.delete("map");

		if (at && view.id === "map") {
			params.set("map", at);
		}

		return "landscape.html?" + params.toString();
	}

	// Links to a term on every page and view that shows one term. The Tree link opens
	// at options.at when given, else at every place the term sits, and the
	// Cancer Map link at options.at or the term's first place.
	function termLinks(term, options) {
		options = options || {};
		// Landscape as a whole needs no term.
		var except = ["landscape"].concat(options.except || []);

		return PAGES.slice(0, -1).concat(VIEWS, PAGES.slice(-1))
			.filter(function (page) { return except.indexOf(page.id) === -1; })
			.map(function (page) {
				var link = document.createElement("a");

				if (page.id === "tree") {
					link.href = treeHref({ui: term.ui, at: options.at});
				} else if (page.tab) {
					link.href = viewHref(page, term.ui, options.at);
				} else {
					var params = new URLSearchParams();
					setTerm(params, term.ui);
					link.href = page.href + "?" + params.toString();
				}

				link.textContent = page.title;
				link.title = page.description + ": " + term.name;
				return link;
			});
	}

	function termMenu(term, options) {
		return layout.menuButton((options && options.text) || "Open In", "Open " + term.name + " on another page", function () {
			return termLinks(term, options);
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
		termLinks: termLinks,
		termMenu: termMenu,
	};
})();
