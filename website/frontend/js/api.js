/*
 * Calls to the CKG API. Each function returns a Promise of the parsed JSON
 * and throws an Error with the server's message when a request fails.
 */

var api = (function () {
	var BASE = "/api/v1";

	async function get(path, params) {
		var url = BASE + path;

		if (params) {
			url += "?" + params.toString();
		}

		var response = await fetch(url);
		var body = await response.json().catch(function () {
			return {};
		});

		if (!response.ok) {
			var detail = typeof body.detail === "string" ? body.detail : response.statusText;
			throw new Error(detail + " (HTTP " + response.status + ")");
		}

		return body;
	}

	// GET /api/v1/status: which stores are loaded.
	function getStatus() {
		return get("/status");
	}

	// GET /api/v1/pubmed/terms: cancer terms whose name contains text.
	function searchTerms(text, limit) {
		var params = new URLSearchParams();
		params.set("q", text);
		params.set("limit", String(limit || 20));

		return get("/pubmed/terms", params);
	}

	// GET /api/v1/pubmed/publications-per-year: one series per term UI.
	function publicationsPerYear(uis, options) {
		var params = new URLSearchParams();

		uis.forEach(function (ui) {
			params.append("term", ui);
		});

		params.set("include_narrower", options.includeNarrower ? "true" : "false");

		if (options.startYear) {
			params.set("start_year", String(options.startYear));
		}

		if (options.endYear) {
			params.set("end_year", String(options.endYear));
		}

		return get("/pubmed/publications-per-year", params);
	}

	return {
		getStatus: getStatus,
		searchTerms: searchTerms,
		publicationsPerYear: publicationsPerYear,
	};
})();
