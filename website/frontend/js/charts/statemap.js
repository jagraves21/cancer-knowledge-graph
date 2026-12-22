/*
 * A map of the US states, each shaded by a value, drawn with D3 and the
 * US Atlas states (vendor/us-atlas, already projected to a 975 by 610
 * box) through TopoJSON Client (vendor/topojson-client).
 *
 *   stateMap.draw(container, values, options)
 *
 * values maps a state's name, as the atlas spells it (such as
 * "Massachusetts" or "District of Columbia"), to its value; a state not
 * in values is drawn blank.
 *
 * options:
 *   color            the color of the highest value (default --series-1)
 *   formatValue(v)   tooltip and legend text (default: whole numbers with commas)
 *   details(name)    extra tooltip rows [{name, value}] for a state
 *   legendLabel      what the shading means, beside the legend
 *   label            what the map shows, for screen readers
 *
 * Shading runs on a square-root scale from the page background to color,
 * as in the heatmap, so one large state does not wash out the rest. The
 * atlas is fetched once and kept; draw returns a promise that settles
 * once the map is drawn.
 */

var stateMap = (function () {
	var ATLAS = "vendor/us-atlas/states-albers-10m.json";
	var WIDTH = 975;
	var HEIGHT = 610;

	var atlas = null;

	function load() {
		if (!atlas) {
			atlas = d3.json(ATLAS).catch(function (error) {
				atlas = null;
				throw error;
			});
		}

		return atlas;
	}

	async function draw(container, values, options) {
		options = options || {};

		var topology = await load();

		container.innerHTML = "";

		if (!container.clientWidth) {
			return;
		}

		var formatValue = options.formatValue || d3.format(",d");
		var styles = getComputedStyle(document.documentElement);
		var background = styles.getPropertyValue("--surface-1").trim() || "#ffffff";
		var color = options.color || util.colorFor(1);
		var max = d3.max(Object.values(values)) || 1;
		var shade = d3.scaleSequentialSqrt(d3.interpolateLab(background, color)).domain([0, max]);

		var states = topojson.feature(topology, topology.objects.states).features;
		var borders = topojson.mesh(topology, topology.objects.states, function (a, b) { return a !== b; });
		var path = d3.geoPath();

		chartParts.rampLegend(container, shade, max, formatValue, options.legendLabel);

		var svg = d3.select(container)
			.append("svg")
			.attr("viewBox", [0, 0, WIDTH, HEIGHT].join(" "))
			.attr("role", "img")
			.attr("aria-label", options.label || "Map of the US states");

		var box = d3.select(container)
			.append("div")
			.attr("class", "tooltip")
			.style("display", "none");

		var shapes = svg.append("g")
			.selectAll("path")
			.data(states)
			.join("path")
			.attr("class", function (d) { return values[d.properties.name] ? "state" : "state blank"; })
			.attr("d", path)
			.attr("fill", function (d) {
				var value = values[d.properties.name];
				return value ? shade(value) : null;
			});

		chartParts.hover(shapes, container, function (event, d) {
			var name = d.properties.name;
			var value = values[name];
			var rows = [{name: name, color: value ? shade(value) : null, value: value ? formatValue(value) : "–"}];

			if (options.details) {
				rows = rows.concat(options.details(name).map(function (row) { return {name: row.name, color: null, value: row.value}; }));
			}

			showTooltip(box, container, rows, event);
		}, function () { box.style("display", "none"); });

		svg.append("path")
			.attr("class", "state-borders")
			.attr("d", path(borders));
	}

	function showTooltip(box, container, rows, event) {
		box.html("");

		rows.forEach(function (r, index) {
			if (index === 0) {
				box.append("div").attr("class", "year").text(r.name + ": " + r.value);
				return;
			}

			var row = box.append("div").attr("class", "row reference");
			row.append("span").attr("class", "swatch");
			row.append("span").text(r.name);
			row.append("span").attr("class", "value").text(r.value);
		});

		var bounds = container.getBoundingClientRect();
		var size = box.style("display", null).node().getBoundingClientRect();
		var left = event.clientX - bounds.left + 14;
		var top = event.clientY - bounds.top + 14;

		if (left + size.width > bounds.width) {
			left = event.clientX - bounds.left - 14 - size.width;
		}

		box.style("left", Math.max(0, left) + "px").style("top", Math.max(0, top) + "px");
	}

	return {draw: draw};
})();
