/*
 * A heatmap of items by year, drawn with D3 (https://d3js.org) and
 * chartParts (shared.js): one row per item, one column per year, each
 * cell shaded by its value.
 *
 *   heatmapChart.draw(container, years, rows, options)
 *
 * rows is a list of {name, values: [value, ...]}, one value per year; a
 * null value is a blank cell (no data, as opposed to zero).
 *
 * options:
 *   color            the color of the highest value (default --series-1)
 *   formatValue(v)   tooltip and legend text (default: whole numbers with commas)
 *   details(r, i)    extra tooltip rows [{name, value, color}] for row r, year index i;
 *                    color is optional
 *   legendLabel      what the shading means, beside the legend
 *   provisionalFrom  first year whose numbers are provisional, marked above
 *   marks            years where the data changes, [{year, label}, ...]: a
 *                    dashed line before each, named above the cells
 *   flags            {color, label, has(r, i)}: a small triangle in each cell where
 *                    has is true, and what it means, beside the legend
 *   onSelect(r, i)   called when row r's name is chosen (i is then undefined), or its
 *                    cell for year index i is clicked; a tap on a cell shows its value
 *   selectTitle(r)   what choosing row r's name does, for its tooltip
 *   label            what the chart shows, for screen readers
 *
 * Shading runs on a square-root scale from the page background to color,
 * so a few high cells do not wash out the rest. The chart sets its own
 * height from the number of rows. When the years do not fit, as on a
 * phone, they scroll sideways beside the row names, starting at the newest.
 */

