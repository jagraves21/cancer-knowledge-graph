/*
 * A stacked area chart of yearly parts of a whole, built from chartParts
 * (shared.js).
 *
 *   stackedChart.draw(container, layers, options)
 *
 * layers is a list of {name, color, values: [{year, value}, ...]}, all
 * covering the same years, drawn bottom to top. A layer without a color
 * is drawn in the reference gray (such as "Unspecified"). The top of the
 * stack is the whole, so the layers must add up to it: use this only for
 * parts that do not overlap.
 *
 * options:
 *   yLabel           the y axis title
 *   formatAxis(v)    y axis tick text (default: whole numbers with commas)
 *   formatValue(v)   tooltip text (default: formatAxis)
 *   totalName        the name of the whole in the tooltip (default "Total")
 *   provisionalFrom  first year whose numbers are provisional, shaded
 *   marks            years where the data changes, [{year, label}, ...]: a
 *                    dashed line before each, named above the plot
 *
 * Hovering shows a dashed line at the nearest year and a box with every
 * layer's value, top layer first, and the total.
 */

var stackedChart = (function () {
	function draw(container, layers, options) {
		options = options || {};
		container.innerHTML = "";

		if (!layers.length || !layers[0].values.length || !container.clientWidth) {
			return;
		}

		var formatAxis = options.formatAxis || d3.format(",d");
		var formatValue = options.formatValue || formatAxis;
		var frame = chartParts.frame(container, {
			marks: options.marks,
			label: (options.yLabel || "Values") + " for " + layers.map(function (l) { return l.name; }).join(", "),
		});
		var plot = frame.plot;

		var years = layers[0].values.map(function (d) { return d.year; });

		// One row per year: {year, 0: value of layer 0, 1: ...}.
		var keys = layers.map(function (_, i) { return i; });
		var rows = years.map(function (year, index) {
			var row = {year: year};

			layers.forEach(function (layer, i) {
				row[i] = layer.values[index].value || 0;
			});

			return row;
		});

		var stack = d3.stack().keys(keys)(rows);
		var maxValue = d3.max(stack[stack.length - 1], function (d) { return d[1]; });

		var x = chartParts.yearScale(years, frame);
		var y = d3.scaleLinear()
			.domain([0, maxValue > 0 ? maxValue : 1])
			.nice()
			.range([frame.plotHeight, 0]);

		var provisionalFrom = chartParts.hasProvisional(years, options.provisionalFrom) ? options.provisionalFrom : null;

		chartParts.valueAxis(plot, y, formatAxis, frame);

		var area = d3.area()
			.x(function (d) { return x(d.data.year); })
			.y0(function (d) { return y(d[0]); })
			.y1(function (d) { return y(d[1]); });

		plot.selectAll(".area")
			.data(stack)
			.join("path")
			.attr("class", function (d) { return layers[d.key].color ? "area" : "area reference"; })
			.attr("fill", function (d) { return layers[d.key].color || null; })
			.attr("d", area);

		// The provisional band goes over the areas here, so it still shows: a light veil.
		if (provisionalFrom !== null) {
			chartParts.provisionalBand(plot, x, years, provisionalFrom, frame);
			plot.select(".provisional-band").classed("over", true);
		}

		chartParts.markYears(plot, years, options.marks, function (year) { return x(year - 0.5); }, frame);
		chartParts.yearAxis(plot, x, years, frame);
		chartParts.axisTitle(frame, options.yLabel);

		addHover(frame, layers, stack, x, years, formatValue, options.totalName || "Total", provisionalFrom);
	}

	function addHover(frame, layers, stack, x, years, formatValue, totalName, provisionalFrom) {
		var plot = frame.plot;
		var tooltip = chartParts.tooltip(frame);

		var crosshair = plot.append("line")
			.attr("class", "crosshair")
			.attr("y1", 0)
			.attr("y2", frame.plotHeight)
			.style("display", "none");

		function hide() {
			crosshair.style("display", "none");
			tooltip.hide();
		}

		function show(event) {
			var pointerX = d3.pointer(event, plot.node())[0];
			var index = d3.minIndex(years, function (year) { return Math.abs(x(year) - pointerX); });
			var year = years[index];
			var px = x(year);

			crosshair.attr("x1", px).attr("x2", px).style("display", null);

			// Top layer first, so the box reads like the stack.
			var rows = layers
				.map(function (layer) {
					var value = layer.values[index].value;
					return {name: layer.name, color: layer.color, value: formatValue(value || 0)};
				})
				.reverse();

			rows.push({name: totalName, color: null, value: formatValue(stack[stack.length - 1][index][1])});

			var title = year + (provisionalFrom !== null && year >= provisionalFrom ? " (provisional)" : "");
			tooltip.show(title, rows, px);
		}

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
