/*
 * The cancer term picker: a search box that suggests terms as you type,
 * and the chosen terms as removable chips.
 *
 *   var picker = termPicker.create({
 *       search, results, chips,  // the <input>, the suggestions <ul>, the chips <ul>
 *       max,                     // how many terms can be chosen; 1 replaces the term
 *       menu,                    // the options of nav.termMenu for the menu each chosen
 *                                // term's name opens; without them, the name is plain text
 *       onChange(terms),         // after a term is added or removed
 *       onError(text),           // a message to show, such as too many terms
 *   });
 *
 *   picker.terms()          [{ui, name, slot}], in the order chosen
 *   picker.setTerms(list)   choose [{ui, name}] at once, such as from the address bar
 *                           (a term without a name reads "Loading Term…" until setNames)
 *   picker.setNames(list)   update names from [{ui, name}], such as an API answer
 *
 * Each chosen term keeps its color slot (1 to max) until it is removed,
 * so removing one term never repaints the others. When max is more than
 * one, the chips show each term's color and double as the chart's legend.
 */

var termPicker = (function () {
	var SEARCH_DELAY_MS = 250;
	var SEARCH_LIMIT = 20;

	function create(options) {
		var max = options.max || 1;
		var onChange = options.onChange || function () {};
		var onError = options.onError || function () {};
		var search = options.search;
		var results = options.results;
		var chips = options.chips;
		var box = search.parentElement;

		var terms = [];
		var searchTimer = null;
		var searchNumber = 0;

		var wheel = document.createElement("span");
		wheel.className = "spinner";
		wheel.setAttribute("aria-hidden", "true");
		box.appendChild(wheel);

		// ---- Search ----

		search.addEventListener("input", function () {
			clearTimeout(searchTimer);
			searchTimer = setTimeout(runSearch, SEARCH_DELAY_MS);
		});

		search.addEventListener("focus", function () {
			if (search.value.trim()) {
				runSearch();
			}
		});

		search.addEventListener("keydown", function (event) {
			if (event.key === "Escape") {
				hideResults();
			} else if (event.key === "ArrowDown") {
				var first = results.querySelector("button:not([disabled])");

				if (first) {
					event.preventDefault();
					first.focus();
				}
			}
		});

		results.addEventListener("keydown", function (event) {
			var buttons = Array.from(results.querySelectorAll("button:not([disabled])"));
			var index = buttons.indexOf(document.activeElement);

			if (event.key === "ArrowDown" && index < buttons.length - 1) {
				event.preventDefault();
				buttons[index + 1].focus();
			} else if (event.key === "ArrowUp") {
				event.preventDefault();
				(index > 0 ? buttons[index - 1] : search).focus();
			} else if (event.key === "Escape") {
				hideResults();
				search.focus();
			}
		});

		document.addEventListener("click", function (event) {
			if (!search.parentElement.contains(event.target)) {
				hideResults();
			}
		});

		async function runSearch() {
			var text = search.value.trim();

			if (!text) {
				hideResults();
				return;
			}

			var number = ++searchNumber;
			box.classList.add("searching");

			try {
				var body = await api.searchTerms(text, SEARCH_LIMIT);
			} catch (error) {
				if (number === searchNumber) {
					box.classList.remove("searching");
					showFailure(error);
				}

				return;
			}

			// Ignore answers to older searches that arrive late.
			if (number !== searchNumber) {
				return;
			}

			box.classList.remove("searching");
			showResults(body.terms);
		}

		function showFailure(error) {
			var item = document.createElement("li");
			var message = panel.describe(error, {label: "Matching Terms", data: "Term Search"});

			if (message.canRetry) {
				message.action = {label: "Try Again", run: runSearch};
			}

			item.className = "failed";
			panel.show(item, message);
			results.innerHTML = "";
			results.appendChild(item);
			results.hidden = false;
		}

		function showResults(found) {
			results.innerHTML = "";

			if (!found.length) {
				var empty = document.createElement("li");
				empty.className = "empty";
				empty.textContent = "No cancer terms match.";
				results.appendChild(empty);
			}

			found.forEach(function (term) {
				var item = document.createElement("li");
				var button = document.createElement("button");
				var name = document.createElement("span");
				var count = document.createElement("span");
				var chosen = isChosen(term.ui);

				button.type = "button";
				button.disabled = chosen;
				name.textContent = term.name + (chosen ? " (chosen)" : "");
				count.className = "count";
				count.textContent = util.formatNumber(term.papers) + " papers";

				button.appendChild(name);
				button.appendChild(count);
				button.addEventListener("click", function () {
					add(term);
				});

				item.appendChild(button);
				results.appendChild(item);
			});

			results.hidden = false;
		}

		function hideResults() {
			++searchNumber; // A search still running must not open the list again.
			box.classList.remove("searching");
			results.hidden = true;
		}

		// ---- Chosen terms ----

		function isChosen(ui) {
			return terms.some(function (term) { return term.ui === ui; });
		}

		function freeSlot() {
			for (var slot = 1; slot <= max; slot++) {
				var used = terms.some(function (term) { return term.slot === slot; });

				if (!used) {
					return slot;
				}
			}

			return null;
		}

		function add(term) {
			hideResults();
			search.value = "";

			if (isChosen(term.ui)) {
				return;
			}

			// With room for one term, a new one replaces it.
			if (max === 1) {
				terms = [];
			}

			var slot = freeSlot();

			if (slot === null) {
				onError("You can compare up to " + max + " terms. Remove one to add another.");
				return;
			}

			terms.push({ui: term.ui, name: term.name, slot: slot});
			renderChips();
			onChange(terms.slice());
		}

		function remove(ui) {
			terms = terms.filter(function (term) { return term.ui !== ui; });
			renderChips();
			onChange(terms.slice());
		}

		function renderChips() {
			chips.innerHTML = "";

			terms.forEach(function (term) {
				var item = document.createElement("li");
				var button = document.createElement("button");
				var name;

				item.className = "chip";

				if (max > 1) {
					var swatch = document.createElement("span");
					swatch.className = "swatch";
					swatch.style.background = util.colorFor(term.slot);
					item.appendChild(swatch);
				}

				if (options.menu && term.name) {
					name = nav.termMenu(term, {except: options.menu.except, text: term.name});
				} else {
					name = document.createElement("span");
					name.textContent = term.name || "Loading Term…";
				}

				button.type = "button";
				button.className = "remove";
				button.textContent = "×";
				button.title = "Remove " + (term.name || term.ui);
				button.setAttribute("aria-label", button.title);
				button.addEventListener("click", function () {
					remove(term.ui);
				});

				item.appendChild(name);
				item.appendChild(button);
				chips.appendChild(item);
			});
		}

		// ---- For the page ----

		function setTerms(list) {
			terms = [];

			list.slice(0, max).forEach(function (term, index) {
				if (!isChosen(term.ui)) {
					terms.push({ui: term.ui, name: term.name || null, slot: index + 1});
				}
			});

			renderChips();
		}

		function setNames(list) {
			list.forEach(function (named) {
				terms.forEach(function (term) {
					if (term.ui === named.ui) {
						term.name = named.name;
					}
				});
			});

			renderChips();
		}

		return {
			terms: function () { return terms.slice(); },
			setTerms: setTerms,
			setNames: setNames,
		};
	}

	return {
		create: create,
	};
})();
