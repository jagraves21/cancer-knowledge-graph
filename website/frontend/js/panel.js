/*
 * What a section shows while it loads, when it fails, and when it has
 * nothing to show, so that every page says it the same way.
 *
 *   panel.show(element, message)     put a message (or null for none) in an element:
 *                                    {kind, title, text, details, action: {label, run}},
 *                                    where kind is "error", "warning", "info" or "loading"
 *   panel.describe(error, options)   the message for a failed request; options are
 *                                    {label, data}, as below
 *   panel.notes(element, notes, warnings)
 *                                    the first note, the rest under "How to Read This", and
 *                                    then the warnings about the data ({text}, from cautions.js),
 *                                    if any, under "Data Warnings"
 *
 *   var section = panel.create(root, {
 *       label,     // what it loads, as in "Loading Papers…" and "Could Not Load Papers"
 *       data,      // the data it needs, as in "NIH Funding Data Is Not Available"
 *       render(),  // draws the section; called once the data is in, and by redraw
 *       group,     // a panel.group that shares one notice when the data is missing
 *       onError(), // after a request fails
 *   });
 *
 *   section.load(start, done)  runs start() (a promise) and passes its answer to done,
 *                              then draws; an older load can never overwrite a newer one
 *   section.redraw()           draws again, unless it is loading or has nothing loaded
 *   section.fail(error)        shows a failed request in place of the section
 *   section.empty(text)        says why there is nothing to show, in place of the section
 *   section.warn(text)         adds a warning above what is shown, until it is drawn again
 *   section.setChart(shown)    whether there is a chart to switch to, or only a table
 *
 * The root holds a .panel-head, maybe .options, and a .panel-body. A
 * body with both a .view-chart and a .view-table gets a Chart / Table
 * switch in the head. While a section loads for the first time a spinner
 * takes the place of its body; after that the old body stays, faded,
 * with the spinner over it. render can call empty or warn.
 */

