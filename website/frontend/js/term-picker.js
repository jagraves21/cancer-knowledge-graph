/*
 * The cancer term picker: a search box that suggests terms as you type,
 * and the chosen terms as removable chips. Every page has one, with the
 * same terms: up to nav.maxTerms that were picked, and at most one temporary
 * term after them, which was reached by clicking through a page.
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
 *   picker.terms()          [{ui, name, slot, temp}], in the order chosen, with the
 *                           temporary one (temp is true) last
 *   picker.current()        {ui, name} of the marked term
 *   picker.read()           choose the terms in the address bar
 *   picker.write(params)    put the terms in a URLSearchParams, for the address bar
 *   picker.setTerms(list, shown)  choose [{ui, name, temp}] at once, with shown (a ui)
 *                           marked, or the last one (a term without a name reads
 *                           "Loading Term…")
 *   picker.setNames(list)   update names from [{ui, name}], such as an API answer
 *   picker.show(term, {step})  mark a term that was clicked on the page: a chosen one, or
 *                           else the new temporary one. step: false when it was not a
 *                           click, so that the Back button does not stop there
 *   picker.toggle(term)     pick a term and mark it, or remove a chosen one; false when
 *                           there is no room for it
 *
 * Searching picks a term and marks it. Clicking through a page never removes
 * a picked term: a term that is not in the list takes the place of the
 * temporary one. Its chip is dashed, and clicking it, once it is marked,
 * keeps the term, as finding it with a search does. There is always a picked
 * term: without one, the temporary one is kept, or else Neoplasms is picked.
 *
 * Each chosen term keeps its color slot (1 to nav.maxTerms) until it is
 * removed, so removing one term never repaints the others. Where every term
 * is shown, the chips have each term's color and double as the chart's
 * legend. A temporary term has a color only while the picked ones leave one.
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
				var temporary = chosen && find(term.ui).temp;
				var done = chosen && !temporary && (!options.marks || term.ui === marked);

				button.type = "button";
				button.disabled = done;
				name.textContent = term.name + (temporary ? " (temporary)" : chosen ? " (chosen)" : "");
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

		function picked() {
			return terms.filter(function (term) { return !term.temp; });
		}

		function temporary() {
			return terms.filter(function (term) { return term.temp; })[0];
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

			var chosen = find(term.ui);

			if (!chosen || chosen.temp) {
				if (picked().length === max) {
					showFull();
					return;
				}

				pick(term);
			}

			mark(term.ui);
		}

		// Adds a term after the picked ones, or keeps the temporary one.
		function pick(term) {
			var temp = temporary();

			if (temp && temp.ui === term.ui) {
				temp.temp = false;
				return;
			}

			var added = {ui: term.ui, name: term.name || null, slot: freeSlot(), temp: false};

			// The temporary term gives up its color for a picked one.
			if (added.slot === null) {
				added.slot = temp.slot;
				temp.slot = null;
			}

			terms = picked().concat(added, temp || []);
			findNames();
		}

		function fullText(name) {
			return "You can choose up to " + max + " terms. Remove one to " + name + ".";
		}

		function showFull() {
			var item = document.createElement("li");

			item.className = "failed";
			panel.show(item, {kind: "warning", text: fullText("add another")});
			results.replaceChildren(item);
			results.hidden = false;
		}

		function mark(ui) {
			var moved = ui !== marked;

			marked = ui;
			nav.step();
			renderChips();
			onChange(moved);
		}

		function remove(ui) {
			terms = terms.filter(function (term) { return term.ui !== ui; });

			if (!terms.length) {
				terms = [{ui: nav.topTerm.ui, name: nav.topTerm.name, slot: 1, temp: false}];
			}

			var temp = temporary();

			if (temp) {
				temp.slot = temp.slot || freeSlot();
				temp.temp = picked().length > 0;
			}

			mark(isChosen(marked) ? marked : terms[terms.length - 1].ui);
		}

		function renderChips() {
			chips.innerHTML = "";

			terms.forEach(function (term) {
				var item = document.createElement("li");
				var name;

				item.className = term.temp ? "chip temporary" : "chip";

				if (!options.marks && term.slot) {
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
					name.title = "Show " + (term.name || term.ui) + (term.temp ? " (Temporary)" : "");
					name.addEventListener("click", function () { mark(term.ui); });
				} else if (term.temp) {
					name = keepButton(term);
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

		// The name of the temporary term, which keeps it when clicked.
		function keepButton(term) {
			var button = document.createElement("button");
			var action = document.createElement("span");

			button.type = "button";
			button.className = "show";
			button.title = "Temporary: the next term you click through to takes its place. Click to keep it.";
			action.className = "keep";
			action.textContent = "Keep";
			button.append((term.name || "Loading Term…") + " ", action);
			button.addEventListener("click", function () {
				if (picked().length === max) {
					layout.warnAt(button, fullText("keep " + (term.name || "this one")));
				} else {
					add(term);
				}
			});

			return button;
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
		// Trends learns the names of the terms it draws, which have a color.
		async function findNames() {
			var unnamed = terms.filter(function (term) { return !term.name && (options.marks || !term.slot); });

			if (!unnamed.length) {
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

			(list.length ? list : [nav.topTerm]).forEach(function (term) {
				var name = term.name || (term.ui === nav.topTerm.ui ? nav.topTerm.name : null);

				if (!isChosen(term.ui) && (term.temp || picked().length < max)) {
					terms.push({ui: term.ui, name: name, slot: freeSlot(), temp: Boolean(term.temp)});
				}
			});

			marked = isChosen(shown) ? shown : terms[terms.length - 1].ui;
			renderChips();
			findNames();
		}

		function read() {
			var chosen = nav.chosen();
			var list = chosen.terms.map(function (ui) { return {ui: ui, name: null}; });

			setTerms(chosen.temp ? list.concat({ui: chosen.temp, name: null, temp: true}) : list, chosen.shown);
		}

		function write(params) {
			var temp = temporary();

			nav.setChosen(params, {
				terms: picked().map(function (term) { return term.ui; }),
				temp: temp ? temp.ui : null,
				shown: marked,
			});
		}

		function current() {
			var term = find(marked);
			return {ui: term.ui, name: term.name};
		}

		function toggle(term) {
			if (isChosen(term.ui)) {
				remove(term.ui);
			} else if (picked().length === max) {
				return false;
			} else {
				add(term);
			}

			return true;
		}

		function show(term, how) {
			if (!isChosen(term.ui)) {
				terms = picked();
				terms.push({ui: term.ui, name: term.name || null, slot: freeSlot(), temp: true});
			}

			marked = term.ui;

			if (!how || how.step !== false) {
				nav.step();
			}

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
