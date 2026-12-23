/*
 * A scatter of terms by size and growth, drawn with D3 (https://d3js.org)
 * and chartParts (shared.js). Both axes are logarithmic: sizes span many
 * orders of magnitude, and growth is a ratio, so doubling and halving sit
 * the same distance from "no change".
 *
 *   scatterChart.draw(container, points, options)
 *
 * points is a list of {id, name, x, y, color, label, rows}: x > 0 is the
 * size, y > 0 the ratio of recent to earlier (1 is no change), label says
 * whether to write the name beside the dot, and rows are the tooltip rows
 * [{name, value}].
 *
 * On a phone fewer names are written, and a tap picks the nearest dot,
 * since the dots are smaller than a finger.
 *
 * options:
 *   xLabel, yLabel   axis titles
 *   formatX(v)       x axis tick text (default: whole numbers with commas)
 *   references       horizontal lines [{y, name}], dashed, named at the right
 *   selected         the id of the point to ring
 *   onSelect(point)  called when a dot is clicked
 *   label            what the chart shows, for screen readers
 */

var scatterChart = (function () {
	var RADIUS = 4.5;
	var LABEL_HEIGHT = 14;
	var NARROW_LABELS = 5;
	var TAP_DISTANCE = 24;

	// Percent change for a ratio: 2 is "+100%", 0.5 is "-50%", 1 is "0%".
	function formatRatio(ratio) {
		var text = d3.format("+.0%")(ratio - 1).replace("-", "−");
		// A change that rounds to nothing has no sign: "0%", not "+0%" or "−0%".
		return /^[+−]0%$/.test(text) ? "0%" : text;
	}

	// Ticks at powers of two inside the domain, so +100% and -50% are evenly spaced.
	function ratioTicks(domain) {
		var ticks = [];

		for (var power = -8; power <= 8; power++) {
			var value = Math.pow(2, power);

			if (value >= domain[0] && value <= domain[1]) {
				ticks.push(value);
			}
		}

		return ticks;
	}

	function draw(container, points, options) {
		options = options || {};
		container.innerHTML = "";

		if (!points.length || !container.clientWidth) {
			return;
		}

		var frame = chartParts.frame(container, {label: options.label || "Scatter of terms"});
		var plot = frame.plot;
		var formatX = options.formatX || d3.format(",~r");
		var references = options.references || [];

		var xExtent = d3.extent(points, function (p) { return p.x; });
		var yValues = points.map(function (p) { return p.y; }).concat(references.map(function (r) { return r.y; }));
		var yExtent = d3.extent(yValues);

		var x = d3.scaleLog()
			.domain([xExtent[0] / 1.3, xExtent[1] * 1.3])
			.range([0, frame.plotWidth]);

		// At least from half to double, so a quiet chart still reads as quiet.
		var y = d3.scaleLog()
			.domain([Math.min(0.5, yExtent[0] / 1.15), Math.max(2, yExtent[1] * 1.15)])
			.range([frame.plotHeight, 0]);

		var yTicks = ratioTicks(y.domain());

		plot.append("g")
			.attr("class", "grid")
			.call(d3.axisLeft(y).tickValues(yTicks).tickSize(-frame.plotWidth).tickFormat(""));

		plot.append("g")
			.attr("class", "axis")
			.call(d3.axisLeft(y).tickValues(yTicks).tickFormat(formatRatio).tickSizeOuter(0));

		var xTicks = x.ticks().filter(function (v) {
			var digits = v / Math.pow(10, Math.floor(Math.log10(v) + 1e-9));
			return Math.abs(digits - 1) < 1e-9 || (frame.plotWidth > 500 && (Math.abs(digits - 2) < 1e-9 || Math.abs(digits - 5) < 1e-9));
		});

		plot.append("g")
			.attr("class", "axis")
			.attr("transform", "translate(0," + frame.plotHeight + ")")
			.call(d3.axisBottom(x).tickValues(xTicks).tickFormat(formatX).tickSizeOuter(0));

		chartParts.axisTitle(frame, options.yLabel);

		frame.svg.append("text")
			.attr("class", "axis-title")
			.attr("x", frame.margin.left + frame.plotWidth / 2)
			.attr("y", frame.margin.top + frame.plotHeight + 32)
			.attr("text-anchor", "middle")
			.text(options.xLabel || "");

		// Reference names sit at the left end of their lines; dot names keep clear of them.
		var placed = [];

		references.forEach(function (reference) {
			placed.push({left: 0, right: reference.name.length * 6.2 + 8, top: y(reference.y) - 5 - LABEL_HEIGHT, bottom: y(reference.y)});

			plot.append("line")
				.attr("class", "reference-rule")
				.attr("x1", 0)
				.attr("x2", frame.plotWidth)
				.attr("y1", y(reference.y))
				.attr("y2", y(reference.y));
		});

		var tooltip = chartParts.tooltip(frame);

		// Biggest first, so small dots are drawn on top and stay clickable.
		var ordered = points.slice().sort(function (a, b) { return b.x - a.x; });

		function show(event, p) {
			tooltip.show(p.name, p.rows.map(function (r) { return {name: r.name, color: p.color, value: r.value}; }), x(p.x), y(p.y));
		}

		var dots = plot.append("g")
			.selectAll("circle")
			.data(ordered)
			.join("circle")
			.attr("class", function (p) { return p.id === options.selected ? "dot selected" : "dot"; })
			.attr("cx", function (p) { return x(p.x); })
			.attr("cy", function (p) { return y(p.y); })
			.attr("r", function (p) { return p.id === options.selected ? RADIUS + 2 : RADIUS; })
			.attr("fill", function (p) { return p.color; })
			.attr("tabindex", options.onSelect ? 0 : null)
			.attr("role", options.onSelect ? "button" : null)
			.attr("aria-label", function (p) { return p.name; })
			.on("focus", show)
			.on("blur", tooltip.hide)
			.on("keydown", function (event, p) {
				if (options.onSelect && (event.key === "Enter" || event.key === " ")) {
					event.preventDefault();
					options.onSelect(p);
				}
			});

		chartParts.hover(dots, container, show, tooltip.hide);

		if (options.onSelect) {
			frame.svg.on("click", function (event) {
				var at = d3.pointer(event, plot.node());
				var distance = function (p) { return Math.hypot(x(p.x) - at[0], y(p.y) - at[1]); };
				var nearest = d3.least(points, distance);

				if (distance(nearest) <= (event.pointerType === "mouse" ? RADIUS + 2 : TAP_DISTANCE)) {
					options.onSelect(nearest);
				}
			});
		}

		// Over the dots, so a crowd of them does not hide the name.
		references.forEach(function (reference) {
			plot.append("text")
				.attr("class", "reference-label")
				.attr("x", 4)
				.attr("y", y(reference.y) - 5)
				.text(reference.name);
		});

		addLabels(plot, points, x, y, frame, placed);
	}

	// Names beside the dots marked label, skipping any that would overlap a box in placed.
	function addLabels(plot, points, x, y, frame, placed) {
		var group = plot.append("g").attr("class", "point-labels");

		var narrow = chartParts.isNarrow(frame.container);
		var written = 0;

		// The biggest first, so a phone names the terms people look for.
		points.filter(function (p) { return p.label; }).sort(function (a, b) { return b.x - a.x; }).forEach(function (p) {
			if (narrow && written === NARROW_LABELS) {
				return;
			}

			var text = chartParts.truncate(p.name, 28);
			var width = text.length * 6.2;
			var px = x(p.x);
			var py = y(p.y);
			// Right of the dot, or left of it near the right edge.
			var left = px + width + 10 > frame.plotWidth ? px - width - 8 : px + 8;
			var box = {left: left, right: left + width, top: py - LABEL_HEIGHT / 2, bottom: py + LABEL_HEIGHT / 2};

			var overlaps = placed.some(function (other) {
				return box.left < other.right && box.right > other.left && box.top < other.bottom && box.bottom > other.top;
			});

			if (overlaps || box.left < 0 || box.right > frame.plotWidth || box.top < 0 || box.bottom > frame.plotHeight) {
				return;
			}

			placed.push(box);
			written++;

			group.append("text")
				.attr("x", left)
				.attr("y", py)
				.attr("dy", "0.35em")
				.text(text);
		});
	}

	return {
		draw: draw,
		formatRatio: formatRatio,
	};
})();
