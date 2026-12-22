/*
 * A horizontal bar chart of signed values, such as changes, drawn with D3
 * (https://d3js.org). Bars grow right from zero for gains and left for
 * losses, one row per item, in the order given.
 *
 *   barChart.draw(container, rows, options)
 *
 * rows is a list of {name, color, value, label}: label is the text shown
 * at the end of the bar (default: formatValue(value)). A row without a
 * color is drawn in the reference gray.
 *
 * options:
 *   formatAxis(v)    axis tick text (default: signed whole numbers)
 *   formatValue(v)   bar label text (default: formatAxis)
 *   label            what the chart shows, for screen readers
 *
 * Names are at the left of the bars, or on a phone above them, with the
 * values at the right. The chart sets its own height from the number of rows.
 */

var barChart = (function () {
	var ROW_HEIGHT = 30;
	var BAR_HEIGHT = 18;
	var MARGIN = {top: 8, right: 96, bottom: 28, left: 220};
	var LOSS_ROOM = 56;
	var NARROW_ROW_HEIGHT = 44;
	var NARROW_MARGIN = {top: 4, right: 12, bottom: 28, left: 12};

	function draw(container, rows, options) {
		options = options || {};
		container.innerHTML = "";

		if (!rows.length || !container.clientWidth) {
			return;
		}

		var signed = options.formatAxis || d3.format("+,~g");
		// Zero has no sign: "0", not "+0".
		var formatAxis = function (v) { return Math.abs(v) < 1e-9 ? "0" : signed(v); };
		var formatValue = options.formatValue || formatAxis;
		var narrow = chartParts.isNarrow(container);
		var margin = narrow ? NARROW_MARGIN : MARGIN;
		var rowHeight = narrow ? NARROW_ROW_HEIGHT : ROW_HEIGHT;
		var room = narrow ? 1 : 1.3; // Past the longest bars, for their values.
		var losses = rows.some(function (r) { return r.value < 0; });
		var width = container.clientWidth;
		var plotWidth = Math.max(120, width - margin.left - margin.right);
		var plotHeight = rows.length * rowHeight;
		var height = plotHeight + margin.top + margin.bottom;

		var extent = d3.extent(rows, function (r) { return r.value; });
		var x = d3.scaleLinear()
			.domain([Math.min(0, extent[0] * room), Math.max(0, extent[1] * room)])
			.nice()
			.range([losses && !narrow ? LOSS_ROOM : 0, plotWidth]); // Keeps a loss's value off the names.

		if (x.domain()[0] === x.domain()[1]) {
			x.domain([-1, 1]);
		}

		var y = d3.scaleBand()
			.domain(rows.map(function (_, i) { return i; }))
			.range([0, plotHeight]);

		var svg = d3.select(container)
			.append("svg")
			.attr("class", "bars")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", options.label || "Bar chart");

		var plot = svg.append("g")
			.attr("transform", "translate(" + margin.left + "," + margin.top + ")");

		plot.append("g")
			.attr("class", "grid")
			.attr("transform", "translate(0," + plotHeight + ")")
			.call(d3.axisBottom(x).ticks(5).tickSize(-plotHeight).tickFormat(""));

		plot.append("g")
			.attr("class", "axis")
			.attr("transform", "translate(0," + plotHeight + ")")
			.call(d3.axisBottom(x).ticks(5).tickFormat(formatAxis).tickSizeOuter(0));

		var row = plot.selectAll(".bar-row")
			.data(rows)
			.join("g")
			.attr("class", "bar-row")
			.attr("transform", function (_, i) { return "translate(0," + y(i) + ")"; });

		row.append("rect")
			.attr("class", function (r) { return r.color ? "bar" : "bar reference"; })
			.attr("x", function (r) { return x(Math.min(0, r.value)); })
			.attr("y", narrow ? rowHeight - BAR_HEIGHT - 4 : (rowHeight - BAR_HEIGHT) / 2)
			.attr("width", function (r) { return Math.abs(x(r.value) - x(0)); })
			.attr("height", BAR_HEIGHT)
			.attr("rx", 2)
			.attr("fill", function (r) { return r.color || null; });

		// The zero line, over the bars and under the names.
		plot.append("line")
			.attr("class", "zero")
			.attr("x1", x(0))
			.attr("x2", x(0))
			.attr("y1", 0)
			.attr("y2", plotHeight);

		// Names on the left, outside the plot, or above the bars.
		var textY = narrow ? 11 : rowHeight / 2;

		row.append("text")
			.attr("class", "bar-name")
			.attr("x", narrow ? 0 : -12)
			.attr("y", textY)
			.attr("dy", "0.35em")
			.attr("text-anchor", narrow ? "start" : "end")
			.text(function (r) { return chartParts.truncate(r.name, 30); })
			.append("title")
			.text(function (r) { return r.name; });

		// Values at the end of each bar, outside it, or at the right of the names.
		row.append("text")
			.attr("class", "bar-value")
			.attr("x", function (r) { return narrow ? plotWidth : x(r.value) + (r.value < 0 ? -6 : 6); })
			.attr("y", textY)
			.attr("dy", "0.35em")
			.attr("text-anchor", function (r) { return narrow || r.value < 0 ? "end" : "start"; })
			.text(function (r) { return r.label !== undefined ? r.label : formatValue(r.value); });
	}

	return {
		draw: draw,
	};
})();
