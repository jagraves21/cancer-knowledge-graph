/*
 * The home page: what the site is about, questions about one cancer, and
 * examples that open the other pages.
 *
 * The questions are links to the chart that answers each one. Choosing a
 * cancer (term-picker.js) puts its term in every link, and in the navigation.
 * The page has one cancer at a time, so a new one takes the place of the last.
 * It starts with Neoplasms, as every page does.
 *
 * The cancer is kept in the address bar as /?cancer=D008175, so it is still
 * chosen after going back. It is not called term, because the Trends page
 * used to be here: an old link to it (/?term=D008175...) is sent on to
 * trends.html.
 */

(function () {
	var address = new URLSearchParams(window.location.search);

	if (address.has("term")) {
		window.location.replace("trends.html" + window.location.search);
		return;
	}

	var elements = {
		nav: document.getElementById("site-nav"),
		questions: document.getElementById("questions"),
		questionsTitle: document.getElementById("questions-title"),
	};

	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		marks: true,
		onChange: choose,
		onNames: update,
	});

	function start() {
		var ui = address.get("cancer");

		document.getElementById("api-docs").href = api.docsUrl;
		nav.render(elements.nav, "home");
		util.checkStores(document.getElementById("message"));
		picker.setTerms(/^D\d+$/.test(ui || "") ? [{ui: ui}] : []);
		update();
	}

	// Keeps only the cancer that was chosen last.
	function choose() {
		var term = picker.current();

		picker.setTerms([term]);
		nav.writeAddress(new URLSearchParams(term.ui === nav.topTerm.ui ? {} : {cancer: term.ui}));
		update();
	}

	function update() {
		var term = picker.current();

		elements.questionsTitle.textContent = "Questions About " + (term.name || "This Cancer");
		elements.questions.querySelectorAll("a").forEach(function (link) { setTerm(link, term.ui); });
		elements.nav.querySelectorAll("a").forEach(function (link) { setTerm(link, term.ui); });
	}

	function setTerm(link, ui) {
		var url = new URL(link.href);

		url.searchParams.set("term", ui);
		link.href = url.href;
	}

	start();
})();
