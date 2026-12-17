/*
 * A line chart of papers per year, drawn with D3 (https://d3js.org).
 *
 *   chart.draw(container, series, options)
 *
 * series is a list of {name, color, counts: [{year, papers}, ...]}, all
 * covering the same years. options.yLabel is the y axis title.
 *
 * Hovering shows a dashed line at the nearest year and a box with every
 * term's count for that year. When there are four lines or fewer, each is
 * also labelled at its right end.
 */

var chart = (function () {
	var MARGIN = {top: 16, right: 16, bottom: 36, left: 64};
	var END_LABEL_WIDTH = 170;
	var LABEL_GAP = 14;

	function draw(container, series, options) {
		options = options || {};
		container.innerHTML = "";

		if (!series.length || !series[0].counts.length) {
			return;
		}

		// Names at the line ends need room: on a narrow screen the chosen-term chips are the legend.
		var labelled = series.length <= 4 && container.clientWidth >= 640;
		var width = container.clientWidth;
		var height = container.clientHeight;
		var right = MARGIN.right + (labelled ? END_LABEL_WIDTH : 0);
		var plotWidth = Math.max(100, width - MARGIN.left - right);
		var plotHeight = Math.max(100, height - MARGIN.top - MARGIN.bottom);

		var years = series[0].counts.map(function (d) { return d.year; });
		var maxPapers = d3.max(series, function (s) {
			return d3.max(s.counts, function (d) { return d.papers; });
		});

		// Scales: years left to right, papers bottom to top from zero.
		var x = d3.scaleLinear()
			.domain(d3.extent(years))
			.range([0, plotWidth]);

		if (years.length === 1) {
			x.domain([years[0] - 1, years[0] + 1]);
		}

		var y = d3.scaleLinear()
			.domain([0, Math.max(1, maxPapers)])
			.nice()
			.range([plotHeight, 0]);

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", "Papers per year for " + series.map(function (s) { return s.name; }).join(", "));

		var plot = svg.append("g")
			.attr("transform", "translate(" + MARGIN.left + "," + MARGIN.top + ")");

		// Light horizontal grid lines behind everything.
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
			.call(d3.axisLeft(y).ticks(6).tickFormat(d3.format(",d")).tickSizeOuter(0));

		if (options.yLabel) {
			svg.append("text")
				.attr("class", "axis-title")
				.attr("transform", "rotate(-90)")
				.attr("x", -(MARGIN.top + plotHeight / 2))
				.attr("y", 14)
				.attr("text-anchor", "middle")
				.text(options.yLabel);
		}

		// One line per term.
		var line = d3.line()
			.x(function (d) { return x(d.year); })
			.y(function (d) { return y(d.papers); });

		plot.selectAll(".line")
			.data(series)
			.join("path")
			.attr("class", "line")
			.attr("stroke", function (s) { return s.color; })
			.attr("d", function (s) { return line(s.counts); });

		if (labelled) {
			drawEndLabels(plot, series, x, y, plotWidth, plotHeight);
		}

		addHover(container, plot, series, x, y, years, plotWidth, plotHeight);
	}

	// Names at the right end of each line, nudged apart so they never overlap.
	function drawEndLabels(plot, series, x, y, plotWidth, plotHeight) {
		var labels = series.map(function (s) {
			var last = s.counts[s.counts.length - 1];
			return {name: s.name, color: s.color, target: y(last.papers)};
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
	function addHover(container, plot, series, x, y, years, plotWidth, plotHeight) {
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
				.attr("cy", function (s) { return y(s.counts[index].papers); })
				.style("display", null);

			// Biggest count first, so the box reads top to bottom like the lines.
			var rows = series
				.map(function (s) { return {name: s.name, color: s.color, papers: s.counts[index].papers}; })
				.sort(function (a, b) { return b.papers - a.papers; });

			tooltip.html("");
			tooltip.append("div").attr("class", "year").text(year);

			rows.forEach(function (r) {
				var row = tooltip.append("div").attr("class", "row");
				row.append("span").attr("class", "swatch").style("background", r.color);
				row.append("span").text(r.name);
				row.append("span").attr("class", "value").text(d3.format(",d")(r.papers));
			});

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
