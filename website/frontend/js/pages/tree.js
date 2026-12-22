/*
 * The Tree page: the MeSH tree as an outline, by tree number.
 *
 * It starts with C04 Neoplasms open one level. Each row is one place in
 * the tree: its tree number, the descriptor's name and papers (with
 * narrower terms), the descriptor's other places, and links to the pages
 * that show one term. A row with places under it can be expanded; its
 * children are loaded when first opened (tree/children) and kept.
 *
 * Finding a term, or arriving with one, opens the tree at every place it
 * sits (tree/locations) and highlights them. "Also at" jumps to another
 * place, opening that branch of the tree if it is not shown yet.
 *
 * The address bar holds the term and the place in view
 * (tree.html?term=D008175&at=C08.381.540), so other pages can link to a
 * term, or to one exact place.
 */

(function () {
	var ROOT = "C04";

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		message: document.getElementById("message"),
		tree: document.getElementById("tree"),
		notes: document.getElementById("notes"),
		collapseAll: document.getElementById("collapse-all"),
	};

	var state = {
		roots: [ROOT], // the branches shown, by their top tree number
		children: {}, // tree number -> tree/children response
		loading: {}, // tree number -> promise of its children
		expanded: new Set([ROOT]),
		highlight: new Set(), // tree numbers to mark
		term: null, // {ui, name} found or given
		at: null, // the tree number in view
	};

	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		max: 1,
		onChange: function (terms) {
			if (terms.length) {
				showTerm({ui: terms[0].ui, name: terms[0].name});
			} else {
				state.term = null;
				panel.show(elements.message, null);
				state.highlight = new Set();
				writeAddress();
				render();
			}
		},
	});

	var outline = panel.create(document.getElementById("tree-panel"), {label: "the MeSH tree", data: "MeSH data", render: render});

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		renderNotes();

		elements.collapseAll.addEventListener("click", function () {
			state.expanded = new Set(state.roots);
			render();
		});

		util.checkStores(elements.message);
		nav.render(elements.nav, "tree");
		outline.load(function () { return load(ROOT); }, openAddress);
	}

	// The term and the place in the address bar, once there is a tree to show them in.
	async function openAddress() {
		var params = new URLSearchParams(window.location.search);
		var ui = params.getAll("term").filter(function (value) { return /^D\d+$/.test(value); })[0];
		var at = params.get("at");

		if (ui) {
			picker.setTerms([{ui: ui, name: null}]);
			await showTerm({ui: ui, name: null});
		}

		if (at && /^[A-Z]\d{2}(\.\d{3})*$/.test(at)) {
			await reveal(at);
		}

		writeAddress();
	}

	// ---- Loading ----

	// The children of a tree number, loaded once.
	function load(parent) {
		if (state.children[parent]) {
			return Promise.resolve(state.children[parent]);
		}

		if (!state.loading[parent]) {
			state.loading[parent] = api.treeChildren(parent).then(function (body) {
				state.children[parent] = body;
				return body;
			}).finally(function () {
				delete state.loading[parent];
			});
		}

		return state.loading[parent];
	}

	function parentOf(number) {
		var cut = number.lastIndexOf(".");
		return cut === -1 ? null : number.slice(0, cut);
	}

	function topOf(number) {
		return number.split(".")[0];
	}

	// Opens the tree down to a place and highlights it.
	async function reveal(number, options) {
		options = options || {};
		var top = topOf(number);

		if (state.roots.indexOf(top) === -1) {
			state.roots.push(top);
		}

		var path = [];

		for (var up = parentOf(number); up; up = parentOf(up)) {
			path.unshift(up);
		}

		path.unshift(top);

		try {
			for (var i = 0; i < path.length; i++) {
				if (path[i] === number) {
					continue;
				}

				await load(path[i]);
				state.expanded.add(path[i]);
			}

			// The top of a branch needs its own name, from its children's answer.
			await load(top);
		} catch (error) {
			showFailure(error, "the tree at " + number, function () { reveal(number, options); });
			return;
		}

		if (!options.keepHighlight) {
			state.highlight = new Set([number]);
		} else {
			state.highlight.add(number);
		}

		state.at = number;
		render();
		scrollTo(number);
		writeAddress();
	}

	// Opens the tree at every place a term sits.
	async function showTerm(term) {
		showMessage("loading", "Finding " + (term.name || "the term") + "…");

		try {
			var body = await api.treeLocations(term.ui);
		} catch (error) {
			picker.setNames([{ui: term.ui, name: term.name || term.ui}]);
			showFailure(error, "the term's places in the tree", function () { showTerm(term); });
			return;
		}

		state.term = {ui: body.ui, name: body.name};
		picker.setNames([state.term]);
		state.highlight = new Set();

		for (var i = 0; i < body.locations.length; i++) {
			await reveal(body.locations[i].tree_number, {keepHighlight: true});
		}

		state.at = null;
		var count = body.locations.length;

		showMessage(
			"info",
			count === 0
				? body.name + " has no place in the MeSH tree."
				: body.name + " sits in " + (count === 1 ? "one place" : count + " places") + " in the tree, highlighted below."
		);

		if (count) {
			scrollTo(body.locations[0].tree_number);
		}

		writeAddress();
	}

	// ---- Drawing ----

	function render() {
		var list = document.createElement("ul");
		list.setAttribute("role", "tree");

		state.roots.forEach(function (root) {
			var body = state.children[root];

			if (!body) {
				return;
			}

			list.appendChild(item({
				tree_number: root,
				ui: body.parent.ui,
				name: body.parent.name,
				child_count: body.children.length,
				papers: null,
				tree_numbers: null,
			}));
		});

		elements.tree.innerHTML = "";
		elements.tree.appendChild(list);
	}

	// One place, and what is under it when expanded.
	function item(node) {
		var li = document.createElement("li");
		var open = state.expanded.has(node.tree_number);
		var hasChildren = node.child_count > 0;

		li.setAttribute("role", "treeitem");

		if (hasChildren) {
			li.setAttribute("aria-expanded", open ? "true" : "false");
		}

		var row = document.createElement("div");
		row.className = "tree-row" + (state.highlight.has(node.tree_number) ? " highlight" : "");
		row.dataset.treeNumber = node.tree_number;

		var toggle = document.createElement("button");
		toggle.type = "button";
		toggle.className = "toggle";
		toggle.textContent = hasChildren ? (open ? "▾" : "▸") : "·";
		toggle.disabled = !hasChildren;
		toggle.setAttribute("aria-label", (open ? "Collapse " : "Expand ") + node.name);
		toggle.addEventListener("click", function () { flip(node.tree_number); });
		row.appendChild(toggle);

		var number = document.createElement("span");
		number.className = "tree-number";
		number.textContent = node.tree_number;
		row.appendChild(number);

		var name = document.createElement("span");
		name.className = "tree-name";
		name.textContent = node.name;
		row.appendChild(name);

		if (node.papers !== null) {
			var papers = document.createElement("span");
			papers.className = "tree-papers";
			papers.textContent = util.formatNumber(node.papers) + (node.papers === 1 ? " paper" : " papers");
			row.appendChild(papers);
		}

		var others = (node.tree_numbers || []).filter(function (other) { return other !== node.tree_number; });

		if (others.length) {
			var also = document.createElement("span");
			also.className = "also";
			// One other place is a link; more are a menu, since tree numbers are long.
			if (others.length === 1) {
				also.appendChild(document.createTextNode("also at"));
				also.appendChild(jumpTo(node, others[0]));
			} else {
				also.appendChild(layout.menuButton("Also in " + others.length + " other places", "Other places of " + node.name, function () {
					return others.map(function (other) { return jumpTo(node, other); });
				}));
			}

			row.appendChild(also);
		}

		row.appendChild(nav.termMenu(node, {pages: ["trends", "breakdown", "profile"]}));
		li.appendChild(row);

		if (open) {
			var body = state.children[node.tree_number];

			if (body) {
				var list = document.createElement("ul");
				list.setAttribute("role", "group");

				body.children.forEach(function (child) {
					list.appendChild(item(child));
				});

				li.appendChild(list);
			} else {
				li.appendChild(panel.spinner("Loading " + node.name + "…"));
			}
		}

		return li;
	}

	// A button that opens the tree at another place of the same term.
	function jumpTo(node, other) {
		var jump = document.createElement("button");
		jump.type = "button";
		jump.className = "link";
		jump.textContent = other;
		jump.title = "Show " + node.name + " at " + other;
		jump.addEventListener("click", function () { reveal(other); });

		return jump;
	}

	async function flip(number) {
		if (state.expanded.has(number)) {
			state.expanded.delete(number);
			render();
			return;
		}

		state.expanded.add(number);
		render();

		try {
			await load(number);
		} catch (error) {
			state.expanded.delete(number);
			showFailure(error, "what is under " + number, function () { flip(number); });
		}

		render();
	}

	function scrollTo(number) {
		var row = elements.tree.querySelector('[data-tree-number="' + number + '"]');

		if (row) {
			row.scrollIntoView({block: "center"});
		}
	}

	function renderNotes() {
		panel.notes(elements.notes, [
			"Papers count every paper indexed with the term or anything below any of its places, as on Trends, over all years. So a term has the same count in every place it sits, and the counts under a place can add up to more or less than its own.",
			"A tree number is one place in the MeSH tree: C04 is Neoplasms, C04.588 is Neoplasms by Site under it, and so on, one part per level. Rows are in tree number order.",
			"A term can sit in more than one place, even in another branch: Lung Neoplasms is under both C04 Neoplasms and C08 Respiratory Tract Diseases. \"Also at\" gives its other places; choose one to open the tree there.",
		]);
	}

	// ---- Address bar ----

	function writeAddress() {
		var params = new URLSearchParams();

		if (state.term) {
			params.set("term", state.term.ui);
		}

		if (state.at) {
			params.set("at", state.at);
		}

		var query = params.toString();
		history.replaceState(null, "", window.location.pathname + (query ? "?" + query : ""));
		nav.render(elements.nav, "tree");
	}

	function showMessage(kind, text) {
		panel.show(elements.message, {kind: kind, text: text});
	}

	function showFailure(error, label, retry) {
		var message = panel.describe(error, {label: label, data: "MeSH data"});

		if (message.canRetry) {
			message.action = {label: "Try again", run: function () {
				panel.show(elements.message, null);
				retry();
			}};
		}

		panel.show(elements.message, message);
	}

	start();
})();
