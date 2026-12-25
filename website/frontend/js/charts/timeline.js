/*
 * Several yearly measures one above the other over the same years, each
 * with its own scale, built from chartParts (shared.js).
 *
 *   timelineChart.draw(container, rows, options)
 *
 * rows is a list of {name, color, values: [{year, value, names}, ...]},
 * all covering the same years, drawn top to bottom as bars. A value may
 * be null (nothing known for that year). names is an optional list of
 * what the value counts, shown in the tooltip.
 *
 * Options of a row:
 *   format(v)        axis and tooltip text (default: whole numbers with commas)
 *
 * options:
 *   label            what the chart shows, for screen readers
 *   provisionalFrom  first year whose numbers are provisional, shaded
 *
 * Hovering shows a line through every row at the nearest year and a box
 * with each row's value. The chart sets its own height from the number of rows.
 */

var timelineChart = (function () {
	var ROW_HEIGHT = 132;
	var NARROW_ROW_HEIGHT = 112;
	var TITLE_HEIGHT = 30; // above each row's bars, for its name
	var MAX_NAMES = 6;

	function draw(container, rows, options) {
		options = options || {};
		container.innerHTML = "";

		if (!rows.length || !rows[0].values.length || !container.clientWidth) {
			return;
		}

		var rowHeight = chartParts.isNarrow(container) ? NARROW_ROW_HEIGHT : ROW_HEIGHT;

		container.style.height = rows.length * rowHeight + 60 + "px";

		var frame = chartParts.frame(container, {label: options.label});
		var plot = frame.plot;
		var years = rows[0].values.map(function (d) { return d.year; });
		var step = frame.plotHeight / rows.length;

		// Half a year either side, so the first and last bars are whole.
		var x = d3.scaleLinear()
			.domain([years[0] - 0.5, years[years.length - 1] + 0.5])
			.range([0, frame.plotWidth]);
		var barWidth = Math.max(1, Math.min(28, (frame.plotWidth / years.length) * 0.78));
		var provisionalFrom = chartParts.hasProvisional(years, options.provisionalFrom) ? options.provisionalFrom : null;

		if (provisionalFrom !== null) {
			chartParts.provisionalBand(plot, x, years, provisionalFrom, frame);
		}

		rows.forEach(function (row, index) {
			drawRow(plot, row, index * step + TITLE_HEIGHT, step - TITLE_HEIGHT, x, barWidth, frame);
		});

		chartParts.yearAxis(plot, x, years, frame);
		addHover(frame, rows, x, years, provisionalFrom);
	}

	function drawRow(plot, row, top, height, x, barWidth, frame) {
		var format = row.format || d3.format(",d");
		var most = d3.max(row.values, function (d) { return d.value; }) || 0;
		var y = d3.scaleLinear().domain([0, most || 1]).nice(3).range([height, 0]);
		// Counts have no halves.
		var ticks = y.ticks(3).filter(function (v) { return row.format || Number.isInteger(v); });
		var group = plot.append("g").attr("transform", "translate(0," + top + ")");

		group.append("g")
			.attr("class", "grid")
			.call(d3.axisLeft(y).tickValues(ticks).tickSize(-frame.plotWidth).tickFormat(""));

		group.append("g")
			.attr("class", "axis")
			.call(d3.axisLeft(y).tickValues(ticks).tickFormat(format).tickSizeOuter(0));

		group.selectAll(".timeline-bar")
			.data(row.values.filter(function (d) { return d.value; }))
			.join("rect")
			.attr("class", "timeline-bar")
			.attr("x", function (d) { return x(d.year) - barWidth / 2; })
			.attr("y", function (d) { return y(d.value); })
			.attr("width", barWidth)
			.attr("height", function (d) { return height - y(d.value); })
			.attr("fill", row.color);

		group.append("text")
			.attr("class", "timeline-name")
			.attr("y", -10)
			.text(row.name);
	}

	function addHover(frame, rows, x, years, provisionalFrom) {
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
			var pointer = d3.pointer(event, plot.node());
			var index = d3.minIndex(years, function (year) { return Math.abs(x(year) - pointer[0]); });
			var year = years[index];
			var lines = [];

			rows.forEach(function (row) {
				var item = row.values[index];
				var known = item.value !== null && item.value !== undefined;
				var names = item.names || [];

				lines.push({name: row.name, color: row.color, value: known ? (row.format || d3.format(",d"))(item.value) : "–"});

				names.slice(0, MAX_NAMES).forEach(function (name) {
					lines.push({name: chartParts.truncate(name, 34), color: "transparent", value: ""});
				});

				if (names.length > MAX_NAMES) {
					lines.push({name: "and " + (names.length - MAX_NAMES) + " more", color: "transparent", value: ""});
				}
			});

			crosshair.attr("x1", x(year)).attr("x2", x(year)).style("display", null);
			tooltip.show(year + (provisionalFrom !== null && year >= provisionalFrom ? " (provisional)" : ""), lines, x(year), pointer[1]);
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
