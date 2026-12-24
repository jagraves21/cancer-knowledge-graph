/*
 * The Tree page: the MeSH tree as an outline, by tree number.
 *
 * It starts with C04 Neoplasms open one level. Each row is one place in
 * the tree: its tree number, the descriptor's name and papers (with
 * narrower terms), the descriptor's other places, and, for a cancer term,
 * links to the pages that show one term. A row with places under it can be
 * expanded; its children are loaded when first opened (tree/children) and
 * kept. Opening a term on another page adds it to the chosen ones.
 *
 * Finding a term, arriving with one, or clicking another chosen one opens
 * the tree at every place it sits (tree/locations) and highlights them.
 * Without a term that is Neoplasms. "Also at" jumps to another
 * place, opening that branch of the tree if it is not shown yet.
 *
 * The Radial Tree tab draws one branch (tree/branch) as a radial tidy
 * tree: a place in the middle and a few levels under it. Clicking a place
 * with more under it puts it in the middle, and clicking the middle goes
 * back up. A cancer term clicked there is marked among the chosen ones, as the
 * temporary one when it was not in the list. Finding a term shows the branch its
 * first place is in. A button
 * goes back to Neoplasms from anywhere, since going up from another branch
 * never leads there.
 *
 * The address bar holds the terms, the place in view, and on the Radial
 * Tree tab the place in the middle
 * (tree.html?term=D008175&at=C08.381.540&tab=radial&branch=C04.588.894),
 * so other pages can link to a term, or to one exact place.
 */

