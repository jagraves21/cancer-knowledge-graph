/*
 * Parts of the page layout that need a script.
 *
 *   layout.tabs(list, onChange)       the buttons of a role="tablist" element, each with
 *                                     data-tab and aria-controls: {current(), show(id)};
 *                                     onChange(id) is called when another tab is opened
 *   layout.filters()                  folds every .filters element behind a Filters button
 *                                     on a small screen; returns update(), to call after the
 *                                     page sets its controls
 *   layout.turnOff(control, reason)   turns off a checkbox that what is shown has no use for,
 *                                     keeping its setting, with the reason as its tooltip;
 *                                     without a reason, turns it back on
 *   layout.menuButton(text, name, build)  a button that opens a small menu; build() returns
 *                                     its links and buttons, and name is for screen readers
 *   layout.warnAt(element, text)      a warning beside what was clicked, so it is in view: it
 *                                     goes away on the next click or scroll, or by itself
 *   layout.scrollToSection(id)        brings a .panel on show into view, for a link that ends
 *                                     with #id, and keeps it there while the page loads
 *
 * Every .table-wrap and .scroll-x element also gets the class more-right
 * while there is more of it to scroll to, which style.css fades out.
 */

var layout = (function () {
	// ---- Tabs ----

	function tabs(list, onChange) {
		var buttons = Array.from(list.querySelectorAll('[role="tab"]'));
		var current = null;

		function show(id) {
			var known = buttons.some(function (button) { return button.dataset.tab === id; });
			id = known ? id : buttons[0].dataset.tab;

			buttons.forEach(function (button) {
				var chosen = button.dataset.tab === id;

				button.setAttribute("aria-selected", chosen ? "true" : "false");
				button.tabIndex = chosen ? 0 : -1;
				document.getElementById(button.getAttribute("aria-controls")).hidden = !chosen;

				if (chosen) {
					keepInView(list, button);
				}
			});

			if (id !== current) {
				current = id;
				onChange(id);
			}
		}

		buttons.forEach(function (button, index) {
			button.addEventListener("click", function () { show(button.dataset.tab); });

			button.addEventListener("keydown", function (event) {
				var step = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: buttons.length - 1}[event.key];

				if (step === undefined) {
					return;
				}

				event.preventDefault();
				var next = buttons[(step + buttons.length) % buttons.length];
				show(next.dataset.tab);
				next.focus();
			});
		});

		return {
			current: function () { return current; },
			show: show,
		};
	}

	// Scrolls a sideways list, and only it, until the item is in the middle.
	function keepInView(list, item) {
		list.scrollLeft = item.offsetLeft - list.offsetLeft - (list.clientWidth - item.offsetWidth) / 2;
	}

	// ---- Links to a section ----

	// Brings a section into view, and keeps it there while the sections on show
	// load and grow, until the reader moves.
	function scrollToSection(id) {
		var roots = Array.from(document.querySelectorAll(".panel")).filter(function (root) { return !root.closest("[hidden]"); });
		var target = roots.find(function (root) { return root.id === id; });

		if (!target) {
			return;
		}

		var moves = ["wheel", "touchstart", "pointerdown", "keydown"];
		var observer = new MutationObserver(follow);

		function stop() {
			observer.disconnect();
			moves.forEach(function (name) { window.removeEventListener(name, stop); });
		}

		function follow() {
			target.scrollIntoView({block: "start"});

			if (!roots.some(function (root) { return root.dataset.state === "loading"; })) {
				stop();
			}
		}

		moves.forEach(function (name) { window.addEventListener(name, stop, {passive: true}); });
		roots.forEach(function (root) { observer.observe(root, {attributes: true, attributeFilter: ["data-state"]}); });
		follow();
	}

	// ---- Filters ----

	function isChanged(control) {
		if (control.disabled || control.closest("[hidden]")) {
			return false;
		}

		if (control.type === "checkbox") {
			return control.checked !== control.defaultChecked;
		}

		if (control.tagName === "SELECT") {
			return control.selectedIndex !== 0;
		}

		return control.value !== "";
	}

	function filters() {
		var updates = Array.from(document.querySelectorAll(".filters")).map(function (box, index) {
			var button = document.createElement("button");

			box.id = box.id || "filters-" + index;
			button.type = "button";
			button.className = "button filters-button";
			button.setAttribute("aria-controls", box.id);
			button.setAttribute("aria-expanded", "false");
			box.parentNode.insertBefore(button, box);

			function update() {
				var changed = Array.from(box.querySelectorAll("input, select")).filter(isChanged).length;
				button.textContent = "Filters" + (changed ? " (" + changed + ")" : "");
			}

			button.addEventListener("click", function () {
				var open = box.classList.toggle("open");
				button.setAttribute("aria-expanded", open ? "true" : "false");
			});
			box.addEventListener("change", update);
			update();

			return update;
		});

		return function () {
			updates.forEach(function (update) { update(); });
		};
	}

	function turnOff(control, reason) {
		var label = control.closest("label");

		if (label.dataset.title === undefined) {
			label.dataset.title = label.title;
		}

		control.disabled = Boolean(reason);
		label.title = reason || label.dataset.title;
	}

	// ---- Menus ----

	// One menu for the page, outside the tables, whose scrolling would cut it off.
	var menu = null;
	var opener = null;

	function closeMenu(returnFocus) {
		if (!opener) {
			return;
		}

		var button = opener;

		opener = null;
		menu.hidden = true;
		button.setAttribute("aria-expanded", "false");

		if (returnFocus) {
			button.focus();
		}
	}

	function makeMenu() {
		menu = document.createElement("div");
		menu.className = "menu";
		menu.hidden = true;
		document.body.appendChild(menu);

		menu.addEventListener("click", function () { closeMenu(false); });

		menu.addEventListener("keydown", function (event) {
			var items = Array.from(menu.children);
			var index = items.indexOf(document.activeElement);

			if (event.key === "Escape" || event.key === "Tab") {
				event.preventDefault();
				closeMenu(true);
			} else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
				event.preventDefault();
				items[(index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length].focus();
			}
		});

		document.addEventListener("pointerdown", function (event) {
			if (opener && !menu.contains(event.target) && !opener.contains(event.target)) {
				closeMenu(false);
			}
		});

		// The menu does not move with what is under it.
		window.addEventListener("scroll", function (event) {
			if (event.target !== menu) {
				closeMenu(false);
			}
		}, true);
		window.addEventListener("resize", function () { closeMenu(false); });
	}

	function openMenu(button, items) {
		if (!menu) {
			makeMenu();
		}

		closeMenu(false);
		menu.innerHTML = "";
		items.forEach(function (item) { menu.appendChild(item); });
		menu.hidden = false;

		placeBy(menu, button.getBoundingClientRect(), 4);

		opener = button;
		button.setAttribute("aria-expanded", "true");
		items[0].focus({preventScroll: true});
	}

	function menuButton(text, name, build) {
		var button = document.createElement("button");

		button.type = "button";
		button.className = "menu-button";
		button.textContent = text;
		button.setAttribute("aria-label", name);
		button.setAttribute("aria-haspopup", "true");
		button.setAttribute("aria-expanded", "false");
		button.addEventListener("click", function () {
			if (opener === button) {
				closeMenu(false);
			} else {
				openMenu(button, build());
			}
		});

		return button;
	}

	// ---- Warnings beside what was clicked ----

	var WARNING_MS = 8000;
	var warning = null;
	var warningTimer = null;
	var warned = null; // what the warning is beside, {element, top}

	function closeWarning() {
		clearTimeout(warningTimer);
		warning.hidden = true;
	}

	function makeWarning() {
		warning = document.createElement("div");
		warning.className = "warning-at";
		warning.setAttribute("role", "alert");
		document.body.appendChild(warning);

		document.addEventListener("pointerdown", closeWarning);
		document.addEventListener("keydown", closeWarning, true);
		window.addEventListener("resize", closeWarning);

		// The scroll that brought a click into view can end after it, so only a real move counts.
		window.addEventListener("scroll", function () {
			if (!warning.hidden && Math.abs(warned.element.getBoundingClientRect().top - warned.top) > 2) {
				closeWarning();
			}
		}, true);
	}

	function warnAt(element, text) {
		if (!warning) {
			makeWarning();
		}

		closeWarning();
		panel.show(warning, {kind: "warning", text: text});
		warning.hidden = false;
		warned = {element: element, top: element.getBoundingClientRect().top};
		placeBy(warning, element.getBoundingClientRect(), 10);
		warningTimer = setTimeout(closeWarning, WARNING_MS);
	}

	// Puts a fixed box under a place on the screen, or over it when there is no room.
	function placeBy(box, place, gap) {
		var below = place.bottom + gap + box.offsetHeight <= window.innerHeight;

		box.style.top = Math.max(8, below ? place.bottom + gap : place.top - gap - box.offsetHeight) + "px";
		box.style.left = Math.max(8, Math.min(place.left, window.innerWidth - box.offsetWidth - 8)) + "px";
	}

	// ---- Edges of what scrolls sideways ----

	function watchEdges(element) {
		function update() {
			element.classList.toggle("more-right", element.scrollLeft + element.clientWidth < element.scrollWidth - 2);
		}

		element.addEventListener("scroll", update, {passive: true});
		new ResizeObserver(update).observe(element);
		new MutationObserver(update).observe(element, {childList: true});
		update();
	}

	document.querySelectorAll(".table-wrap, .scroll-x").forEach(watchEdges);

	return {
		filters: filters,
		keepInView: keepInView,
		menuButton: menuButton,
		scrollToSection: scrollToSection,
		tabs: tabs,
		turnOff: turnOff,
		warnAt: warnAt,
		watchEdges: watchEdges,
	};
})();
