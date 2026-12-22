/*
 * The site navigation: one link per page, with the current page marked.
 *
 *   nav.render(container, currentId)
 *
 * Links carry the chosen terms (the term=... parameters of the address
 * bar) to the next page, so a term stays chosen when you switch pages.
 * A page that shows one term uses the first. Call nav.render again after
 * the terms change, to update the links.
 *
 * A page is listed here only once it exists, so no link leads to an
 * empty page.
 *
 *   nav.treeHref({ui: "D008175"})        the Tree page at every place of a term
 *   nav.treeHref({at: "C04.588.894"})    the Tree page at one place
 *   nav.treeLink(where, text)            a "View in tree" link to treeHref
 *   nav.termLinks(term, {at, pages})     links to a term on Trends, Breakdown,
 *                                        Profile, and Tree, or only the page
 *                                        ids listed in pages
 *   nav.termMenu(term, {at, pages})      the same links in a menu, for a row of a table
 */

var nav = (function () {
	var PAGES = [
		{id: "trends", title: "Trends", href: "./", description: "Compare terms over time"},
		{id: "breakdown", title: "Breakdown", href: "breakdown.html", description: "Which subterms drive a term's trend"},
		{id: "profile", title: "Profile", href: "profile.html", description: "What kind of research a term has"},
		{id: "landscape", title: "Landscape", href: "landscape.html", description: "Where cancer research is moving"},
		{id: "tree", title: "Tree", href: "tree.html", description: "Where terms sit in the MeSH tree"},
	];

	function render(container, currentId) {
		var terms = new URLSearchParams(window.location.search).getAll("term");
		var list = document.createElement("ul");

		PAGES.forEach(function (page) {
			var item = document.createElement("li");
			var link = document.createElement("a");
			var params = new URLSearchParams();

			terms.forEach(function (ui) {
				params.append("term", ui);
			});

			link.textContent = page.title;
			link.title = page.description;
			link.href = page.href + (terms.length ? "?" + params.toString() : "");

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
	}

	// The Tree page, opened at one place (at) or at every place of a term (ui).
	function treeHref(where) {
		var params = new URLSearchParams();

		if (where.at) {
			params.set("at", where.at);
		} else {
			params.set("term", where.ui);
		}

		return "tree.html?" + params.toString();
	}

	// A small link beside a term or a breadcrumb to its place in the tree.
	function treeLink(where, text) {
		var link = document.createElement("a");
		link.className = "tree-link";
		link.href = treeHref(where);
		link.textContent = text || "View in tree";
		link.title = where.at ? "Open the tree at " + where.at : "Open the tree at every place this term sits";
		return link;
	}

	// Links to a term on the pages that show one term. The Tree link opens
	// at options.at when given, else at every place the term sits.
	function termLinks(term, options) {
		options = options || {};
		var ids = options.pages || ["trends", "breakdown", "profile", "tree"];

		return PAGES
			.filter(function (page) { return ids.indexOf(page.id) !== -1; })
			.map(function (page) {
				var link = document.createElement("a");

				if (page.id === "tree") {
					link.href = treeHref({ui: term.ui, at: options.at});
				} else {
					link.href = page.href + "?term=" + encodeURIComponent(term.ui);
				}

				link.textContent = page.title;
				link.title = page.description + ": " + term.name;
				return link;
			});
	}

	function termMenu(term, options) {
		return layout.menuButton("Open in", "Open " + term.name + " on another page", function () {
			return termLinks(term, options);
		});
	}

	return {
		pages: PAGES,
		render: render,
		treeHref: treeHref,
		treeLink: treeLink,
		termLinks: termLinks,
		termMenu: termMenu,
	};
})();
