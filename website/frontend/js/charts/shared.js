/*
 * Pieces every chart shares, drawn with D3 (https://d3js.org), so the
 * charts on every page look and behave alike.
 *
 *   chartParts.frame(container, options)       the svg, sizes, and plot group
 *   chartParts.yearAxis(plot, x, years, frame) years along the bottom, as whole numbers
 *   chartParts.valueAxis(plot, y, format, frame) values up the left, with grid lines
 *   chartParts.axisTitle(frame, text)           the y axis title: rotated, or on a phone above the plot
 *   chartParts.provisionalBand(plot, x, years, from, frame)
 *   chartParts.markYears(plot, years, marks, position, frame)
 *                                               dashed, named lines at the years where the data changes; position(year) is a line's x
 *   chartParts.endLabels(plot, labels, frame)   names at the right of the plot
 *   chartParts.tooltip(frame)                   a hover box: {show(title, rows, px, py), hide()}
 *   chartParts.hover(marks, container, show, hide)
 *                                               show on hover, and on a tap until the next tap elsewhere
 *   chartParts.onChosen(marks, choose)          on a click, Enter, or Space
 *   chartParts.middle(plot, root, radius, options, focus)
 *                                               the middle of a round chart, with options.onUp to go up
 *   chartParts.rampLegend(container, shade, max, format, label)
 *                                               a shaded bar from 0 to max, above a chart
 *   chartParts.isNarrow(container)              whether to draw the phone version
 *   chartParts.textColor(fill)                  dark or light, whichever reads better on a color
 *   chartParts.truncate(text, length)
 *   chartParts.fit(texts, width)                shortens drawn names to a width in pixels
 *   chartParts.wrap(text, name, width, maxLines) splits a name into lines that fit, or null
 *   chartParts.writeLines(text, lines, className) writes those lines, LINE_HEIGHT apart
 *
 * A chart in a hidden tab or view has no width, so every chart draws
 * nothing then; the page draws it again once it is shown.
 */

