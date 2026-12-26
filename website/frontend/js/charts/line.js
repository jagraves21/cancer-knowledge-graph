/*
 * A line chart of a yearly measure, built from chartParts (shared.js).
 *
 *   lineChart.draw(container, series, options)
 *
 * series is a list of {name, color, values: [{year, value}, ...]}, all
 * covering the same years. A value may be null (nothing to show that
 * year, such as a share of zero papers); the line breaks there.
 *
 * options:
 *   yLabel           the y axis title
 *   formatAxis(v)    y axis tick text (default: whole numbers with commas)
 *   formatValue(v)   tooltip text (default: formatAxis)
 *   provisionalFrom  first year whose numbers are provisional: from there
 *                    the lines are dashed over a shaded band
 *   marks            years where the data changes, [{year, label}, ...]: a
 *                    dashed line before each, named above the plot
 *   reference        {name, values}: a gray line to compare against, such
 *                    as all papers, drawn behind the series
 *
 * Hovering shows a dashed line at the nearest year and a box with every
 * line's value for that year. When there are four lines or fewer, each is
 * also labelled at its right end.
 */

var lineChart = (function () {
	function hasValue(d) {
		return d.value !== null && d.value !== undefined;
	}

	function draw(container, series, options) {
		options = options || {};
		container.innerHTML = "";

		if (!series.length || !series[0].values.length || !container.clientWidth) {
			return;
		}

		var formatAxis = options.formatAxis || d3.format(",d");
		var formatValue = options.formatValue || formatAxis;
		var reference = options.reference || null;
		var lines = reference ? series.concat([reference]) : series;

		// Names at the line ends need room: on a narrow screen the chosen-term chips are the legend.
		var labelled = chartParts.fitsEndLabels(container, lines.length);
		var frame = chartParts.frame(container, {
			endLabels: labelled,
			marks: options.marks,
			label: (options.yLabel || "Values") + " for " + series.map(function (s) { return s.name; }).join(", "),
		});
		var plot = frame.plot;

		var years = series[0].values.map(function (d) { return d.year; });
		var maxValue = d3.max(lines, function (s) {
			return d3.max(s.values, function (d) { return d.value; });
		});

		var x = chartParts.yearScale(years, frame);
		var y = d3.scaleLinear()
			.domain([0, maxValue > 0 ? maxValue : 1])
			.nice()
			.range([frame.plotHeight, 0]);

		var provisionalFrom = chartParts.hasProvisional(years, options.provisionalFrom) ? options.provisionalFrom : null;

		if (provisionalFrom !== null) {
			chartParts.provisionalBand(plot, x, years, provisionalFrom, frame);
		}

		chartParts.valueAxis(plot, y, formatAxis, frame);
		chartParts.yearAxis(plot, x, years, frame);
		chartParts.axisTitle(frame, options.yLabel);

		// One line per term, solid up to the provisional years and dashed through them.
		var line = d3.line()
			.defined(hasValue)
			.x(function (d) { return x(d.year); })
			.y(function (d) { return y(d.value); });

		function drawLine(s, className, color) {
			var settled = provisionalFrom !== null
				? s.values.filter(function (d) { return d.year < provisionalFrom; })
				: s.values;
			// The dashed part starts one year early so it joins the solid part.
			var provisional = provisionalFrom !== null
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

		chartParts.markYears(plot, years, options.marks, function (year) { return x(year - 0.5); }, frame);

		if (labelled) {
			chartParts.endLabels(plot, endLabelsFor(lines, y), frame);
		}

		addHover(frame, series, reference, x, y, years, formatValue, provisionalFrom);
	}

	// Each line's name, at its last value.
	function endLabelsFor(lines, y) {
		var labels = [];

		lines.forEach(function (s) {
			for (var i = s.values.length - 1; i >= 0; i--) {
				if (hasValue(s.values[i])) {
					labels.push({name: s.name, color: s.color, target: y(s.values[i].value)});
					return;
				}
			}
		});

		return labels;
	}

	// Crosshair and tooltip at the year nearest the pointer.
	function addHover(frame, series, reference, x, y, years, formatValue, provisionalFrom) {
		var plot = frame.plot;
		var tooltip = chartParts.tooltip(frame);

		var crosshair = plot.append("line")
			.attr("class", "crosshair")
			.attr("y1", 0)
			.attr("y2", frame.plotHeight)
			.style("display", "none");

		var dots = plot.selectAll(".dot")
			.data(series)
			.join("circle")
			.attr("class", "dot")
			.attr("r", 5)
			.attr("fill", function (s) { return s.color; })
			.style("display", "none");

		function format(value) {
			return hasValue({value: value}) ? formatValue(value) : "–";
		}

		function hide() {
			crosshair.style("display", "none");
			dots.style("display", "none");
			tooltip.hide();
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
				.map(function (s) { return {name: s.name, color: s.color, raw: s.values[index].value}; })
				.sort(function (a, b) { return (b.raw || 0) - (a.raw || 0); })
				.map(function (r) { return {name: r.name, color: r.color, value: format(r.raw)}; });

			if (reference) {
				rows.push({name: reference.name, color: null, value: format(reference.values[index].value)});
			}

			var title = year + (provisionalFrom !== null && year >= provisionalFrom ? " (provisional)" : "");
			tooltip.show(title, rows, px);
		}

		// An invisible rectangle over the plot catches the pointer.
		var cover = plot.append("rect")
			.attr("class", "hover-cover")
			.attr("width", frame.plotWidth)
			.attr("height", frame.plotHeight)
			.attr("fill", "transparent");

		chartParts.hover(cover, frame.container, show, hide);
	}

	return {
		draw: draw,
	};
})();
