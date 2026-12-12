'use strict';
const assert = require('node:assert/strict');
const {isGrid, sampleGrid} = require('../static/air-overlay.js');
const grid = {ViDo: [20, 20.4], KinhDo: [105, 105.4], BuocLuoiDo: .4,
  AQI: [[0, 100], [200, 200]], SoDiem: 4};
assert.equal(isGrid(grid), true);
assert.equal(isGrid(require('./fixtures/aqi-hanoi.json')), true);
assert.equal(isGrid(require('./fixtures/aqi-tphcm.json')), true);
assert.equal(isGrid({...grid, ViDo: [], KinhDo: [], AQI: [], SoDiem: 0}), true);
assert.equal(isGrid({...grid, AQI: [[null, null], [null, null]], SoDiem: 0}), true);
const partial = {...grid, AQI: [[0, 100], [200, null]], SoDiem: 3};
assert.equal(isGrid(partial), true);
assert.equal(sampleGrid(partial, 20, 105), 0);
assert.equal(sampleGrid(partial, 20.2, 105.2), null);
const invalid = [null, [], {}, {...grid, SoDiem: 3}, {...grid, SoDiem: true},
  {...grid, SoDiem: '4'}, {...grid, ViDo: []}, {...grid, ViDo: [20]},
  {...grid, ViDo: [20.4, 20]}, {...grid, ViDo: [20, 20]},
  {...grid, ViDo: [20, 20.5]}, {...grid, ViDo: [91, 91.4]},
  {...grid, ViDo: ['20', 20.4]}, {...grid, KinhDo: [181, 181.4]},
  {...grid, AQI: [[0, 100]]}, {...grid, AQI: [null, null]},
  {...grid, AQI: [[0], [200]]}, {...grid, AQI: [[0, 100], [200, true]]},
  {...grid, AQI: [[0, 100], [200, '0']]}, {...grid, AQI: [[0, 100], [200, -1]]},
  {...grid, AQI: [[0, 100], [200, Infinity]]},
  ...[0, -1, null, '0.4', Infinity, NaN].map((step) => ({...grid, BuocLuoiDo: step}))];
invalid.forEach((data) => assert.equal(isGrid(data), false, JSON.stringify(data)));
console.log(`AQI grid checks passed: 8 valid/partial-grid assertions, ${invalid.length} invalid grids.`);
