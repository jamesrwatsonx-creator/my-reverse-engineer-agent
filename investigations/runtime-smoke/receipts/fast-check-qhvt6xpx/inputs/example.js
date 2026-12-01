const assert = require('node:assert/strict');
const fc = require(process.argv[2]);

const property = candidate => fc.property(fc.integer({ min: 1, max: 100 }), n => candidate(n) === n * 2);
const options = { seed: 619, numRuns: 20 };
const bad = fc.check(property(n => n + 1), options);
const good = fc.check(property(n => n + n), options);

assert.equal(bad.failed, true);
assert.deepEqual(bad.counterexample, [2]);
assert.equal(good.failed, false);
assert.equal(good.numRuns, options.numRuns);
console.log(JSON.stringify({ seed: options.seed, counterexample: bad.counterexample, goodRuns: good.numRuns }));
