import { Chart, BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend } from 'chart.js';

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend);

const numbers = new Intl.NumberFormat('es-PE');
const charts = [];

function chartData(table, limit) {
  const rows = Array.from(table.tBodies[0].rows).slice(0, limit);
  const headers = table.tHead.querySelectorAll('th:not(:first-child):not([data-extra])');
  return {
    labels: rows.map(row => row.cells[0].textContent.trim()),
    datasets: Array.from(headers, (header, index) => ({
      label: header.textContent.trim(),
      data: rows.map(row => Number(row.cells[header.cellIndex].textContent)),
      backgroundColor: ['#168879', '#4285bb'][index],
      maxBarThickness: 25,
      borderRadius: 3
    }))
  };
}

function chartOptions(figure, data) {
  const ranking = figure.dataset.layout === 'ranking';
  const stacked = ranking && data.datasets.length > 1;
  const quantity = {
    beginAtZero: true, stacked, ticks: {precision: 0, maxTicksLimit: 6},
    title: {display: true, text: figure.dataset.carteraChart}
  };
  const categories = {stacked, grid: {display: false}, ticks: {maxRotation: 0}};
  return {
    responsive: true, maintainAspectRatio: false, locale: 'es-PE',
    animation: false, indexAxis: ranking ? 'y' : 'x',
    interaction: {mode: 'index', intersect: false, axis: ranking ? 'y' : 'x'},
    scales: ranking ? {x: quantity, y: categories} : {x: categories, y: quantity},
    plugins: {
      legend: {display: data.datasets.length > 1, position: 'bottom',
        labels: {usePointStyle: true, pointStyle: 'rectRounded', boxWidth: 10}},
      tooltip: {callbacks: {footer: items => stacked && items.length
        ? 'Total visible: ' + numbers.format(items.reduce((sum, item) => sum + item.parsed.x, 0)) : ''}}
    }
  };
}

function applyTheme(chart) {
  const dark = document.documentElement.dataset.effectiveTheme === 'dark';
  const ink = dark ? '#d9e7f1' : '#374a60';
  for (const axis of Object.values(chart.options.scales)) {
    axis.ticks.color = ink;
    axis.title.color = ink;
    axis.grid.color = dark ? '#41525e' : '#dbe3e8';
  }
  chart.options.plugins.legend.labels.color = ink;
  chart.update('none');
}

for (const figure of document.querySelectorAll('[data-cartera-chart]')) {
  const table = figure.querySelector('table');
  const data = chartData(table, Number(figure.dataset.limit) || table.rows.length);
  if (!data.labels.length) continue;
  const chart = new Chart(figure.querySelector('canvas'), {
    type: 'bar', data, options: chartOptions(figure, data)
  });
  applyTheme(chart);
  charts.push(chart);
  figure.querySelector('details').open = false;
}

new MutationObserver(() => charts.forEach(applyTheme)).observe(document.documentElement, {
  attributes: true, attributeFilter: ['data-effective-theme']
});
