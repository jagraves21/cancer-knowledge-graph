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
 * The chart sets its own height from the number of rows.
 */

var barChart = (function () {
	var ROW_HEIGHT = 30;
	var BAR_HEIGHT = 18;
	var MARGIN = {top: 8, right: 96, bottom: 28, left: 220};

	function draw(container, rows, options) {
		options = options || {};
		container.innerHTML = "";

		if (!rows.length) {
			return;
		}

		var signed = options.formatAxis || d3.format("+,~g");
		// Zero has no sign: "0", not "+0".
		var formatAxis = function (v) { return Math.abs(v) < 1e-9 ? "0" : signed(v); };
		var formatValue = options.formatValue || formatAxis;
		var width = container.clientWidth;
		var plotWidth = Math.max(120, width - MARGIN.left - MARGIN.right);
		var plotHeight = rows.length * ROW_HEIGHT;
		var height = plotHeight + MARGIN.top + MARGIN.bottom;

		var extent = d3.extent(rows, function (r) { return r.value; });
		var x = d3.scaleLinear()
			// Room past the longest bars for their values.
			.domain([Math.min(0, extent[0] * 1.3), Math.max(0, extent[1] * 1.3)])
			.nice()
			.range([0, plotWidth]);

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
			.attr("transform", "translate(" + MARGIN.left + "," + MARGIN.top + ")");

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
			.attr("y", (ROW_HEIGHT - BAR_HEIGHT) / 2)
			.attr("width", function (r) { return Math.abs(x(r.value) - x(0)); })
			.attr("height", BAR_HEIGHT)
			.attr("rx", 2)
			.attr("fill", function (r) { return r.color || null; });

		// Names on the left, outside the plot.
		row.append("text")
			.attr("class", "bar-name")
			.attr("x", -12)
			.attr("y", ROW_HEIGHT / 2)
			.attr("dy", "0.35em")
			.attr("text-anchor", "end")
			.text(function (r) { return chartParts.truncate(r.name, 30); })
			.append("title")
			.text(function (r) { return r.name; });

		// Values at the end of each bar, outside it.
		row.append("text")
			.attr("class", "bar-value")
			.attr("x", function (r) { return r.value < 0 ? x(r.value) - 6 : x(r.value) + 6; })
			.attr("y", ROW_HEIGHT / 2)
			.attr("dy", "0.35em")
			.attr("text-anchor", function (r) { return r.value < 0 ? "end" : "start"; })
			.text(function (r) { return r.label !== undefined ? r.label : formatValue(r.value); });

		// The zero line, over the bars.
		plot.append("line")
			.attr("class", "zero")
			.attr("x1", x(0))
			.attr("x2", x(0))
			.attr("y1", 0)
			.attr("y2", plotHeight);
	}

	return {
		draw: draw,
	};
})();
