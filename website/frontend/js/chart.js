/*
 * A line chart of a yearly measure, drawn with D3 (https://d3js.org).
 *
 *   chart.draw(container, series, options)
 *
 * series is a list of {name, color, values: [{year, value}, ...]}, all
 * covering the same years. A value may be null (nothing to show that
 * year, such as a share of zero papers); the line breaks there.
 *
 * options:
 *   yLabel           the y axis title
 *   formatAxis(v)    y axis tick text (default: whole numbers with commas)
 *   formatValue(v)   tooltip and label text (default: formatAxis)
 *   provisionalFrom  first year whose numbers are provisional: from there
 *                    the lines are dashed over a shaded band
 *   reference        {name, values}: a gray line to compare against, such
 *                    as all papers, drawn behind the series
 *
 * Hovering shows a dashed line at the nearest year and a box with every
 * line's value for that year. When there are four lines or fewer, each is
 * also labelled at its right end.
 */

var chart = (function () {
	var MARGIN = {top: 24, right: 16, bottom: 36, left: 64};
	var END_LABEL_WIDTH = 170;
	var LABEL_GAP = 14;

	function draw(container, series, options) {
		options = options || {};
		container.innerHTML = "";

		if (!series.length || !series[0].values.length) {
			return;
		}

		var formatAxis = options.formatAxis || d3.format(",d");
		var formatValue = options.formatValue || formatAxis;
		var reference = options.reference || null;
		var lines = reference ? series.concat([reference]) : series;

		// Names at the line ends need room: on a narrow screen the chosen-term chips are the legend.
		var labelled = lines.length <= 4 && container.clientWidth >= 640;
		var width = container.clientWidth;
		var height = container.clientHeight;
		var right = MARGIN.right + (labelled ? END_LABEL_WIDTH : 0);
		var plotWidth = Math.max(100, width - MARGIN.left - right);
		var plotHeight = Math.max(100, height - MARGIN.top - MARGIN.bottom);

		var years = series[0].values.map(function (d) { return d.year; });
		var maxValue = d3.max(lines, function (s) {
			return d3.max(s.values, function (d) { return d.value; });
		});

		// Scales: years left to right, values bottom to top from zero.
		var x = d3.scaleLinear()
			.domain(d3.extent(years))
			.range([0, plotWidth]);

		if (years.length === 1) {
			x.domain([years[0] - 1, years[0] + 1]);
		}

		var y = d3.scaleLinear()
			.domain([0, maxValue > 0 ? maxValue : 1])
			.nice()
			.range([plotHeight, 0]);

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", (options.yLabel || "Values") + " for " + series.map(function (s) { return s.name; }).join(", "));

		var plot = svg.append("g")
			.attr("transform", "translate(" + MARGIN.left + "," + MARGIN.top + ")");

		var provisionalFrom = options.provisionalFrom;
		var hasProvisional = provisionalFrom !== null && provisionalFrom !== undefined && provisionalFrom <= years[years.length - 1];

		if (hasProvisional) {
			drawProvisionalBand(plot, x, years, provisionalFrom, plotWidth, plotHeight);
		}

		// Light horizontal grid lines behind the lines.
		plot.append("g")
			.attr("class", "grid")
			.call(d3.axisLeft(y).ticks(6).tickSize(-plotWidth).tickFormat(""));

		// Axes. Years are whole numbers, so no "2,020" or "2020.5".
		var xTicks = Math.min(years.length, Math.floor(plotWidth / 70));

		plot.append("g")
			.attr("class", "axis")
			.attr("transform", "translate(0," + plotHeight + ")")
			.call(d3.axisBottom(x).ticks(xTicks).tickFormat(d3.format("d")).tickSizeOuter(0));

		plot.append("g")
			.attr("class", "axis")
			.call(d3.axisLeft(y).ticks(6).tickFormat(formatAxis).tickSizeOuter(0));

		if (options.yLabel) {
			svg.append("text")
				.attr("class", "axis-title")
				.attr("transform", "rotate(-90)")
				.attr("x", -(MARGIN.top + plotHeight / 2))
				.attr("y", 14)
				.attr("text-anchor", "middle")
				.text(options.yLabel);
		}

		// One line per term, solid up to the provisional years and dashed through them.
		var line = d3.line()
			.defined(function (d) { return d.value !== null && d.value !== undefined; })
			.x(function (d) { return x(d.year); })
			.y(function (d) { return y(d.value); });

		function drawLine(s, className, color) {
			var settled = hasProvisional
				? s.values.filter(function (d) { return d.year < provisionalFrom; })
				: s.values;
			// The dashed part starts one year early so it joins the solid part.
			var provisional = hasProvisional
				? s.values.filter(function (d) { return d.year >= provisionalFrom - 1; })
				: [];

			plot.append("path")
				.attr("class", className)
				.attr("stroke", color)
				.attr("d", line(settled));

			if (provisional.length > 1) {
				plot.append("path")
					.attr("class", className + " provisional")
					.attr("stroke", color)
					.attr("d", line(provisional));
			}
		}

		if (reference) {
			drawLine(reference, "line reference", null);
		}

		series.forEach(function (s) {
			drawLine(s, "line", s.color);
		});

		if (labelled) {
			drawEndLabels(plot, lines, x, y, plotWidth, plotHeight);
		}

		addHover(container, plot, series, reference, x, y, years, plotWidth, plotHeight, formatValue, hasProvisional ? provisionalFrom : null);
	}

	// A shaded band behind the provisional years, labelled at its top.
	function drawProvisionalBand(plot, x, years, provisionalFrom, plotWidth, plotHeight) {
		var left = years.length > 1 ? Math.max(0, x(provisionalFrom - 0.5)) : 0;
		var band = plot.append("g").attr("class", "provisional-band");

		band.append("rect")
			.attr("x", left)
			.attr("y", 0)
			.attr("width", Math.max(0, plotWidth - left))
			.attr("height", plotHeight);

		band.append("text")
			.attr("x", plotWidth - 4)
			.attr("y", -8)
			.attr("text-anchor", "end")
			.text("Provisional");
	}

	// Names at the right end of each line, nudged apart so they never overlap.
	function drawEndLabels(plot, lines, x, y, plotWidth, plotHeight) {
		var labels = [];

		lines.forEach(function (s) {
			var last = null;

			for (var i = s.values.length - 1; i >= 0 && last === null; i--) {
				if (s.values[i].value !== null && s.values[i].value !== undefined) {
					last = s.values[i];
				}
			}

			if (last) {
				labels.push({name: s.name, color: s.color, target: y(last.value)});
			}
		});

		labels.sort(function (a, b) { return a.target - b.target; });

		labels.forEach(function (label, i) {
			label.y = label.target;

			if (i > 0 && label.y < labels[i - 1].y + LABEL_GAP) {
				label.y = labels[i - 1].y + LABEL_GAP;
			}
		});

		// If the bottom label was pushed past the plot, shift the stack back up.
		var overflow = labels.length ? labels[labels.length - 1].y - plotHeight : 0;

		if (overflow > 0) {
			labels.forEach(function (label) { label.y -= overflow; });
		}

		var group = plot.append("g")
			.attr("transform", "translate(" + (plotWidth + 8) + ",0)");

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

	// Crosshair and tooltip at the year nearest the pointer.
	function addHover(container, plot, series, reference, x, y, years, plotWidth, plotHeight, formatValue, provisionalFrom) {
		var crosshair = plot.append("line")
			.attr("class", "crosshair")
			.attr("y1", 0)
			.attr("y2", plotHeight)
			.style("display", "none");

		var dots = plot.selectAll(".dot")
			.data(series)
			.join("circle")
			.attr("class", "dot")
			.attr("r", 5)
			.attr("fill", function (s) { return s.color; })
			.style("display", "none");

		var tooltip = d3.select(container)
			.append("div")
			.attr("class", "tooltip")
			.style("display", "none");

		function hasValue(d) {
			return d.value !== null && d.value !== undefined;
		}

		function hide() {
			crosshair.style("display", "none");
			dots.style("display", "none");
			tooltip.style("display", "none");
		}

		function show(event) {
			var pointerX = d3.pointer(event, plot.node())[0];
			var index = d3.minIndex(years, function (year) { return Math.abs(x(year) - pointerX); });
			var year = years[index];
			var px = x(year);

			crosshair.attr("x1", px).attr("x2", px).style("display", null);

			dots
				.attr("cx", px)
				.attr("cy", function (s) { return hasValue(s.values[index]) ? y(s.values[index].value) : 0; })
				.style("display", function (s) { return hasValue(s.values[index]) ? null : "none"; });

			// Biggest value first, so the box reads top to bottom like the lines.
			var rows = series
				.map(function (s) { return {name: s.name, color: s.color, value: s.values[index].value}; })
				.sort(function (a, b) { return (b.value || 0) - (a.value || 0); });

			tooltip.html("");
			tooltip.append("div")
				.attr("class", "year")
				.text(year + (provisionalFrom !== null && year >= provisionalFrom ? " (provisional)" : ""));

			rows.forEach(function (r) {
				addRow(r.name, r.color, r.value);
			});

			if (reference) {
				addRow(reference.name, null, reference.values[index].value);
			}

			// Keep the box inside the chart: flip it to the left near the right edge.
			var box = tooltip.style("display", null).node().getBoundingClientRect();
			var left = MARGIN.left + px + 12;

			if (left + box.width > container.clientWidth) {
				left = MARGIN.left + px - 12 - box.width;
			}

			tooltip
				.style("left", left + "px")
				.style("top", MARGIN.top + "px");
		}

		function addRow(name, color, value) {
			var row = tooltip.append("div").attr("class", color ? "row" : "row reference");
			row.append("span").attr("class", "swatch").style("background", color);
			row.append("span").text(name);
			row.append("span").attr("class", "value").text(hasValue({value: value}) ? formatValue(value) : "–");
		}

		// An invisible rectangle over the plot catches the pointer.
		plot.append("rect")
			.attr("width", plotWidth)
			.attr("height", plotHeight)
			.attr("fill", "transparent")
			.on("pointermove", show)
			.on("pointerleave", hide);
	}

	function truncate(text, length) {
		return text.length > length ? text.slice(0, length - 1) + "…" : text;
	}

	return {
		draw: draw,
	};
})();