var panel = (function () {
	var ICONS = {
		error: '<circle cx="10" cy="10" r="9"/><path d="M10 5.5v5.5M10 14.2v.3"/>',
		warning: '<path d="M10 2 19 17.5H1Z"/><path d="M10 8v4.5M10 15v.2"/>',
		info: '<circle cx="10" cy="10" r="9"/><path d="M10 9v5.5M10 5.6v.3"/>',
	};

	function make(tag, className, text) {
		var element = document.createElement(tag);

		if (className) {
			element.className = className;
		}

		if (text) {
			element.textContent = text;
		}

		return element;
	}

	// ---- Messages ----

	function spinner(text) {
		var box = make("div", "loading");
		var ring = make("span", "spinner");

		ring.setAttribute("aria-hidden", "true");
		box.appendChild(ring);
		box.appendChild(make("span", "", text));

		return box;
	}

	function callout(message) {
		var box = make("div", "callout " + message.kind);
		var icon = make("span", "callout-icon");
		var body = make("div", "callout-body");

		// An error interrupts a screen reader; the rest waits its turn.
		if (message.kind === "error") {
			box.setAttribute("role", "alert");
		}

		icon.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true">' + ICONS[message.kind] + "</svg>";
		box.appendChild(icon);

		if (message.title) {
			body.appendChild(make("p", "callout-title", message.title));
		}

		if (message.text) {
			body.appendChild(make("p", "", message.text));
		}

		if (message.details) {
			var details = make("details");
			details.appendChild(make("summary", "", "Details"));
			details.appendChild(make("code", "", message.details));
			body.appendChild(details);
		}

		if (message.action) {
			var button = make("button", "button", message.action.label);
			button.type = "button";
			button.addEventListener("click", message.action.run);
			body.appendChild(button);
		}

		box.appendChild(body);

		return box;
	}

	function show(element, message) {
		element.innerHTML = "";

		if (message) {
			element.appendChild(message.kind === "loading" ? spinner(message.text) : callout(message));
		}
	}

	// Errors from api.js carry the HTTP status, or 0 when the server did not answer.
	function describe(error, options) {
		var details = error.detail || error.message;

		if (error.status === 503) {
			return {
				kind: "warning",
				title: (options.data || "The Data") + " Is Not Available",
				text: "The server could not open the database this comes from. The rest of the website still works.",
				details: details,
			};
		}

		var message = {kind: "error", title: "Could Not Load " + options.label, details: details};

		if (error.status === 0) {
			message.text = "The website could not reach its server. Check that it is running, then try again.";
			message.canRetry = true;
		} else if (error.status >= 400 && error.status < 500) {
			message.text = "The server could not answer for the term or options chosen.";
		} else {
			message.text = "Something went wrong while answering.";
			message.canRetry = true;
		}

		return message;
	}

	// ---- Notes under a chart ----

	function notes(element, list, warnings) {
		// Changing an option draws the notes again: leave open what was open.
		var open = Array.from(element.querySelectorAll("details[open]"), function (details) { return details.className; });

		element.innerHTML = "";

		if (list.length) {
			element.appendChild(make("p", "", list[0]));
		}

		fold("how-to-read", "How to Read This", list.slice(1));

		if (warnings) {
			fold("data-warnings", "Data Warnings (" + warnings.length + ")", warnings.map(function (warning) { return warning.text; }));
		}

		function fold(className, title, texts) {
			if (!texts.length) {
				return;
			}

			var details = make("details", className);
			var items = make("ul");

			details.open = open.includes(className);
			details.appendChild(make("summary", "", title));
			texts.forEach(function (text) { items.appendChild(make("li", "", text)); });
			details.appendChild(items);
			element.appendChild(details);
		}
	}

	// ---- Sections that need the same data ----

	// When the data is missing, one notice at the top takes the place of every section in root.
	function group(root) {
		var notice = make("div", "group-notice");
		notice.setAttribute("aria-live", "polite");
		root.insertBefore(notice, root.firstChild);

		return {
			setMissing: function (message) {
				root.classList.toggle("missing", Boolean(message));
				show(notice, message);
			},
		};
	}

	// ---- One section ----

	function create(root, options) {
		var body = root.querySelector(".panel-body");
		var stage = make("div", "panel-stage");
		var status = make("div", "panel-status");
		var warning = make("div", "panel-warning");
		var viewSwitch = null;
		var loadNumber = 0;
		var busy = false;
		var loaded = false;
		var last = null; // the arguments of the last load, to try again

		status.setAttribute("aria-live", "polite");
		body.parentNode.insertBefore(stage, body);
		stage.appendChild(status);
		stage.appendChild(warning);
		stage.appendChild(body);
		root.dataset.state = "idle";

		if (body.querySelector(".view-chart") && body.querySelector(".view-table")) {
			addSwitch();
		}

		function addSwitch() {
			var box = make("div", "switch");
			box.setAttribute("role", "group");
			box.setAttribute("aria-label", "Show as");

			["chart", "table"].forEach(function (view) {
				var button = make("button", "", view === "chart" ? "Chart" : "Table");
				button.type = "button";
				button.dataset.view = view;
				button.addEventListener("click", function () {
					setView(view);
					redraw(); // A chart cannot be drawn while it is hidden.
				});
				box.appendChild(button);
			});

			root.querySelector(".panel-head").appendChild(box);
			viewSwitch = box;
			setView("chart");
		}

		function setView(view) {
			root.dataset.view = view;

			viewSwitch.querySelectorAll("button").forEach(function (button) {
				button.setAttribute("aria-pressed", button.dataset.view === view ? "true" : "false");
			});
		}

		function setState(name, message) {
			root.dataset.state = name;
			root.setAttribute("aria-busy", name === "loading" || name === "refreshing" ? "true" : "false");
			show(status, message || null);
			show(warning, null);
		}

		function draw() {
			setState("ready");

			// Charts empty themselves before drawing. The panel keeps its height
			// meanwhile, or the page would get shorter and lose its scroll position.
			stage.style.minHeight = stage.offsetHeight + "px";

			try {
				options.render();
			} finally {
				stage.style.minHeight = "";
			}
		}

		async function load(start, done) {
			var number = ++loadNumber;

			last = [start, done];
			busy = true;
			setState(root.dataset.state === "ready" || root.dataset.state === "refreshing" ? "refreshing" : "loading", {
				kind: "loading",
				text: "Loading " + options.label + "…",
			});

			try {
				var answer = await start();
			} catch (error) {
				if (number === loadNumber) {
					fail(error);
				}

				return;
			}

			if (number !== loadNumber) {
				return; // An older request that arrived late.
			}

			busy = false;
			loaded = true;
			done(answer);

			if (options.group) {
				options.group.setMissing(null);
			}

			draw();
		}

		function fail(error) {
			busy = false;
			loaded = false;

			var message = describe(error, options);

			if (message.canRetry && last) {
				message.action = {label: "Try Again", run: function () { load(last[0], last[1]); }};
			}

			if (error.status === 503 && options.group) {
				options.group.setMissing(message);
			}

			setState(error.status === 503 ? "missing" : "failed", message);

			if (options.onError) {
				options.onError(error);
			}
		}

		function redraw() {
			if (loaded && !busy) {
				draw();
			}
		}

		return {
			load: load,
			redraw: redraw,
			fail: fail,
			empty: function (text) { setState("empty", {kind: "info", text: text}); },
			warn: function (text) { warning.appendChild(callout({kind: "warning", text: text})); },
			setChart: function (shown) {
				if (viewSwitch.hidden === shown) {
					viewSwitch.hidden = !shown;
					setView(shown ? "chart" : "table");
				}
			},
		};
	}

	return {
		create: create,
		describe: describe,
		group: group,
		notes: notes,
		show: show,
		spinner: spinner,
	};
})();