(function () {
	var ROOT = "C04";
	var TREE_NUMBER = /^[A-Z]\d{2}(\.\d{3})*$/;

	// The most places to draw around the radial tree: more would overlap.
	var MAX_PLACES = 150;

	var elements = {
		apiDocs: document.getElementById("api-docs"),
		nav: document.getElementById("site-nav"),
		message: document.getElementById("message"),
		tree: document.getElementById("tree"),
		notes: document.getElementById("notes"),
		collapseAll: document.getElementById("collapse-all"),
		radialBreadcrumb: document.getElementById("radial-breadcrumb"),
		radialChart: document.getElementById("radial-chart"),
		radialPicked: document.getElementById("radial-picked"),
		radialHome: document.getElementById("radial-home"),
		radialNotes: document.getElementById("radial-notes"),
	};

	var state = {
		roots: [ROOT], // the branches shown, by their top tree number
		children: {}, // tree number -> tree/children response
		loading: {}, // tree number -> promise of its children
		expanded: new Set([ROOT]),
		highlight: new Set(), // tree numbers to mark
		at: null, // the tree number in view
		branch: ROOT, // the tree number in the middle of the radial tree
		branchBody: null, // the last tree/branch response
		branchPicked: null, // the tree number clicked there that has nothing under it
	};

	var picker = termPicker.create({
		search: document.getElementById("term-search"),
		results: document.getElementById("search-results"),
		chips: document.getElementById("selected-terms"),
		marks: true,
		onChange: function (moved) {
			if (moved) {
				showTerm(picker.current());
			} else {
				writeAddress();
			}
		},
	});

	var outline = panel.create(document.getElementById("tree-panel"), {label: "the MeSH Tree", data: "MeSH Data", render: render});
	var radial = panel.create(document.getElementById("radial-panel"), {label: "the Radial Tree", data: "MeSH and PubMed Data", render: renderRadial});
	var tabs = layout.tabs(document.querySelector(".tabs"), openTab);
	var opened = false; // whether what the address bar asks for is shown

	// ---- Start up ----

	function start() {
		elements.apiDocs.href = api.docsUrl;
		renderNotes();

		elements.collapseAll.addEventListener("click", function () {
			state.expanded = new Set(state.roots);
			render();
		});

		elements.radialHome.addEventListener("click", function () {
			visit({ui: nav.topTerm.ui, tree_number: ROOT}, ROOT);
		});

		util.checkStores(elements.message);
		util.onRedraw(radial.redraw);
		nav.render(elements.nav, "tree");
		tabs.show(new URLSearchParams(window.location.search).get("tab"));
		outline.load(function () { return load(ROOT); }, openAddress);
	}

	// The term and the place in the address bar, once there is a tree to show them in.
	async function openAddress() {
		var params = new URLSearchParams(window.location.search);
		var at = params.get("at");

		picker.read();
		await showTerm(picker.current(), {quiet: picker.terms().length === 1 && picker.current().ui === nav.topTerm.ui});

		if (at && TREE_NUMBER.test(at)) {
			await reveal(at);
		}

		if (TREE_NUMBER.test(params.get("branch") || "")) {
			state.branch = params.get("branch");
		}

		opened = true;
		openTab();
	}

	function openTab() {
		if (!opened) {
			return; // openAddress opens the tab once it knows the branch.
		}

		writeAddress();

		if (tabs.current() === "radial") {
			refreshRadial();
		}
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

	// Loads and expands the tree down to a place; returns whether it could.
	async function openTo(number, retry) {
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
			showFailure(error, "the Tree at " + number, retry);
			return false;
		}

		return true;
	}

	// Opens the tree down to a place and highlights it.
	async function reveal(number, options) {
		options = options || {};

		if (!await openTo(number, function () { reveal(number, options); })) {
			return;
		}

		if (!options.keepHighlight) {
			state.highlight = new Set([number]);
		} else {
			state.highlight.add(number);
		}

		state.at = number;
		render();

		if (!options.quiet) {
			scrollTo(number);
		}

		if (!options.keepHighlight) {
			showBranchOf(number);
		}

		writeAddress();
	}

	// Opens the tree at every place a term sits. With options.quiet, for the term a
	// page starts with, the page neither says so nor scrolls to it.
	async function showTerm(term, options) {
		var quiet = Boolean(options && options.quiet);

		if (!quiet) {
			showMessage("loading", "Finding " + (term.name || "the Term") + "…");
		}

		try {
			var body = await api.treeLocations(term.ui);
		} catch (error) {
			if (picker.current().ui === term.ui) {
				showFailure(error, "the Term's Places in the Tree", function () { showTerm(term); });
			}

			return;
		}

		// Another term was chosen in the meantime.
		if (picker.current().ui !== term.ui) {
			return;
		}

		state.highlight = new Set();

		for (var i = 0; i < body.locations.length; i++) {
			await reveal(body.locations[i].tree_number, {keepHighlight: true, quiet: quiet});
		}

		state.at = null;
		var count = body.locations.length;

		if (!quiet) {
			showMessage(
				"info",
				count === 0
					? body.name + " has no place in the MeSH tree."
					: body.name + " sits in " + (count === 1 ? "one place" : count + " places") + " in the tree, highlighted below."
			);
		}

		if (count) {
			if (!quiet) {
				scrollTo(body.locations[0].tree_number);
			}

			showBranchOf(body.locations[0].tree_number);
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
			papers.textContent = papersText(node.papers);
			row.appendChild(papers);
		}

		var also = alsoAt(node);

		if (also) {
			row.appendChild(also);
		}

		var links = openIn(node);

		if (links) {
			row.appendChild(links);
		}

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

	// The Open In menu of a place, or null when its term has no place under Neoplasms:
	// the other pages are only for cancer terms, and their search boxes find no others.
	function openIn(node) {
		var onMap = [node.tree_number].concat(node.tree_numbers || []).filter(function (number) { return topOf(number) === ROOT; })[0];

		return onMap ? nav.termMenu(node, onMap) : null;
	}

	// The other places of a term, or null when it has only one.
	function alsoAt(node) {
		var others = (node.tree_numbers || []).filter(function (other) { return other !== node.tree_number; });

		if (!others.length) {
			return null;
		}

		var also = document.createElement("span");
		also.className = "also";

		// One other place is a link; more are a menu, since tree numbers are long.
		if (others.length === 1) {
			also.appendChild(document.createTextNode("Also at"));
			also.appendChild(jumpTo(node, others[0]));
		} else {
			also.appendChild(layout.menuButton("Also in " + others.length + " Other Places", "Other places of " + node.name, function () {
				return others.map(function (other) { return jumpTo(node, other); });
			}));
		}

		return also;
	}

	// A button that opens the tree at another place of the same term.
	function jumpTo(node, other) {
		var jump = document.createElement("button");
		jump.type = "button";
		jump.className = "link";
		jump.textContent = other;
		jump.title = "Show " + node.name + " at " + other;
		jump.addEventListener("click", function () {
			nav.step();
			reveal(other);
		});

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
			showFailure(error, "What Is Under " + number, function () { flip(number); });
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
			"A term with no Open In menu, such as Respiratory Tract Diseases, has no place under C04 Neoplasms. It is here to show what sits around a cancer term; the other pages are only for cancer terms.",
		]);
	}

	// ---- Radial tree ----

	function refreshRadial() {
		var branch = state.branch;

		if (state.branchBody && state.branchBody.root.tree_number === branch) {
			radial.redraw();
			return;
		}

		radial.load(function () { return api.treeBranch(branch, MAX_PLACES); }, function (body) { state.branchBody = body; });
	}

	// A place that was clicked, {ui, tree_number}, with branch in the middle. Its term
	// is marked too, if it is a cancer term: the other pages show no others.
	async function visit(place, branch) {
		var number = place.tree_number;

		nav.step();
		state.branch = branch;
		state.branchPicked = number === branch ? null : number;
		openTab();

		try {
			var body = await api.treeLocations(place.ui);
		} catch (error) {
			return; // The branch is shown all the same.
		}

		// Another place was clicked in the meantime.
		if (state.branch !== branch || state.branchPicked !== (number === branch ? null : number)) {
			return;
		}

		var numbers = body.locations.map(function (location) { return location.tree_number; });

		if (!numbers.some(function (one) { return topOf(one) === ROOT; })) {
			return;
		}

		picker.show({ui: place.ui, name: body.name}, {step: false});
		panel.show(elements.message, null);

		if (await openTo(number, function () { visit(place, branch); })) {
			state.highlight = new Set(numbers);
			state.at = number;
			render();
			openTab();
		}
	}

	// Shows a place among the ones beside it, under the place above.
	function showBranchOf(number) {
		state.branch = parentOf(number) || number;
		state.branchPicked = number === state.branch ? null : number;
		openTab();
	}

	// The branch as the chart takes it: each place with the ones under it.
	function branchTree(body) {
		var items = {};

		[body.root].concat(body.places).forEach(function (place) {
			items[place.tree_number] = {
				id: place.tree_number,
				name: place.name,
				value: place.papers,
				zoomable: place.child_count > 0,
				rows: [
					{name: "Tree Number", value: place.tree_number},
					{name: "Papers", value: util.formatNumber(place.papers)},
					{name: "Places Directly Under It", value: place.child_count ? util.formatNumber(place.child_count) : "None"},
				],
				children: [],
			};
		});

		body.places.forEach(function (place) {
			items[parentOf(place.tree_number)].children.push(items[place.tree_number]);
		});

		var root = items[body.root.tree_number];
		root.lines = [papersText(body.root.papers)];

		return root;
	}

	function papersText(papers) {
		return util.formatNumber(papers) + (papers === 1 ? " paper" : " papers");
	}

	function renderRadial() {
		var body = state.branchBody;
		var above = body.ancestors[body.ancestors.length - 1];

		elements.radialHome.hidden = body.root.tree_number === ROOT;
		renderBreadcrumb(body);
		renderRadialPicked(body);

		var levels = radialTreeChart.draw(elements.radialChart, branchTree(body), {
			onSelect: function (item) {
				var place = body.places.find(function (one) { return one.tree_number === item.id; });
				visit(place, item.zoomable ? item.id : state.branch);
			},
			onUp: above ? function () { visit(above, above.tree_number); } : null,
			selected: state.branchPicked,
			highlight: state.highlight,
			label: "The places under " + body.root.name + " in the MeSH tree, on a ring for each level",
		});

		panel.notes(elements.radialNotes, [
			body.total
				? "There " + (body.total === 1 ? "is 1 place" : "are " + util.formatNumber(body.total) + " places") + " under " + body.root.name +
					", on " + (body.total_levels === 1 ? "one level" : body.total_levels + " levels") + "." +
					(levels < body.total_levels ? " The rings show the first " + (levels === 1 ? "one" : levels) + ", as many as fit." : "")
				: "Nothing sits under " + body.root.name + ".",
			"Each ring is one level further down the tree. Teal dots, marked ›, have places under them: click one to put it in the middle, and click the middle to go back up. Gray dots have none. A chosen term is orange.",
			"A dot's area grows with the papers indexed with the term or anything below any of its places, over all years, as in the outline. The smallest dots are drawn a little larger so they can be seen.",
			"A term can sit in more than one place, so it can appear more than once. Click it to see its other places.",
		]);
	}

	function renderBreadcrumb(body) {
		var list = document.createElement("ol");

		body.ancestors.forEach(function (place) {
			var entry = document.createElement("li");
			var button = document.createElement("button");

			button.type = "button";
			button.className = "link";
			button.textContent = place.name;
			button.addEventListener("click", function () { visit(place, place.tree_number); });
			entry.appendChild(button);
			list.appendChild(entry);
		});

		var current = document.createElement("li");
		current.setAttribute("aria-current", "page");
		current.textContent = body.root.name;
		list.appendChild(current);

		elements.radialBreadcrumb.innerHTML = "";
		elements.radialBreadcrumb.appendChild(list);
	}

	// The term picked, or else the one in the middle: its papers, pages, and other places.
	function renderRadialPicked(body) {
		var place = body.places.filter(function (item) { return item.tree_number === state.branchPicked; })[0] || body.root;
		var name = document.createElement("strong");

		name.textContent = place.name;
		elements.radialPicked.innerHTML = "";
		elements.radialPicked.appendChild(name);

		var links = openIn(place);

		if (links) {
			elements.radialPicked.appendChild(links);
		}

		elements.radialPicked.appendChild(document.createTextNode(papersText(place.papers)));

		var also = alsoAt(place);

		if (also) {
			elements.radialPicked.appendChild(also);
		}
	}

	// ---- Address bar ----

	function writeAddress() {
		var params = new URLSearchParams();

		picker.write(params);

		if (state.at) {
			params.set("at", state.at);
		}

		if (tabs.current() === "radial") {
			params.set("tab", "radial");
			params.set("branch", state.branch); // Without this it would be the term's own.
		}

		nav.writeAddress(params);
		nav.render(elements.nav, "tree");
	}

	function showMessage(kind, text) {
		panel.show(elements.message, {kind: kind, text: text});
	}

	function showFailure(error, label, retry) {
		var message = panel.describe(error, {label: label, data: "MeSH Data"});

		if (message.canRetry) {
			message.action = {label: "Try Again", run: function () {
				panel.show(elements.message, null);
				retry();
			}};
		}

		panel.show(elements.message, message);
	}

	addressTerms.check(elements.message, start, {anyTerm: true});
})();
