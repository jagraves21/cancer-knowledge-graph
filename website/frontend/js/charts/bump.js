/*
 * A bump chart: ranks over a few periods, one line per item, drawn with
 * D3 (https://d3js.org) and chartParts (shared.js). Rank 1 is at the top.
 *
 *   bumpChart.draw(container, columns, series, options)
 *
 * columns is a list of period names, left to right. series is a list of
 * {name, color, ranks: [{rank, value}, ...]}, one entry per column; rank is
 * null where the item is not ranked, which leaves a gap in its line. A
 * series without a color is drawn in the reference gray.
 *
 * options:
 *   formatValue(v)   tooltip text for a value (default: whole numbers with commas)
 *   shortColumns     shorter period names, for a phone
 *   selected         the ui of the series to make stand out
 *   onSelect(s)      called when a series' name is clicked
 *   label            what the chart shows, for screen readers
 *
 * Names sit at both ends: at the left by the first rank and at the right
 * by the last, or on a phone only at the right. Hovering a line or a name
 * brings it forward and fades the rest; the tooltip lists its rank and
 * value in every period. The chart sets its own height from the number of ranks.
 */

var bumpChart = (function () {
	var ROW_HEIGHT = 28;
	var MARGIN = {top: 36, right: 190, bottom: 12, left: 190};
	var NARROW_MARGIN = {top: 36, right: 168, bottom: 12, left: 14};

	function draw(container, columns, series, options) {
		options = options || {};
		container.innerHTML = "";

		if (!columns.length || !series.length || !container.clientWidth) {
			return;
		}

		var formatValue = options.formatValue || d3.format(",d");
		var maxRank = d3.max(series, function (s) { return d3.max(s.ranks, function (r) { return r.rank; }); }) || 1;
		var narrow = chartParts.isNarrow(container);
		var margin = narrow ? NARROW_MARGIN : MARGIN;
		var names = narrow && options.shortColumns ? options.shortColumns : columns;
		var width = container.clientWidth;
		var plotWidth = Math.max(120, width - margin.left - margin.right);
		var plotHeight = (maxRank - 1) * ROW_HEIGHT;
		var height = plotHeight + margin.top + margin.bottom + ROW_HEIGHT / 2;

		container.style.height = height + "px";

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", options.label || "Ranks by period");

		var plot = svg.append("g").attr("transform", "translate(" + margin.left + "," + margin.top + ")");
		var frame = {container: container, svg: svg, plot: plot, margin: margin, width: width, plotWidth: plotWidth, plotHeight: plotHeight};

		var x = d3.scalePoint().domain(d3.range(columns.length)).range([0, plotWidth]).padding(columns.length === 1 ? 0.5 : 0);
		var y = function (rank) { return (rank - 1) * ROW_HEIGHT; };

		// Period names along the top, with a faint rule down each.
		names.forEach(function (column, i) {
			plot.append("line")
				.attr("class", "column-rule")
				.attr("x1", x(i))
				.attr("x2", x(i))
				.attr("y1", -8)
				.attr("y2", plotHeight + 8);

			plot.append("text")
				.attr("class", "column-label")
				.attr("x", x(i))
				.attr("y", -18)
				.attr("text-anchor", "middle")
				.text(column);
		});

		var tooltip = chartParts.tooltip(frame);

		var line = d3.line()
			.defined(function (r) { return r.rank !== null; })
			.x(function (r) { return x(r.index); })
			.y(function (r) { return y(r.rank); })
			.curve(d3.curveMonotoneX);

		// Gray lines first, so colored ones are drawn over them.
		var ordered = series.slice().sort(function (a, b) { return (a.color ? 1 : 0) - (b.color ? 1 : 0); });

		var groups = plot.selectAll(".bump")
			.data(ordered)
			.join("g")
			.attr("class", function (s) { return "bump" + (s.color ? "" : " reference") + (options.selected && s.ui === options.selected ? " selected" : ""); });

		groups.append("path")
			.attr("class", "bump-line")
			.attr("stroke", function (s) { return s.color || null; })
			.attr("d", function (s) {
				return line(s.ranks.map(function (r, index) { return {rank: r.rank, index: index}; }));
			});

		groups.selectAll("circle")
			.data(function (s) {
				return s.ranks
					.map(function (r, index) { return {rank: r.rank, index: index, series: s}; })
					.filter(function (r) { return r.rank !== null; });
			})
			.join("circle")
			.attr("cx", function (r) { return x(r.index); })
			.attr("cy", function (r) { return y(r.rank); })
			.attr("r", 4.5)
			.attr("fill", function (r) { return r.series.color || null; });

		// Names: at the left by the first rank, at the right by the last.
		groups.each(function (s) {
			var group = d3.select(this);
			var first = s.ranks.findIndex(function (r) { return r.rank !== null; });
			var last = s.ranks.length - 1 - s.ranks.slice().reverse().findIndex(function (r) { return r.rank !== null; });

			if (first === -1) {
				return;
			}

			[[first, "end", -10], [last, "start", 10]].forEach(function (end) {
				if (narrow && end[1] === "end" && columns.length > 1) {
					return;
				}

				if (end[0] === last && end[0] === first && end[1] === "end" && columns.length > 1) {
					return; // Ranked in one period only: one name, on the right.
				}

				var text = group.append("text")
					.attr("class", "bump-label")
					.attr("x", x(end[0]) + end[2])
					.attr("y", y(s.ranks[end[0]].rank))
					.attr("dy", "0.35em")
					.attr("text-anchor", end[1])
					.text(s.ranks[end[0]].rank + ". " + s.name)
					.call(chartParts.fit, (end[1] === "end" ? margin.left : margin.right) - 12);

				if (options.onSelect && s.selectable !== false) {
					text.attr("class", "bump-label link")
						.attr("tabindex", 0)
						.attr("role", "button")
						.on("click", function () { options.onSelect(s); })
						.on("keydown", function (event) {
							if (event.key === "Enter" || event.key === " ") {
								event.preventDefault();
								options.onSelect(s);
							}
						});
				}
			});
		});

		// Hover: bring one line forward, fade the rest, and list its ranks.
		var focused = null;

		chartParts.hover(groups, container, function (event, s) {
			if (focused === s) {
				return;
			}

			focused = s;
			plot.classed("focused", true);
			groups.classed("focus", function (other) { return other === s; });

			var rows = columns.map(function (column, i) {
				var r = s.ranks[i];
				return {
					name: column,
					color: s.color,
					value: r.rank === null ? "–" : "#" + r.rank + " · " + formatValue(r.value),
				};
			});

			var lastRank = d3.max(s.ranks, function (r) { return r.rank; }) || 1;
			tooltip.show(s.name, rows, plotWidth / 2, y(lastRank));
		}, function () {
			focused = null;
			plot.classed("focused", false);
			groups.classed("focus", false);
			tooltip.hide();
		});
	}

	return {
		draw: draw,
	};
})();
