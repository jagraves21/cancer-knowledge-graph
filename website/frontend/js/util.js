/*
 * Small helpers every page uses: number formats, years, series colors,
 * the status message, and the check that the server has its data.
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

	// A four-digit year typed in a field, or null.
	function parseYear(text) {
		var year = parseInt(text, 10);
		return year >= 1000 && year <= 9999 ? year : null;
	}

	// The color of series slot 1 to 8 (--series-1 to --series-8 in style.css).
	function colorFor(slot) {
		return getComputedStyle(document.documentElement).getPropertyValue("--series-" + slot).trim();
	}

	// The status line under the controls; errors are shown in red.
	function showMessage(element, text, isError) {
		element.textContent = text;
		element.classList.toggle("error", Boolean(isError));
	}

	// Checks that the server has the stores a page needs. Returns null when
	// it does, or else the message to show.
	async function checkStores(names) {
		try {
			var status = await api.getStatus();
		} catch (error) {
			return "Could not reach the server: " + error.message;
		}

		var stores = {};

		status.stores.forEach(function (store) {
			stores[store.name] = store;
		});

		var missing = names.filter(function (name) {
			return !stores[name] || !stores[name].available;
		});

		if (!missing.length) {
			return null;
		}

		return "The server is missing data: " +
			missing.map(function (name) {
				return stores[name] ? name : name + " (not configured)";
			}).join(", ") + ".";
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
		colorFor: colorFor,
		formatDollars: formatDollars,
		formatNumber: formatNumber,
		formatPercent: formatPercent,
		onRedraw: onRedraw,
		parseYear: parseYear,
		showMessage: showMessage,
	};
})();
