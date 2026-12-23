/*
 * Small helpers every page uses: number formats, years, series colors,
 * and the checks of typed years and of the server's data.
 */

var util = (function () {
	// Whole numbers with commas: 12,345.
	function formatNumber(value) {
		return Number(value).toLocaleString("en-US");
	}

	// Shares can be small (a rare cancer is a tiny part of PubMed): three significant digits.
	function formatPercent(value) {
		return (value === 0 ? "0" : d3.format(".3r")(value)) + "%";
	}

	// Dollars with three significant digits and B, M, or K: $1.23B, $456M, $12.3K.
	function formatDollars(value) {
		var sizes = [[1e9, "B"], [1e6, "M"], [1e3, "K"]];

		for (var i = 0; i < sizes.length; i++) {
			if (Math.abs(value) >= sizes[i][0]) {
				return "$" + d3.format(".3~r")(value / sizes[i][0]) + sizes[i][1];
			}
		}

		return "$" + d3.format(",d")(value);
	}

	// A link to another website, which opens in a new tab so that this page stays as it was.
	function outsideLink(address, text, title) {
		var link = document.createElement("a");

		link.href = address;
		link.textContent = text;
		link.target = "_blank";
		link.rel = "noopener";

		if (title) {
			link.title = title;
		}

		return link;
	}

	// The term a page is about, as its heading and in the browser tab's title.
	// A term from the address bar has no name until the first answer.
	function showTerm(heading, term, page) {
		heading.textContent = term.name || "Loading Term…";
		document.title = (term.name ? term.name + " · " : "") + page + " · Cancer Knowledge Graph";
	}

	// A four-digit year typed in a field, or null.
	function parseYear(text) {
		var year = parseInt(text, 10);
		return year >= 1000 && year <= 9999 ? year : null;
	}

	// The color of series slot 1 to 8 (--series-1 to --series-8 in style.css).
	function colorFor(slot) {
		return getComputedStyle(document.documentElement).getPropertyValue("--series-" + slot).trim();
	}

	// Checks that the server has the stores every page needs, and says so in
	// element when it does not. The rest of the page is hidden then: each
	// section would only fail in turn.
	async function checkStores(element) {
		try {
			var status = await api.getStatus();
		} catch (error) {
			var message = panel.describe(error, {label: "This Page"});
			message.action = {label: "Try Again", run: function () { window.location.reload(); }};
			panel.show(element, message);
			document.body.classList.add("no-data");
			return;
		}

		var missing = ["mesh", "pubmed"].filter(function (name) {
			return !status.stores.some(function (store) { return store.name === name && store.available; });
		});

		if (missing.length) {
			panel.show(element, {
				kind: "warning",
				title: "The Website's Data Is Not Available",
				text: "Every page needs the MeSH and PubMed databases, and the server could not open " +
					(missing.length === 2 ? "either one." : (missing[0] === "mesh" ? "MeSH." : "PubMed.")) +
					" Its log says why.",
			});
			document.body.classList.add("no-data");
		}
	}

	// Checks pairs of year fields [[start, end], ...], and says in element which
	// one runs backward. Returns whether all of them make sense.
	function checkYears(element, pairs) {
		var wrong = pairs.filter(function (pair) {
			var start = parseYear(pair[0].value);
			var end = parseYear(pair[1].value);
			var backward = start !== null && end !== null && start > end;

			pair.forEach(function (input) {
				input.setAttribute("aria-invalid", backward ? "true" : "false");
			});

			return backward;
		});

		element.textContent = wrong.length
			? "The first year (" + wrong[0][0].value + ") is after the last year (" + wrong[0][1].value + "). Change one of them to update the page."
			: "";

		return !wrong.length;
	}

	// Calls fn after the window has stopped resizing, and when the
	// light/dark setting changes, so charts can be drawn again.
	function onRedraw(fn) {
		var timer = null;

		window.addEventListener("resize", function () {
			clearTimeout(timer);
			timer = setTimeout(fn, 150);
		});

		window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", fn);
	}

	return {
		checkStores: checkStores,
		checkYears: checkYears,
		colorFor: colorFor,
		formatDollars: formatDollars,
		formatNumber: formatNumber,
		formatPercent: formatPercent,
		onRedraw: onRedraw,
		outsideLink: outsideLink,
		parseYear: parseYear,
		showTerm: showTerm,
	};
})();
