/*
 * A radial tidy tree, drawn with D3 (https://d3js.org) and chartParts
 * (shared.js): the root in the middle, and each level under it on a ring
 * further out, so every item on a ring is equally deep.
 *
 *   radialTreeChart.draw(container, root, options)
 *
 * root is {id, name, value, lines, children}, and each item under it is
 * {id, name, value, rows, zoomable, children}: value sets the area of its
 * dot, rows are the tooltip rows [{name, value}], and zoomable marks an
 * item with items of its own, whether or not they are drawn.
 *
 * options:
 *   onSelect(item)  called when an item is clicked, or chosen with Enter
 *   onUp()          called when the middle is clicked; without it, the
 *                   middle is not a button
 *   selected        the id of the item to outline
 *   highlight       a Set of ids to mark
 *   label           what the chart shows, for screen readers
 *
 * It draws as many levels as leave room between the rings for names, and
 * returns that number.
 */

var radialTreeChart = (function () {
	var MIDDLE = 58; // The radius of the middle.
	var RING_GAP = 88; // The least room between two rings.
	var LABEL_WIDTH = 180; // The most room for the names around the outside,
	var NARROW_WIDTH = 120; // and with three rings or more, where they wrap.
	var MAX_DOT = 7;
	var MAX_LINES = 3;

	// The tree down to a number of levels.
	function cut(item, levels) {
		return {item: item, children: levels > 0 ? (item.children || []).map(function (child) { return cut(child, levels - 1); }) : []};
	}

	function draw(container, root, options) {
		options = options || {};

		var hadFocus = container.contains(document.activeElement);
		container.innerHTML = "";

		if (!container.clientWidth) {
			return 0;
		}

		var width = container.clientWidth;
		var height = container.clientHeight;
		var half = Math.min(width, height) / 2 - 4;
		var radius = half - Math.min(LABEL_WIDTH, half * 0.45);
		var levels = Math.max(1, Math.floor((radius - MIDDLE) / RING_GAP));
		var wide = half - NARROW_WIDTH;
		var more = Math.floor((wide - MIDDLE) / RING_GAP);
		var data = d3.hierarchy(cut(root, more));

		// Another ring takes room from the outside names, so they have to fit on two lines.
		if (more > levels && data.height > levels && 2 * Math.PI * wide / data.leaves().length >= 2 * chartParts.LINE_HEIGHT) {
			radius = wide;
		} else {
			data = d3.hierarchy(cut(root, levels));
		}

		levels = data.height;

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "group")
			.attr("aria-label", options.label || "Radial tree");
		var plot = svg.append("g").attr("transform", "translate(" + width / 2 + "," + height / 2 + ")");
		var frame = {container: container, svg: svg, margin: {top: 0, left: 0}, width: width};

		function ring(depth) {
			return depth === 0 ? 0 : MIDDLE + (radius - MIDDLE) * depth / levels;
		}

		d3.tree()
			.size([2 * Math.PI, 1])
			.separation(function (a, b) {
				// The first ring is the shortest, so its names need more of the circle.
				return a.depth === 1 && levels > 1 ? 2.5 : (a.parent === b.parent ? 1 : 1.6) / a.depth;
			})(data);
		data.each(function (d) { d.y = ring(d.depth); });

		// How many lines of a name fit before they reach the next one on the ring.
		var lines = new Map();

		d3.group(data.descendants().slice(1), function (d) { return d.depth; }).forEach(function (level) {
			level.forEach(function (d, i) {
				var before = level[(i + level.length - 1) % level.length];
				var after = level[(i + 1) % level.length];
				var space = level.length === 1 ? Math.PI : Math.min(
					(d.x - before.x + 2 * Math.PI) % (2 * Math.PI),
					(after.x - d.x + 2 * Math.PI) % (2 * Math.PI)
				);
				// A name that reads inward has less room than its dot does.
				var distance = d.children ? d.y - RING_GAP / 2 : d.y;
				lines.set(d, Math.max(1, Math.min(MAX_LINES, Math.floor(space * distance / chartParts.LINE_HEIGHT))));
			});
		});

		plot.append("g")
			.attr("class", "links")
			.selectAll("path")
			.data(data.links())
			.join("path")
			.attr("d", d3.linkRadial().angle(function (d) { return d.x; }).radius(function (d) { return d.y; }));

		var items = data.descendants().slice(1);
		var size = d3.scaleSqrt()
			.domain([0, d3.max(items, function (d) { return d.data.item.value; }) || 1])
			.range([2.5, MAX_DOT]);

		var nodes = plot.selectAll("g.node")
			.data(items)
			.join("g")
			.attr("class", function (d) {
				var item = d.data.item;
				return "node" + (item.zoomable ? " zoomable" : "") +
					(options.highlight && options.highlight.has(item.id) ? " highlight" : "") +
					(item.id === options.selected ? " selected" : "");
			})
			.attr("transform", function (d) { return "rotate(" + (d.x * 180 / Math.PI - 90) + ") translate(" + d.y + ",0)"; })
			.attr("tabindex", options.onSelect ? 0 : null)
			.attr("role", options.onSelect ? "button" : null)
			.attr("aria-label", function (d) {
				return [d.data.item.name].concat((d.data.item.rows || []).map(function (r) { return r.name + ": " + r.value; })).join(", ");
			});

		nodes.append("circle").attr("r", function (d) { return size(d.data.item.value); });

		// Names read outward past the last item of a line, and inward where there are more after it.
		nodes.append("text").each(function (d) {
			var text = d3.select(this);
			var name = d.data.item.name + (d.data.item.zoomable ? "\u00a0›" : "");
			var right = d.x < Math.PI;
			var outward = !d.children;
			var offset = size(d.data.item.value) + 4;

			text.attr("text-anchor", right === outward ? "start" : "end");

			// The last ring's names have the space around the chart, and the others' the gap to the next ring.
			var room = outward
				? (d.depth === levels ? half : ring(d.depth + 1) - 8) - d.y - offset
				: d.y - (d.depth === 1 ? MIDDLE : ring(d.depth - 1) + 4) - offset;
			var wrapped = chartParts.wrap(text, name, room, lines.get(d));

			if (wrapped) {
				chartParts.writeLines(text, wrapped);
			} else {
				text.text(name).attr("dy", "0.35em").call(chartParts.fit, room);
			}

			text.attr("transform", (right ? "" : "rotate(180) ") + "translate(" + (right === outward ? offset : -offset) + ",0)");
		});

		chartParts.middle(plot, root, MIDDLE, options, hadFocus);

		var tooltip = chartParts.tooltip(frame);

		function show(event, d) {
			var rows = (d.data.item.rows || []).map(function (r) { return {name: r.name, color: null, value: r.value}; });
			tooltip.show(d.data.item.name, rows, width / 2 + d.y * Math.sin(d.x), height / 2 - d.y * Math.cos(d.x));
		}

		chartParts.hover(nodes, container, show, tooltip.hide)
			.on("focus", show)
			.on("blur", tooltip.hide);

		if (options.onSelect) {
			chartParts.onChosen(nodes, function (d) { options.onSelect(d.data.item); });
		}

		return levels;
	}

	return {
		draw: draw,
	};
})();
