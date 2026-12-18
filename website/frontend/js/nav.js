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

		container.innerHTML = "";
		container.appendChild(list);
	}

	return {
		pages: PAGES,
		render: render,
	};
})();
