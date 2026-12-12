'use strict';

const assert = require('node:assert/strict');
const {parse} = require('../static/time.js');

const valid = [
  ['2024-02-29T00:30:00+07:00', '2024-02-28T17:30:00.000Z'],
  ['2000-02-29T00:30:00', '2000-02-28T17:30:00.000Z'],
  ['2025-10-02 00:30', '2025-10-01T17:30:00.000Z'],
  ['2025-10-01T17:30Z', '2025-10-01T17:30:00.000Z'],
  ['2025-10-01t17:30:00z', '2025-10-01T17:30:00.000Z'],
  [' 2025-10-01T09:30:00-08:00 ', '2025-10-01T17:30:00.000Z'],
  ['2025-10-02T00:30:00.123456+07:00', '2025-10-01T17:30:00.123Z'],
  ['2025-12-31T23:59:59Z', '2025-12-31T23:59:59.000Z'],
  ['0099-01-01T00:00:00Z', '0099-01-01T00:00:00.000Z'],
];
for (const [source, expected] of valid) {
  assert.equal(parse(source)?.toISOString(), expected, source);
}
const invalid = [
  null, undefined, true, false, 0, 1760000000000, [], {}, '', 'not-a-date',
  '12/06/2026', '2025-10-02', '0000-01-01T00:00:00Z',
  '1900-02-29T00:00:00Z', '2026-02-29T00:30:00+07:00',
  '2025-02-30T00:30:00Z', '2025-04-31T00:30:00',
  '2025-00-01T00:00Z', '2025-13-01T00:00Z', '2025-01-00T00:00Z',
  '2025-10-02T24:00:00Z', '2025-10-02T00:60:00Z', '2025-10-02T00:00:60Z',
  '2025-10-02T00:30:00+24:00', '2025-10-02T00:30:00+07:60',
];
for (const source of invalid) assert.equal(parse(source), null, String(source));
assert.equal(parse('2024-02-29', {dateOnly: true})?.toISOString(), '2024-02-28T17:00:00.000Z');
assert.equal(parse('2025-02-29', {dateOnly: true}), null);
assert.equal(parse('2025-02-30', {dateOnly: true}), null);
console.log(`${valid.length + invalid.length + 3} frontend timestamp checks passed`);
