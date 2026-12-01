# Adapter contract

The pure planner emits `provider_execution_allowed: false`. Explicit adapter commands run owned inputs and write to the selected investigation. Operator approval, source freshness, exact package versions, and scoped license review precede execution. The adapters accept the repository-owned fixtures defined in [smoke_tools.json](../registry/smoke_tools.json). Review fixture code before execution and keep approval references free of secrets.

```sh
python -m pip install -r requirements-runtime.txt
npm install --prefix /tmp/rea-fast-check --ignore-scripts fast-check@4.3.0 pure-rand@7.0.1
python adapters/fastcheck_adapter.py --slug runtime-smoke --gap-id fast-check --fixture fixtures/smoke/fastcheck/example.js --node-modules /tmp/rea-fast-check/node_modules --approval-ref local-owned-smoke
```

Supply a real approval reference for each run. The CLI exits with 0 for a passing oracle, 1 for a failed run or invalid invocation, and 2 when a gate blocks launch. Each valid invocation retains a receipt and attempt. A missing executable, missing package, incompatible package, missing approval, or restricted lane yields `BLOCKED`. A blocked receipt uses a null exit code because the provider never started. A timeout uses the runner exit code 124. A provider may exit 0 and still fail the fixture oracle.

## Receipt and audit

[receipt_schema.json](../registry/receipt_schema.json) defines format 2. Each run gets a unique directory under `investigations/<slug>/receipts/`. It contains the staged inputs, stdout and stderr, result artifact on success, and receipt. SHA-256 digests refer to retained bytes. The aggregate input digest hashes a compact, key-sorted JSON object mapping paths to file digests. Output hashes match the corresponding paths by position. The package digest identifies the reviewed installed distributions through the per-package SHA-256 digests in `provider.json`. Interpreter and transitive environment details are scoped to the recorded host and setup. The host fingerprint contains only OS and architecture. Store no tokens, personal data, or private target artifacts.

The gap attempt points to the receipt using a case-relative `receipt` path and `receipt_sha256`. Audit checks the schema, target, gap, result, artifact paths and hashes for every PASS attempt. Functional PASS also requires evidence and a valid `HELD_OUT_EQUIVALENCE` receipt from an explicitly approved independent test adapter with the current `obligation_id`, the SHA-256 of the exact UTF-8 acceptance text, and a retained comparison artifact at `comparison_artifact_path`. The shipped adapters only produce `SMOKE` receipts. Fixture results leave gap knowledge, functional status and disposition intact. Audit verifies the integrity of retained records. Review scope, held-out test design, provenance and evidence separately.

## Run other providers

Run on POSIX with Python 3.10 or later. Use a dedicated Python environment for each selected install if required.

```sh
npm install --prefix /tmp/rea-kaitai --ignore-scripts kaitai-struct-compiler@0.11.0 kaitai-struct@0.11.0 yaml@2.8.1
python adapters/kaitai_adapter.py --slug runtime-smoke --gap-id kaitai --fixture fixtures/smoke/kaitai/check.js --node-modules /tmp/rea-kaitai/node_modules --approval-ref local-owned-smoke

python -m pip install z3-solver==4.15.4.0
python adapters/z3_adapter.py --slug runtime-smoke --gap-id z3 --fixture fixtures/smoke/z3/check.py --approval-ref local-owned-smoke

python -m pip install pm4py==2.7.19.1
python adapters/pm4py_adapter.py --slug runtime-smoke --gap-id pm4py --fixture fixtures/smoke/pm4py/check.py --approval-ref local-owned-smoke
```

To run the four reviewed tools together, install the Node packages into one local prefix and use the Python environment that contains both solver and process-mining packages.

```sh
npm install --prefix /tmp/rea-runtime --ignore-scripts fast-check@4.3.0 pure-rand@7.0.1 kaitai-struct-compiler@0.11.0 kaitai-struct@0.11.0 yaml@2.8.1
python scripts/orchestrate.py --slug runtime-smoke --node-modules /tmp/rea-runtime/node_modules --approval-ref local-owned-smoke
```

A run with no approval reference produces a kit with deferred selections. The approval reference acknowledges the bounded synthetic smoke scope. Keep per-target authorization, upstream freshness, budget, and license reviews in the original investigation files.

## Promote a smoke result

Run `python scripts/promote_tool.py --receipt <emitted-path> --review` after reviewing the retained receipt, fixture, and license. It checks the registered attempt, retained inputs and output hashes, reviewed pin, package fingerprint, and oracle. A valid failed or blocked receipt records the blocker with its reason. A successful review records `SMOKE_PASSED` and appends an unreviewed learning candidate. Route and policy changes still follow the independent review and regression process. [Learning](LEARNING.md)

## Local smoke license scope

fast-check 4.3.0 and pure-rand 7.0.1 are MIT-licensed. Approval covers local execution of the pinned packages on this repository's synthetic fixture. Review terms and deployment conditions separately before distribution or reuse in an independent build. [fast-check package](https://registry.npmjs.org/fast-check/4.3.0) · [pure-rand package](https://registry.npmjs.org/pure-rand/7.0.1)

Kaitai Struct compiler 0.11.0 is GPL-3.0-or-later, its JavaScript runtime 0.11.0 is Apache-2.0, and YAML 2.8.1 is ISC. The generated parser runs in memory on an original grammar and sample. [Compiler](https://registry.npmjs.org/kaitai-struct-compiler/0.11.0) · [JavaScript runtime](https://registry.npmjs.org/kaitai-struct/0.11.0) · [YAML](https://registry.npmjs.org/yaml/2.8.1)

Z3 Solver 4.15.4.0 records MIT in its Python distribution metadata. PM4Py 2.7.19.1 ships AGPL-3.0 terms. PM4Py approval is limited to local unmodified use against synthetic data. Review obligations independently before distributing a component, offering network access, or including it in a proprietary build. [Z3 distribution](https://pypi.org/project/z3-solver/4.15.4.0/) · [PM4Py distribution](https://pypi.org/project/pm4py/2.7.19.1/)