var chartParts = (function () {
	var MARGIN = {top: 24, right: 16, bottom: 36, left: 64};
	var NARROW_MARGIN = {top: 40, right: 8, bottom: 36, left: 46};
	var NARROW = 560;
	var END_LABEL_WIDTH = 170;
	var LABEL_GAP = 14;
	var MARK_HEIGHT = 13; // between the names of marked years
	var LINE_HEIGHT = 13; // between the lines of a wrapped name

	function isNarrow(container) {
		return container.clientWidth < NARROW;
	}

	// The svg and plot area. options.endLabels leaves room on the right for names,
	// and options.marks, the years to mark, room above the plot for theirs.
	function frame(container, options) {
		options = options || {};

		var width = container.clientWidth;
		var height = container.clientHeight;
		var margin = Object.assign({}, isNarrow(container) ? NARROW_MARGIN : MARGIN);

		margin.top += markRoom(options.marks);

		var right = margin.right + (options.endLabels ? END_LABEL_WIDTH : 0);

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", options.label || "Chart");

		return {
			container: container,
			svg: svg,
			plot: svg.append("g").attr("transform", "translate(" + margin.left + "," + margin.top + ")"),
			margin: margin,
			width: width,
			plotWidth: Math.max(100, width - margin.left - right),
			plotHeight: Math.max(100, height - margin.top - margin.bottom),
		};
	}

	// Whether names fit at the right of the plot: a few lines, on a wide screen.
	function fitsEndLabels(container, count) {
		return count <= 4 && container.clientWidth >= 640;
	}

	// A year scale across the plot. A single year gets a year either side.
	function yearScale(years, frameInfo) {
		var x = d3.scaleLinear()
			.domain(d3.extent(years))
			.range([0, frameInfo.plotWidth]);

		if (years.length === 1) {
			x.domain([years[0] - 1, years[0] + 1]);
		}

		return x;
	}

	// Years are whole numbers, so no "2,020" or "2020.5".
	function yearAxis(plot, x, years, frameInfo) {
		var ticks = Math.min(years.length, Math.floor(frameInfo.plotWidth / 56));

		plot.append("g")
			.attr("class", "axis")
			.attr("transform", "translate(0," + frameInfo.plotHeight + ")")
			.call(d3.axisBottom(x).ticks(ticks).tickFormat(d3.format("d")).tickSizeOuter(0));
	}

	// The value axis, with light horizontal grid lines behind the marks.
	function valueAxis(plot, y, format, frameInfo) {
		plot.append("g")
			.attr("class", "grid")
			.call(d3.axisLeft(y).ticks(6).tickSize(-frameInfo.plotWidth).tickFormat(""));

		plot.append("g")
			.attr("class", "axis")
			.call(d3.axisLeft(y).ticks(6).tickFormat(format).tickSizeOuter(0));
	}

	function axisTitle(frameInfo, text) {
		if (!text) {
			return;
		}

		// A phone's narrow margin holds only the values.
		if (isNarrow(frameInfo.container)) {
			frameInfo.svg.append("text")
				.attr("class", "axis-title")
				.attr("y", 12)
				.text(text)
				.call(fit, frameInfo.width);
			return;
		}

		frameInfo.svg.append("text")
			.attr("class", "axis-title")
			.attr("transform", "rotate(-90)")
			.attr("x", -(frameInfo.margin.top + frameInfo.plotHeight / 2))
			.attr("y", 14)
			.attr("text-anchor", "middle")
			.text(text);
	}

	// Whether a chart over these years has provisional years to mark.
	function hasProvisional(years, from) {
		return from !== null && from !== undefined && years.length > 0 && from <= years[years.length - 1];
	}

	// A shaded band behind the provisional years, labelled at its top.
	function provisionalBand(plot, x, years, from, frameInfo) {
		var left = years.length > 1 ? Math.max(0, x(from - 0.5)) : 0;
		var band = plot.append("g").attr("class", "provisional-band");

		band.append("rect")
			.attr("x", left)
			.attr("y", 0)
			.attr("width", Math.max(0, frameInfo.plotWidth - left))
			.attr("height", frameInfo.plotHeight);

		plot.append("text")
			.attr("class", "provisional-label")
			.attr("x", frameInfo.plotWidth - 4)
			.attr("y", -8)
			.attr("text-anchor", "end")
			.text("Provisional");
	}

	function markRoom(marks) {
		return (marks || []).length * MARK_HEIGHT;
	}

	// A dashed line before each marked year that has a year shown before it, named
	// above the plot. marks: [{year, label}]; position(year) is the line's x. Names
	// that would run into another, or into "Provisional", go a line higher.
	function markYears(plot, years, marks, position, frameInfo) {
		var shown = (marks || []).filter(function (mark) {
			return mark.year > years[0] && mark.year <= years[years.length - 1];
		});
		var taken = [];

		var provisional = plot.selectAll(".provisional-label");

		provisional.each(function () {
			var right = Number(this.getAttribute("x"));
			taken.push({row: 0, left: right - this.getComputedTextLength(), right: right});
		});

		shown.forEach(function (mark) {
			var at = position(mark.year);
			var line = plot.append("line").attr("class", "year-mark").attr("x1", at).attr("x2", at).attr("y2", frameInfo.plotHeight);
			var text = plot.append("text").attr("class", "year-mark").text(mark.label);
			var width = text.node().getComputedTextLength();
			var toLeft = at + 4 + width > frameInfo.plotWidth;
			var box = {row: 0, left: toLeft ? at - 4 - width : at + 4, right: toLeft ? at - 4 : at + 4 + width};

			while (taken.some(function (other) {
				return other.row === box.row && box.left < other.right + 8 && box.right > other.left - 8;
			})) {
				box.row++;
			}

			taken.push(box);
			text.attr("x", box.left).attr("y", -10 - box.row * MARK_HEIGHT);
			line.attr("y1", -16 - box.row * MARK_HEIGHT);
		});

		// A line can cross another name: the names go on top.
		plot.selectAll("text.year-mark").raise();
		provisional.raise();
	}

	// Names at the right of the plot, each at its target height, nudged
	// apart so they never overlap. labels: [{name, color, target}]; a label
	// without a color is drawn in the reference gray.
	function endLabels(plot, labels, frameInfo) {
		labels = labels.slice().sort(function (a, b) { return a.target - b.target; });

		labels.forEach(function (label, i) {
			label.y = label.target;

			if (i > 0 && label.y < labels[i - 1].y + LABEL_GAP) {
				label.y = labels[i - 1].y + LABEL_GAP;
			}
		});

		// If the bottom label was pushed past the plot, shift the stack back up.
		var overflow = labels.length ? labels[labels.length - 1].y - frameInfo.plotHeight : 0;

		if (overflow > 0) {
			labels.forEach(function (label) { label.y -= overflow; });
		}

		var group = plot.append("g")
			.attr("transform", "translate(" + (frameInfo.plotWidth + 8) + ",0)");

		var row = group.selectAll("g")
			.data(labels)
			.join("g")
			.attr("transform", function (d) { return "translate(0," + d.y + ")"; });

		row.append("rect")
			.attr("class", function (d) { return d.color ? null : "reference-swatch"; })
			.attr("x", 0)
			.attr("y", -1.5)
			.attr("width", 10)
			.attr("height", 3)
			.attr("rx", 1.5)
			.attr("fill", function (d) { return d.color; });

		row.append("text")
			.attr("class", "end-label")
			.attr("x", 14)
			.attr("dy", "0.35em")
			.text(function (d) { return truncate(d.name, 24); });
	}

	// A hover box. show(title, rows, px, py) lists rows of {name, color, value}
	// (a row without a color is the gray reference) beside plot x position px,
	// flipping to the left near the right edge. Its top is at the top of the
	// plot, or near plot y position py when given, kept inside the chart.
	function tooltip(frameInfo) {
		var box = d3.select(frameInfo.container)
			.append("div")
			.attr("class", "tooltip")
			.style("display", "none");

		function show(title, rows, px, py) {
			box.html("");
			box.append("div").attr("class", "year").text(title);

			rows.forEach(function (r) {
				var row = box.append("div").attr("class", r.color ? "row" : "row reference");
				row.append("span").attr("class", "swatch").style("background", r.color || null);
				row.append("span").text(r.name);
				row.append("span").attr("class", "value").text(r.value);
			});

			var size = box.style("display", null).node().getBoundingClientRect();
			var left = frameInfo.margin.left + px + 12;

			if (left + size.width > frameInfo.width) {
				left = frameInfo.margin.left + px - 12 - size.width;
			}

			var top = frameInfo.margin.top;

			if (py !== undefined) {
				top = Math.max(0, Math.min(frameInfo.margin.top + py - size.height / 2, frameInfo.svg.attr("height") - size.height));
			}

			// On a phone the box can be wider than either side of the point.
			left = Math.max(0, Math.min(left, frameInfo.width - size.width));

			box
				.style("left", left + "px")
				.style("top", top + "px");
		}

		function hide() {
			box.style("display", "none");
		}

		return {show: show, hide: hide};
	}

	// The chart whose details a tap has opened: the next tap outside it closes them.
	var tapped = null;

	document.addEventListener("pointerdown", function (event) {
		if (tapped && !tapped.container.contains(event.target)) {
			tapped.hide();
			tapped = null;
		}
	});

	// A mouse shows details while it is over a mark. A finger leaves as soon as
	// it lifts, so what a tap shows stays.
	function hover(marks, container, show, hide) {
		function open(event) {
			if (event.pointerType !== "mouse") {
				tapped = {container: container, hide: hide};
			}

			show.apply(this, arguments);
		}

		return marks
			.on("pointerenter", open)
			.on("pointerdown", open)
			.on("pointermove", open)
			.on("pointerleave", function (event) {
				if (event.pointerType === "mouse") {
					hide.apply(this, arguments);
				}
			});
	}

	function rampLegend(container, shade, max, format, label) {
		var legend = d3.select(container).append("div").attr("class", "ramp-legend");
		// The scales are square roots, so even steps along the bar are squares of the values.
		var stops = d3.range(0, 1.01, 0.1).map(function (t) { return shade(t * t * max); });

		legend.append("span").text(format(0));
		legend.append("span").attr("class", "ramp").style("background", "linear-gradient(to right, " + stops.join(", ") + ")");
		legend.append("span").text(format(max) + (label ? " " + label : ""));
	}

	// A triangle that points up, around the point it is moved to.
	function triangle(size) {
		return "M0," + (-size / 2) + "L" + (size / 2) + "," + (size / 2) + "H" + (-size / 2) + "Z";
	}

	// What the triangles in a chart mean: flags is {color, label}.
	function flagLegend(container, flags) {
		var legend = d3.select(container).append("div").attr("class", "ramp-legend");

		legend.append("svg")
			.attr("width", 14)
			.attr("height", 14)
			.attr("aria-hidden", "true")
			.append("path")
			.attr("class", "flag")
			.attr("d", triangle(11))
			.attr("fill", flags.color)
			.attr("transform", "translate(7,7)");
		legend.append("span").text(flags.label);
	}

	// Dark text on light boxes, light text on dark ones.
	function textColor(fill) {
		var color = d3.color(fill);

		if (!color) {
			return null;
		}

		var rgb = color.rgb();
		var luminance = (0.2126 * rgb.r + 0.7152 * rgb.g + 0.0722 * rgb.b) / 255;

		return luminance > 0.55 ? "#1a1a1a" : "#ffffff";
	}

	function truncate(text, length) {
		return text.length > length ? text.slice(0, length - 1) + "…" : text;
	}

	// Letters differ in width, so a name that has to fit is measured, not counted.
	function fit(texts, width) {
		texts.each(function () {
			var name = this.textContent;
			var length = name.length;

			while (length > 1 && this.getComputedTextLength() > width) {
				length--;
				this.textContent = name.slice(0, length).trimEnd() + "…";
			}
		});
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

	// Writes lines one under the other, centered on the text's own place.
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

	// The middle of a round chart: the root's name and lines, and the way back up.
	function middle(plot, root, radius, options, focus) {
		var circle = plot.append("g")
			.attr("class", options.onUp ? "middle zoomable" : "middle")
			.attr("tabindex", options.onUp ? 0 : -1)
			.attr("role", options.onUp ? "button" : null)
			.attr("aria-label", options.onUp ? root.name + ", go up a level" : root.name);

		circle.append("circle").attr("r", radius - 3);

		var text = circle.append("text").attr("text-anchor", "middle").attr("class", "middle-name");
		var name = wrap(text, root.name, radius * 1.6, 3) || [truncate(root.name, Math.floor(radius / 4))];
		var lines = name.concat(root.lines || [], options.onUp ? ["‹ Go Up"] : []);

		writeLines(text, lines, function (i) {
			return i < name.length ? "middle-name" : (options.onUp && i === lines.length - 1 ? "middle-up" : "middle-detail");
		});

		if (options.onUp) {
			onChosen(circle, options.onUp);
		}

		// Choosing an item redraws the chart, which would lose the keyboard's place.
		if (focus) {
			circle.node().focus({preventScroll: true});
		}
	}

	// Calls choose for a mark that is clicked, or chosen with Enter or Space.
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
		LINE_HEIGHT: LINE_HEIGHT,
		axisTitle: axisTitle,
		endLabels: endLabels,
		fitsEndLabels: fitsEndLabels,
		fit: fit,
		flagLegend: flagLegend,
		frame: frame,
		hasProvisional: hasProvisional,
		hover: hover,
		isNarrow: isNarrow,
		markRoom: markRoom,
		markYears: markYears,
		middle: middle,
		onChosen: onChosen,
		provisionalBand: provisionalBand,
		rampLegend: rampLegend,
		triangle: triangle,
		textColor: textColor,
		tooltip: tooltip,
		truncate: truncate,
		valueAxis: valueAxis,
		wrap: wrap,
		writeLines: writeLines,
		yearAxis: yearAxis,
		yearScale: yearScale,
	};
})();
