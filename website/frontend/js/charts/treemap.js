/*
 * A treemap of one level of a tree, drawn with D3 (https://d3js.org) and
 * chartParts (shared.js): one box per item, its area by value.
 *
 *   treemapChart.draw(container, boxes, options)
 *
 * boxes is a list of {id, name, value, color, lines, rows, zoomable}:
 * value > 0 sets the area, lines are extra text under the name (shown
 * when they fit), rows the tooltip rows [{name, value}], and zoomable
 * marks a box that has items of its own to zoom into.
 *
 * options:
 *   onSelect(box)   called when a box is clicked, or chosen with Enter
 *   label           what the chart shows, for screen readers
 *
 * Text is dark or light, whichever reads better on the box's color.
 */

var treemapChart = (function () {
	var LINE_HEIGHT = 15;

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

	function draw(container, boxes, options) {
		options = options || {};
		container.innerHTML = "";

		boxes = boxes.filter(function (box) { return box.value > 0; });

		if (!boxes.length || !container.clientWidth) {
			return;
		}

		var width = container.clientWidth;
		var height = container.clientHeight;

		var svg = d3.select(container)
			.append("svg")
			.attr("width", width)
			.attr("height", height)
			.attr("role", "img")
			.attr("aria-label", options.label || "Treemap");

		var frame = {container: container, svg: svg, margin: {top: 0, left: 0}, width: width};

		var root = d3.hierarchy({children: boxes})
			.sum(function (d) { return d.value || 0; })
			.sort(function (a, b) { return b.value - a.value; });

		d3.treemap()
			.size([width, height])
			.paddingInner(2)
			.round(true)
			.tile(d3.treemapSquarify)(root);

		var tooltip = chartParts.tooltip(frame);
		var clipPrefix = "treemap-clip-" + Math.random().toString(36).slice(2) + "-";

		var leaves = svg.selectAll("g")
			.data(root.leaves())
			.join("g")
			.attr("class", function (d) { return d.data.zoomable ? "box zoomable" : "box"; })
			.attr("transform", function (d) { return "translate(" + d.x0 + "," + d.y0 + ")"; })
			.attr("tabindex", options.onSelect ? 0 : null)
			.attr("role", options.onSelect ? "button" : null)
			.attr("aria-label", function (d) { return [d.data.name].concat(d.data.lines || []).join(", "); });

		leaves.append("rect")
			.attr("width", function (d) { return Math.max(0, d.x1 - d.x0); })
			.attr("height", function (d) { return Math.max(0, d.y1 - d.y0); })
			.attr("fill", function (d) { return d.data.color; });

		leaves.append("clipPath")
			.attr("id", function (_, i) { return clipPrefix + i; })
			.append("rect")
			.attr("width", function (d) { return Math.max(0, d.x1 - d.x0 - 4); })
			.attr("height", function (d) { return Math.max(0, d.y1 - d.y0); });

		leaves.each(function (d, i) {
			var boxWidth = d.x1 - d.x0;
			var boxHeight = d.y1 - d.y0;

			if (boxWidth < 40 || boxHeight < LINE_HEIGHT + 6) {
				return; // Too small for text; the tooltip still names it.
			}

			var text = d3.select(this).append("text")
				.attr("clip-path", "url(#" + clipPrefix + i + ")")
				.attr("fill", textColor(d.data.color));

			var lines = [d.data.name + (d.data.zoomable ? " ›" : "")].concat(d.data.lines || []);
			var fit = Math.floor((boxHeight - 6) / LINE_HEIGHT);

			lines.slice(0, fit).forEach(function (line, index) {
				text.append("tspan")
					.attr("class", index === 0 ? "box-name" : "box-detail")
					.attr("x", 6)
					.attr("y", 6 + LINE_HEIGHT * index)
					.attr("dy", "0.85em")
					.text(chartParts.truncate(line, Math.max(4, Math.floor((boxWidth - 10) / 6.4))));
			});
		});

		function show(event, d) {
			var rows = (d.data.rows || []).map(function (r) { return {name: r.name, color: null, value: r.value}; });
			var py = Math.min(d.y0, height - 140);
			tooltip.show(d.data.name, rows, Math.min(d.x1, width - 10) - frame.margin.left, py);
		}

		chartParts.hover(leaves, container, show, tooltip.hide)
			.on("focus", show)
			.on("blur", tooltip.hide)
			.on("click", function (event, d) {
				if (options.onSelect) {
					options.onSelect(d.data);
				}
			})
			.on("keydown", function (event, d) {
				if (options.onSelect && (event.key === "Enter" || event.key === " ")) {
					event.preventDefault();
					options.onSelect(d.data);
				}
			});
	}

	return {
		draw: draw,
	};
})();
