const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const compiler = require(process.argv[2]);
const runtime = require(process.argv[3]);
const yaml = require(process.argv[4]);

async function check() {
  const input = name => fs.readFileSync(path.join(__dirname, name));
  const schema = yaml.parse(input('example.ksy').toString('utf8'));
  const files = await compiler.compile('javascript', schema, null, false);
  const generated = { exports: {} };
  vm.runInNewContext(files['SmokeExample.js'], {
    module: generated,
    exports: generated.exports,
    require(name) {
      assert.equal(name, 'kaitai-struct/KaitaiStream');
      return runtime.KaitaiStream;
    },
  }, { timeout: 1000 });
  const Parser = generated.exports.SmokeExample;
  const bytes = input('sample.bin');
  const parse = b => new Parser(new runtime.KaitaiStream(Uint8Array.from(b)));
  const data = parse(bytes);
  assert.equal(data.version, 7);
  assert.throws(() => parse(Buffer.from('BAD\x07')), runtime.KaitaiStream.ValidationNotEqualError);
  console.log(JSON.stringify({ parser: 'SmokeExample', version: data.version, rejectedWrongMagic: true }));
}

check().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
