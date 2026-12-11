---
type: eval
title: 'Eval: tf-validate-offline'
description: 'Definition of done for tf-validate-offline: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:47:19+00:00'
slug: tf-validate-offline
signoff:
  signer: delegated:jasperginn@gmail.com/tf-validate-offline-driver
  hash: b93f0e1af514517559212f47a81df570f2f52caea741f1b55d49257278b7719e
  at: '2026-12-11T17:47:19+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A fresh root whose providers are in the shared plugin directory inits with -plugin-dir from it and validates, with no networked init.
  Fails when: the script runs any init without -plugin-dir, or any call other than one -plugin-dir init and one validate per root, when the shared directory holds the provider
- r2: On a miss, one networked init fills a fill.* staging directory beside the shared one, the entry is renamed into the shared directory, the root inits again from it and validates, and the next root needs no networked init.
  Fails when: the networked init's TF_PLUGIN_CACHE_DIR is not a fill.* directory beside the shared one, the entry is missing from the shared directory afterwards, a staging directory is left, or the call order differs
- r3: A networked fill cut off partway exits non-zero and leaves no entry in the shared directory, no staging directory and no .terraform/.
  Fails when: the script exits 0, or the partial entry appears in the shared directory, or a fill.* or .terraform/ directory is left
- r4: With real terraform and the network cut, a root whose lock file pins example/fake 1.0.0 gets 1.0.0 installed from the shared directory even though 1.1.0 is also there.
  Fails when: the script exits non-zero, or any version other than exactly 1.0.0 is installed in either root
- r5: With real terraform and the network cut, cached bytes for the pinned version that differ from the lock file's hash are refused: the script exits non-zero and leaves no .terraform/.
  Fails when: the script exits 0, or a .terraform/ is left in the first root
- r6: A root that already has .terraform/ is validated without init and keeps its directory, and staging left by a killed run more than a day ago is removed while newer staging stays.
  Fails when: an initialized root is initialized or its .terraform/ changes, or the old fill.* directory survives, or the recent one is removed
