/* Plotly in the colours of the frontend's charts. */
const CHART_COLORS = {
  accent: "#fbbf24",
  positive: "#22d35e",
  negative: "#fb7185",
  // The palette of ui-styles, then a lighter shade of each
  series: [
    "#4da6ff", "#22d35e", "#fbbf24", "#a78bfa", "#fb7185", "#2dd4bf", "#f97316", "#a3e635", "#38bdf8",
    "#a6d2ff", "#91e9af", "#fde08f", "#d4c5fd", "#fdb8c2", "#96eadf", "#fcb98a", "#d1f39a", "#9cdefc",
  ],
};

/**
 * Load a figure and draw it into the element, replacing an earlier one.
 * `restyle` may change the figure before it is drawn.
 */
async function drawChart(id, url, restyle, emptyText = "No data available yet") {
  const element = document.getElementById(id);
  const fig = await (await fetch(url)).json();
  if (!fig.data || !fig.data.length) {
    Plotly.purge(element);
    element.innerHTML = '<div class="ui-empty"><span class="material-icons" aria-hidden="true">show_chart</span><p></p></div>';
    element.querySelector("p").textContent = emptyText;
    return;
  }
  if (element.querySelector(".ui-empty")) element.replaceChildren();

  const axis = {
    gridcolor: "rgba(255, 255, 255, 0.07)",
    linecolor: "rgba(255, 255, 255, 0.07)",
    zeroline: false,
  };
  const server = fig.layout || {};
  fig.layout = {
    ...server,
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    font: { color: "#7a93b0", family: "Outfit, sans-serif", size: 11 },
    margin: { t: 16, b: 32, l: 56, r: 16 },
    xaxis: { ...server.xaxis, ...axis },
    yaxis: { ...server.yaxis, ...axis },
    hoverlabel: {
      bgcolor: "#111826",
      bordercolor: "rgba(255, 255, 255, 0.13)",
      font: { color: "#c8d4e8", family: "Outfit, sans-serif" },
    },
  };
  restyle(fig);
  await Plotly.react(element, fig.data, fig.layout, { responsive: true, displayModeBar: false });
}

/** Colours for the slices of a pie, handed out from the largest to the smallest. */
function sliceColors(values) {
  const colors = [];
  values
    .map((value, index) => ({ value, index }))
    .sort((a, b) => b.value - a.value)
    .forEach(({ index }, rank) => {
      colors[index] = CHART_COLORS.series[rank % CHART_COLORS.series.length];
    });
  return colors;
}

function restyleLine(fig, color = CHART_COLORS.accent) {
  Object.assign(fig.data[0], { line: { color, width: 2 } });
}
