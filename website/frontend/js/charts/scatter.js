/*
 * A scatter of terms by size and growth, drawn with D3 (https://d3js.org)
 * and chartParts (shared.js). Both axes are logarithmic: sizes span many
 * orders of magnitude, and growth is a ratio, so doubling and halving sit
 * the same distance from "no change". With formatY, y is a plain size
 * instead, such as a count.
 *
 *   scatterChart.draw(container, points, options)
 *
 * points is a list of {id, name, x, y, color, label, rows}: x > 0 is the
 * size, y > 0 the ratio of recent to earlier (1 is no change), or a size, label says
 * whether to write the name beside the dot, and rows are the tooltip rows
 * [{name, value}].
 *
 * On a phone fewer names are written, and a tap picks the nearest dot,
 * since the dots are smaller than a finger.
 *
 * options:
 *   xLabel, yLabel   axis titles
 *   formatX(v)       x axis tick text (default: whole numbers with commas)
 *   formatY(v)       y axis tick text, for a y that is a size and not a ratio
 *   references       dashed lines with names: horizontal ones {y, name}, or the
 *                    line where y is always the same multiple of x, {perX, name}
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

	// Ticks at 1, 2, and 5 times each power of ten, or only at the powers where there is little room.
	function sizeTicks(scale, roomy) {
		return scale.ticks().filter(function (v) {
			var digits = v / Math.pow(10, Math.floor(Math.log10(v) + 1e-9));
			return Math.abs(digits - 1) < 1e-9 || (roomy && (Math.abs(digits - 2) < 1e-9 || Math.abs(digits - 5) < 1e-9));
		});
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
		var references = (options.references || []).filter(function (r) { return !r.perX; });
		var slopes = (options.references || []).filter(function (r) { return r.perX; });

		var xExtent = d3.extent(points, function (p) { return p.x; });
		var yValues = points.map(function (p) { return p.y; }).concat(references.map(function (r) { return r.y; }));
		var yExtent = d3.extent(yValues);

		var x = d3.scaleLog()
			.domain([xExtent[0] / 1.3, xExtent[1] * 1.3])
			.range([0, frame.plotWidth]);

		// Ratios go at least from half to double, so a quiet chart still reads as quiet.
		var y = d3.scaleLog()
			.domain(options.formatY
				? [yExtent[0] / 1.3, yExtent[1] * 1.3]
				: [Math.min(0.5, yExtent[0] / 1.15), Math.max(2, yExtent[1] * 1.15)])
			.range([frame.plotHeight, 0]);

		var yTicks = options.formatY ? sizeTicks(y, false) : ratioTicks(y.domain());

		plot.append("g")
			.attr("class", "grid")
			.call(d3.axisLeft(y).tickValues(yTicks).tickSize(-frame.plotWidth).tickFormat(""));

		plot.append("g")
			.attr("class", "axis")
			.call(d3.axisLeft(y).tickValues(yTicks).tickFormat(options.formatY || formatRatio).tickSizeOuter(0));

		var xTicks = sizeTicks(x, frame.plotWidth > 500);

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

		// Where a sloped line enters and leaves the plot; its name sits above the end, clear of the line.
		slopes = slopes.map(function (reference) {
			var from = Math.max(x.domain()[0], y.domain()[0] / reference.perX);
			var to = Math.min(x.domain()[1], y.domain()[1] / reference.perX);

			return {
				name: reference.name,
				x1: x(from),
				y1: y(from * reference.perX),
				x2: x(to),
				y2: y(to * reference.perX),
				shown: from < to,
			};
		}).filter(function (line) { return line.shown; });

		slopes.forEach(function (line) {
			placed.push({left: line.x2 - line.name.length * 6.2 - 8, right: line.x2, top: line.y2 - 8 - LABEL_HEIGHT, bottom: line.y2 - 4});

			plot.append("line")
				.attr("class", "reference-rule")
				.attr("x1", line.x1)
				.attr("x2", line.x2)
				.attr("y1", line.y1)
				.attr("y2", line.y2);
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

		slopes.forEach(function (line) {
			plot.append("text")
				.attr("class", "reference-label")
				.attr("x", line.x2)
				.attr("y", line.y2 - 8)
				.attr("text-anchor", "end")
				.text(line.name);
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
