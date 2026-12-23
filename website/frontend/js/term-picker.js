/*
 * The cancer term picker: a search box that suggests terms as you type,
 * and the chosen terms as removable chips. Every page has one, with the
 * same terms, up to nav.maxTerms.
 *
 *   var picker = termPicker.create({
 *       search, results, chips,  // the <input>, the suggestions <ul>, the chips <ul>
 *       marks,                   // true on a page about one term: the chip of the term it
 *                                // shows is marked, and clicking another shows that one
 *       onChange(moved),         // after a term is added, removed, or marked; moved says
 *                                // whether another term is marked than before
 *       onNames(),               // after names are found that the address bar did not have
 *   });
 *
 *   picker.terms()          [{ui, name, slot}], in the order chosen
 *   picker.current()        {ui, name} of the marked term
 *   picker.read()           choose the terms in the address bar
 *   picker.write(params)    put the terms in a URLSearchParams, for the address bar
 *   picker.setTerms(list, shown)  choose [{ui, name}] at once, with shown (a ui) marked, or
 *                           the last one (a term without a name reads "Loading Term…")
 *   picker.setNames(list)   update names from [{ui, name}], such as an API answer
 *   picker.show(term)       mark a term that was clicked on the page: a chosen one, or
 *                           else one that takes the place of the marked one, or is added
 *                           when that is Neoplasms
 *   picker.toggle(term)     add a term and mark it, or remove a chosen one; false when there
 *                           is no room for it
 *
 * Searching adds a term and marks it. There is always a term: without one,
 * Neoplasms is chosen. It stays until it is removed: nothing takes its place.
 *
 * Each chosen term keeps its color slot (1 to nav.maxTerms) until it is
 * removed, so removing one term never repaints the others. Where every term
 * is shown, the chips have each term's color and double as the chart's
 * legend.
 */

var termPicker = (function () {
	var SEARCH_DELAY_MS = 250;
	var SEARCH_LIMIT = 20;

	function create(options) {
		var max = nav.maxTerms;
		var onChange = options.onChange;
		var search = options.search;
		var results = options.results;
		var chips = options.chips;
		var box = search.parentElement;

		var terms = [];
		var marked = null; // the ui of the marked term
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
			// A click on a suggestion can take it out of the page before it gets here.
			if (event.target.isConnected && !box.contains(event.target)) {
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
				var done = chosen && (!options.marks || term.ui === marked);

				button.type = "button";
				button.disabled = done;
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

		function find(ui) {
			return terms.filter(function (term) { return term.ui === ui; })[0];
		}

		function isChosen(ui) {
			return Boolean(find(ui));
		}

		// Whether nothing but Neoplasms is chosen, which is what a page starts with.
		function isDefault() {
			return terms.length === 1 && terms[0].ui === nav.topTerm.ui;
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

			if (!isChosen(term.ui)) {
				var slot = freeSlot();

				if (slot === null) {
					showFull();
					return;
				}

				terms.push({ui: term.ui, name: term.name || null, slot: slot});
				findNames();
			}

			mark(term.ui);
		}

		function showFull() {
			var item = document.createElement("li");

			item.className = "failed";
			panel.show(item, {kind: "warning", text: "You can choose up to " + max + " terms. Remove one to add another."});
			results.replaceChildren(item);
			results.hidden = false;
		}

		function mark(ui) {
			var moved = ui !== marked;

			marked = ui;
			renderChips();
			onChange(moved);
		}

		function remove(ui) {
			terms = terms.filter(function (term) { return term.ui !== ui; });

			if (!terms.length) {
				terms = [{ui: nav.topTerm.ui, name: nav.topTerm.name, slot: 1}];
			}

			mark(isChosen(marked) ? marked : terms[terms.length - 1].ui);
		}

		function renderChips() {
			chips.innerHTML = "";

			terms.forEach(function (term) {
				var item = document.createElement("li");
				var name;

				item.className = "chip";

				if (!options.marks) {
					var swatch = document.createElement("span");
					swatch.className = "swatch";
					swatch.style.background = util.colorFor(term.slot);
					item.appendChild(swatch);
				}

				if (options.marks && term.ui !== marked) {
					name = document.createElement("button");
					name.type = "button";
					name.className = "show";
					name.textContent = term.name || "Loading Term…";
					name.title = "Show " + (term.name || term.ui);
					name.addEventListener("click", function () { mark(term.ui); });
				} else {
					name = document.createElement("span");
					name.textContent = term.name || "Loading Term…";
				}

				if (options.marks && term.ui === marked && terms.length > 1) {
					item.classList.add("marked");
					item.setAttribute("aria-current", "true");
				}

				item.appendChild(name);

				// Without other terms Neoplasms would only come back.
				if (isDefault()) {
					item.classList.add("fixed");
				} else {
					item.appendChild(removeButton(term));
				}

				chips.appendChild(item);
			});
		}

		function removeButton(term) {
			var button = document.createElement("button");

			button.type = "button";
			button.className = "remove";
			button.textContent = "×";
			button.title = "Remove " + (term.name || term.ui);
			button.setAttribute("aria-label", button.title);
			button.addEventListener("click", function () { remove(term.ui); });

			return button;
		}

		// A page about one term only learns the name of that one, so the others are looked up.
		async function findNames() {
			var unnamed = terms.filter(function (term) { return !term.name; });

			if (!options.marks || !unnamed.length) {
				return;
			}

			setNames(await Promise.all(unnamed.map(async function (term) {
				try {
					return {ui: term.ui, name: (await api.treeLocations(term.ui)).name};
				} catch (error) {
					return {ui: term.ui, name: term.name || term.ui};
				}
			})));

			if (options.onNames) {
				options.onNames();
			}
		}

		// ---- For the page ----

		function setTerms(list, shown) {
			terms = [];

			(list.length ? list : [nav.topTerm]).slice(0, max).forEach(function (term, index) {
				var name = term.name || (term.ui === nav.topTerm.ui ? nav.topTerm.name : null);

				if (!isChosen(term.ui)) {
					terms.push({ui: term.ui, name: name, slot: index + 1});
				}
			});

			marked = isChosen(shown) ? shown : terms[terms.length - 1].ui;
			renderChips();
			findNames();
		}

		function read() {
			var chosen = nav.chosen();
			setTerms(chosen.terms.map(function (ui) { return {ui: ui, name: null}; }), chosen.shown);
		}

		function write(params) {
			nav.setChosen(params, terms.map(function (term) { return term.ui; }), marked);
		}

		function current() {
			var term = find(marked);
			return {ui: term.ui, name: term.name};
		}

		// The chosen term that a clicked one replaces, or a new one after Neoplasms. With
		// no room for a new one, that is the last of the others.
		function placeFor() {
			var top = nav.topTerm.ui;

			if (marked !== top) {
				return find(marked);
			}

			if (terms.length === max) {
				return terms.filter(function (term) { return term.ui !== top; }).pop();
			}

			var added = {slot: freeSlot()};
			terms.push(added);
			return added;
		}

		function toggle(term) {
			if (isChosen(term.ui)) {
				remove(term.ui);
			} else if (freeSlot() === null) {
				return false;
			} else {
				add(term);
			}

			return true;
		}

		function show(term) {
			if (!isChosen(term.ui)) {
				var place = placeFor();
				place.ui = term.ui;
				place.name = term.name || null;
			}

			marked = term.ui;
			renderChips();
			findNames();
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
			current: current,
			read: read,
			write: write,
			show: show,
			toggle: toggle,
			setTerms: setTerms,
			setNames: setNames,
		};
	}

	return {
		create: create,
	};
})();
