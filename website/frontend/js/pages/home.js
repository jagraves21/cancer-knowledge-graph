/*
 * The home page: what the site is about, and examples that open the other
 * pages.
 *
 * The Trends page used to be here, so an old link to it (/?term=D008175...)
 * is sent on to trends.html.
 */

(function () {
	if (new URLSearchParams(window.location.search).has("term")) {
		window.location.replace("trends.html" + window.location.search);
		return;
	}

	document.getElementById("api-docs").href = api.docsUrl;
	nav.render(document.getElementById("site-nav"), "home");
	util.checkStores(document.getElementById("message"));
})();
