---
type: eval
title: 'Eval: c4-drawio'
description: 'Definition of done for c4-drawio: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T07:48:12+00:00'
slug: c4-drawio
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: fc230e778954ebbec8c812de0a9790e568ab0f6c78b22c4e6a384d9b58b87459
  at: '2026-11-29T07:48:12+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: cluster-c4.md has no Mermaid block and embeds five .drawio.png images from .okf/architecture/cluster-c4/, each of which exists and carries an embedded draw.io diagram
  Fails when: the page still holds a mermaid block, embeds fewer than five images, links an image that does not exist, or an image has no embedded mxGraphModel
- r2: every edge in every embedded diagram has a source cell, a target cell and a non-empty label, and no cell sets labelWidth
  Fails when: an edge lacks a source or target, an edge's label is empty, or any cell style contains labelWidth
- r3: every nomad_job resource in both Terraform roots is the id of a vertex on one of the four container diagrams, and no vertex id names memex
  Fails when: a nomad_job resource name is not a vertex id on edge, data, ai or observability, or a vertex id contains memex
- r4 (judgment): the rendered diagrams show no relationship label on a box or on another label, and no line running through a box
  Fails when: a reviewer looking at each .drawio.png finds a label overlapping a box or another label, or a line crossing a box