var heatmapChart = (function () {
	var ROW_HEIGHT = 22;
	var MARGIN = {top: 24, right: 8, bottom: 28};
	var NAMES = {width: 230};
	var NARROW_NAMES = {width: 124};
	var CELL_WIDTH = 9; // the least
	var FLAG_SIZE = 11;
	var NARROW_CELL_WIDTH = 18;

	function draw(container, years, rows, options) {
		options = options || {};
		container.innerHTML = "";

		if (!years.length || !rows.length || !container.clientWidth) {
			return;
		}

		var formatValue = options.formatValue || d3.format(",d");
		var styles = getComputedStyle(document.documentElement);
		var background = styles.getPropertyValue("--surface-1").trim() || "#ffffff";
		var color = options.color || util.colorFor(1);

		var max = d3.max(rows, function (r) { return d3.max(r.values); }) || 1;
		var shade = d3.scaleSequentialSqrt(d3.interpolateLab(background, color)).domain([0, max]);

		var narrow = chartParts.isNarrow(container);
		var names = narrow ? NARROW_NAMES : NAMES;
		var cellWidth = narrow ? NARROW_CELL_WIDTH : CELL_WIDTH;
		var width = Math.max(container.clientWidth - names.width, years.length * cellWidth + MARGIN.right);
		var plotWidth = width - MARGIN.right;
		var top = MARGIN.top + chartParts.markRoom(options.marks);
		var plotHeight = rows.length * ROW_HEIGHT;
		var height = plotHeight + top + MARGIN.bottom;

		chartParts.rampLegend(container, shade, max, formatValue, options.legendLabel);

		if (options.flags) {
			chartParts.flagLegend(container, options.flags);
		}

		var body = d3.select(container).append("div").attr("class", "heat-body");

		var nameColumn = body.append("svg")
			.attr("class", "heat-names")
			.attr("width", names.width)
			.attr("height", height)
			.append("g")
			.attr("transform", "translate(" + names.width + "," + top + ")");

		var scroller = body.append("div").attr("class", "heat-scroll scroll-x").node();

		var svg = d3.select(scroller)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", options.label || "Heatmap");

		var plot = svg.append("g").attr("transform", "translate(0," + top + ")");

		var x = d3.scaleBand().domain(years).range([0, plotWidth]).paddingInner(years.length > 60 ? 0 : 0.06);
		var y = d3.scaleBand().domain(d3.range(rows.length)).range([0, plotHeight]).paddingInner(0.12);

		// Row names at the left.
		var labels = nameColumn.selectAll("text")
			.data(rows)
			.join("text")
			.attr("class", "row-label")
			.attr("x", -10)
			.attr("y", function (_, i) { return y(i) + y.bandwidth() / 2; })
			.attr("dy", "0.35em")
			.attr("text-anchor", "end")
			.text(function (r) { return r.name; })
			.call(chartParts.fit, names.width - 12);

		labels.append("title")
			.text(function (r) { return options.selectTitle ? options.selectTitle(r) : r.name; });

		if (options.onSelect) {
			labels
				.classed("link", true)
				.attr("role", "button")
				.attr("tabindex", 0)
				.on("click", function (event, r) { options.onSelect(r); })
				.on("keydown", function (event, r) {
					if (event.key === "Enter" || event.key === " ") {
						event.preventDefault();
						options.onSelect(r);
					}
				});
		}

		// The box sits in the container, outside what scrolls, so it is never cut off.
		var tooltip = chartParts.tooltip({
			container: container,
			svg: svg,
			margin: {left: names.width, top: body.node().offsetTop + top},
			width: container.clientWidth,
		});

		var cells = [];

		rows.forEach(function (row, i) {
			row.values.forEach(function (value, j) {
				cells.push({row: row, rowIndex: i, yearIndex: j, year: years[j], value: value});
			});
		});

		var marks = plot.append("g")
			.selectAll("rect")
			.data(cells)
			.join("rect")
			.attr("class", function (c) { return c.value === null ? "cell blank" : "cell"; })
			.attr("x", function (c) { return x(c.year); })
			.attr("y", function (c) { return y(c.rowIndex); })
			.attr("width", x.bandwidth())
			.attr("height", y.bandwidth())
			.attr("fill", function (c) { return c.value === null ? null : shade(c.value); });

		chartParts.hover(marks, container, function (event, c) {
			var details = options.details ? options.details(c.row, c.yearIndex) : [];
			var rowsShown = [{name: c.year, color: color, value: c.value === null ? "–" : formatValue(c.value)}]
				.concat(details.map(function (d) { return {name: d.name, color: d.color || null, value: d.value}; }));
			tooltip.show(c.row.name, rowsShown, x(c.year) + x.bandwidth() - scroller.scrollLeft, y(c.rowIndex));
		}, tooltip.hide);

		if (options.onSelect) {
			marks
				.classed("link", function (c) { return Boolean(c.value); })
				.on("click", function (event, c) {
					if (c.value && event.pointerType !== "touch") {
						options.onSelect(c.row, c.yearIndex);
					}
				});
		}

		if (options.flags) {
			var size = Math.min(FLAG_SIZE, x.bandwidth());

			plot.append("g")
				.selectAll("path")
				.data(cells.filter(function (c) { return options.flags.has(c.row, c.yearIndex); }))
				.join("path")
				.attr("class", "flag")
				.attr("d", chartParts.triangle(size))
				.attr("fill", options.flags.color)
				.attr("transform", function (c) {
					return "translate(" + (x(c.year) + x.bandwidth() / 2) + "," + (y(c.rowIndex) + y.bandwidth() / 2) + ")";
				});
		}

		// Years along the bottom, about one label every 60 pixels.
		var every = Math.max(1, Math.ceil(years.length / Math.max(1, Math.floor(plotWidth / 60))));

		plot.append("g")
			.attr("class", "axis")
			.attr("transform", "translate(0," + plotHeight + ")")
			.call(
				d3.axisBottom(x)
					.tickValues(years.filter(function (year) { return year % every === 0; }))
					.tickFormat(d3.format("d"))
					.tickSizeOuter(0)
			);

		if (chartParts.hasProvisional(years, options.provisionalFrom)) {
			var left = x(Math.max(options.provisionalFrom, years[0]));

			plot.append("line")
				.attr("class", "provisional-rule")
				.attr("x1", left)
				.attr("x2", plotWidth)
				.attr("y1", -6)
				.attr("y2", -6);

			plot.append("text")
				.attr("class", "provisional-label")
				.attr("x", plotWidth)
				.attr("y", -10)
				.attr("text-anchor", "end")
				.text("Provisional");
		}

		chartParts.markYears(plot, years, options.marks, x, {plotWidth: plotWidth, plotHeight: plotHeight});

		scroller.scrollLeft = width;
		layout.watchEdges(scroller);
	}

	return {
		draw: draw,
	};
})();
