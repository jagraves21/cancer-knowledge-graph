/*
 * A sunburst of a few levels of a tree, drawn with D3 (https://d3js.org)
 * and chartParts (shared.js): the root is the circle in the middle, its
 * items are the first ring, their items the next, and so on outward.
 *
 *   sunburstChart.draw(container, root, options)
 *
 * root is {id, name, lines, children}, and each child is {id, name, value,
 * color, rows, zoomable, children}: id is its place in the tree, value > 0
 * sets its width, rows are the tooltip rows [{name, value}], and zoomable
 * marks an item with items of its own, whether or not they are drawn.
 *
 * Items share out the width of the item inside them by value. When their
 * values add up to less than its value, the rest is left blank; when they
 * add up to more, as items that overlap can, they are drawn narrower.
 *
 * options:
 *   onSelect(item)  called when an item is clicked, or chosen with Enter
 *   onUp()          called when the middle is clicked; without it, the
 *                   middle is not a button
 *   selected        the id of the item to outline
 *   label           what the chart shows, for screen readers
 *
 * Drawing another root of the same tree in the same container moves the
 * rings from the old view to the new one. Text is dark or light, whichever
 * reads better on the item's color.
 */

var sunburstChart = (function () {
	var FULL = 2 * Math.PI;
	var RINGS = 3;
	var NARROW_RINGS = 2; // On a phone, more rings would leave no room for names.
	var MIDDLE = 0.76; // The radius of the middle, against the width of a ring.
	var LINE_HEIGHT = 13;
	var MAX_LINES = 3;
	var MOVE_MS = 600;

	var drawn = new WeakMap(); // container -> {root, places} of its last drawing

	// The items to draw, each {item, depth, x0, x1}, with x an angle and depth 1 the first ring.
	function layOut(root, rings) {
		var places = [{item: root, depth: 0, x0: 0, x1: FULL}];

		function addItems(place) {
			if (place.depth === rings) {
				return;
			}

			var items = (place.item.children || [])
				.filter(function (item) { return item.value > 0; })
				.sort(function (a, b) { return b.value - a.value; });
			var whole = Math.max(d3.sum(items, function (item) { return item.value; }), place.item.value || 0);
			var x = place.x0;

			items.forEach(function (item) {
				var width = (place.x1 - place.x0) * item.value / whole;
				var next = {item: item, depth: place.depth + 1, x0: x, x1: x + width};

				x += width;
				places.push(next);
				addItems(next);
			});
		}

		addItems(places[0]);
		return places;
	}

	function byId(places) {
		return new Map(places.map(function (place) { return [place.item.id, place]; }));
	}

	// Where each place is as seen from another: that one's width becomes the full circle.
	function seenFrom(place, from) {
		function angle(x) {
			return Math.max(0, Math.min(1, (x - from.x0) / (from.x1 - from.x0))) * FULL;
		}

		return {x0: angle(place.x0), x1: angle(place.x1), depth: place.depth - from.depth};
	}

	// Where each place is as seen from the root inside it, the opposite of seenFrom.
	function seenInside(place, from) {
		var scale = (from.x1 - from.x0) / FULL;

		return {x0: from.x0 + place.x0 * scale, x1: from.x0 + place.x1 * scale, depth: place.depth + from.depth};
	}

	// Where the rings start their move from: a function of a place, or null for no move.
	function moveFrom(before, root, places) {
		if (!before || before.root === root.id || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
			return null;
		}

		var zoomedIn = byId(before.places).get(root.id);
		var zoomedOut = byId(places).get(before.root);

		if (zoomedIn) {
			return function (place) { return seenInside(place, zoomedIn); };
		}

		if (zoomedOut) {
			return function (place) { return seenFrom(place, zoomedOut); };
		}

		return null;
	}

	// Splits a name into lines that fit a width, or null when it takes more lines than there is room for.
	function wrap(text, name, width, maxLines) {
		var lines = [];
		var words = name.split(" ");
		var line = "";

		function fits(candidate) {
			text.text(candidate);
			return text.node().getComputedTextLength() <= width;
		}

		for (var i = 0; i < words.length; i++) {
			var longer = line ? line + " " + words[i] : words[i];

			if (fits(longer)) {
				line = longer;
			} else if (line && fits(words[i])) {
				lines.push(line);
				line = words[i];
			} else {
				return null;
			}
		}

		lines.push(line);
		return lines.length <= maxLines ? lines : null;
	}

	function writeLines(text, lines, className) {
		text.text("");
		lines.forEach(function (line, i) {
			text.append("tspan")
				.attr("class", className ? className(i) : null)
				.attr("x", 0)
				.attr("y", (i - (lines.length - 1) / 2) * LINE_HEIGHT)
				.attr("dy", "0.35em")
				.text(line);
		});
	}

	function draw(container, root, options) {
		options = options || {};

		var before = drawn.get(container);
		var hadFocus = container.contains(document.activeElement);
		container.innerHTML = "";

		if (!container.clientWidth) {
			return;
		}

		var width = container.clientWidth;
		var height = container.clientHeight;
		var rings = chartParts.isNarrow(container) ? NARROW_RINGS : RINGS;
		var radius = Math.min(width, height) / 2 - 2;
		var ring = radius / (rings + MIDDLE);
		var places = layOut(root, rings);

		drawn.set(container, {root: root.id, places: places});

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "group")
			.attr("aria-label", options.label || "Sunburst");
		var frame = {container: container, svg: svg, margin: {top: 0, left: 0}, width: width};
		var plot = svg.append("g").attr("transform", "translate(" + width / 2 + "," + height / 2 + ")");

		// The inner edge of a depth; the middle is depth 0.
		function edge(depth) {
			return depth <= 0 ? 0 : Math.min(radius, ring * (depth - 1 + MIDDLE));
		}

		var arc = d3.arc()
			.startAngle(function (d) { return d.x0; })
			.endAngle(function (d) { return d.x1; })
			.innerRadius(function (d) { return edge(d.depth); })
			.outerRadius(function (d) { return edge(d.depth + 1); });

		var slices = plot.selectAll("g.slice")
			.data(places.slice(1))
			.join("g")
			.attr("class", function (d) {
				return "slice" + (d.item.zoomable ? " zoomable" : "") + (d.item.id === options.selected ? " selected" : "");
			})
			// Tab stops at the first ring only: zooming in reaches the others.
			.attr("tabindex", function (d) { return options.onSelect && d.depth === 1 ? 0 : null; })
			.attr("role", options.onSelect ? "button" : null)
			.attr("aria-label", function (d) {
				return [d.item.name].concat((d.item.rows || []).map(function (r) { return r.name + ": " + r.value; })).join(", ");
			});

		var paths = slices.append("path")
			.attr("fill", function (d) { return d.item.color; })
			.attr("d", arc);

		var names = slices.append("text")
			.attr("class", "slice-name")
			.attr("text-anchor", "middle")
			.attr("fill", function (d) { return chartParts.textColor(d.item.color); });

		// Names run outward from the middle where they fit, and across the slice where only that does.
		names.each(function (d) {
			var text = d3.select(this);
			var inner = edge(d.depth);
			var outer = edge(d.depth + 1);
			var middle = (inner + outer) / 2;
			var half = Math.min((d.x1 - d.x0) / 2, Math.PI / 2 - 0.01);
			var degrees = (d.x0 + d.x1) / 2 * 180 / Math.PI;
			var name = d.item.name + (d.item.zoomable ? "\u00a0›" : ""); // The mark never starts a line.
			var turn = degrees < 180 ? -90 : 90;
			var maxLines = Math.min(MAX_LINES, Math.floor((2 * half * middle - 4) / LINE_HEIGHT));
			var lines = maxLines > 0 ? wrap(text, name, ring - 10, maxLines) : null;

			// Across the slice, more lines leave less width before the corners cross its edges.
			for (var count = 1; !lines && count <= MAX_LINES; count++) {
				var top = middle + count * LINE_HEIGHT / 2;
				var bottom = middle - count * LINE_HEIGHT / 2;

				if (top < outer && bottom > inner) {
					var room = Math.min(Math.sqrt(outer * outer - top * top), Math.tan(half) * bottom);
					lines = wrap(text, name, 2 * room - 6, count);
					turn = degrees > 90 && degrees < 270 ? 180 : 0;
				}
			}

			if (!lines) {
				text.remove(); // Too small for its name; the tooltip still has it.
				return;
			}

			writeLines(text, lines);
			text.attr("transform", "rotate(" + degrees + ") translate(0," + -middle + ") rotate(" + turn + ")");
		});

		slices.filter(".selected").raise(); // So that its neighbors do not cover its outline.

		drawMiddle(plot, root, edge(1), options, hadFocus);

		var tooltip = chartParts.tooltip(frame);

		function show(event, d) {
			var rows = (d.item.rows || []).map(function (r) { return {name: r.name, color: null, value: r.value}; });
			var center = arc.centroid(d);
			tooltip.show(d.item.name, rows, width / 2 + center[0], height / 2 + center[1]);
		}

		chartParts.hover(slices, container, show, tooltip.hide)
			.on("focus", show)
			.on("blur", tooltip.hide);

		if (options.onSelect) {
			onChosen(slices, function (d) { options.onSelect(d.item); });
		}

		var from = moveFrom(before, root, places);

		if (from) {
			paths.attr("d", function (d) { return arc(from(d)); })
				.transition()
				.duration(MOVE_MS)
				.attrTween("d", function (d) {
					var between = d3.interpolateObject(from(d), {x0: d.x0, x1: d.x1, depth: d.depth});
					return function (t) { return arc(between(t)); };
				});
			slices.selectAll("text")
				.style("opacity", 0)
				.transition()
				.delay(MOVE_MS)
				.duration(150)
				.style("opacity", 1);
		}
	}

	// The root: its name and lines, and the way back up.
	function drawMiddle(plot, root, radius, options, focus) {
		var middle = plot.append("g")
			.attr("class", options.onUp ? "middle zoomable" : "middle")
			.attr("tabindex", options.onUp ? 0 : -1)
			.attr("role", options.onUp ? "button" : null)
			.attr("aria-label", options.onUp ? root.name + ", go up a level" : root.name);

		middle.append("circle").attr("r", radius - 3);

		var text = middle.append("text").attr("text-anchor", "middle").attr("class", "middle-name");
		var name = wrap(text, root.name, radius * 1.6, 3) || [chartParts.truncate(root.name, Math.floor(radius / 4))];
		var lines = name.concat(root.lines || [], options.onUp ? ["‹ Go Up"] : []);

		writeLines(text, lines, function (i) {
			return i < name.length ? "middle-name" : (options.onUp && i === lines.length - 1 ? "middle-up" : "middle-detail");
		});

		if (options.onUp) {
			onChosen(middle, options.onUp);
		}

		// Choosing an item redraws the chart, which would lose the keyboard's place.
		if (focus) {
			middle.node().focus({preventScroll: true});
		}
	}

	function onChosen(marks, choose) {
		marks
			.on("click", function (event, d) { choose(d); })
			.on("keydown", function (event, d) {
				if (event.key === "Enter" || event.key === " ") {
					event.preventDefault();
					choose(d);
				}
			});
	}

	return {
		draw: draw,
	};
})();
