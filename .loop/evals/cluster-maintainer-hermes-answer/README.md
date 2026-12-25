---
type: eval
title: 'Eval: cluster-maintainer-hermes-answer'
description: 'Definition of done for cluster-maintainer-hermes-answer: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-25T22:39:30+00:00'
slug: cluster-maintainer-hermes-answer
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 8e6e9e5a47e1787851325536ce80098ff4d165404f76d86a980a35386efca602
  at: '2026-12-25T22:39:30+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: for the same question, Hermes gets the cause and the next step of the diagnosis without the evidence, and the operator gets all three
  Fails when: in the new test in internal/diagnostician, over A2A on the handler that NewHandler returns, with one fake model that reads a log line and answers under the three headings, the reply to hermes lacks the cause or the next step, or it or a later GetTask by hermes holds the evidence or the log line; or the reply to operator lacks any of the three parts; or the instruction sent to the model lacks one of the three headings that the code looks for
- r2: only the callers operator and orchestrator get the full answer, and every other name gets the short one
  Fails when: in the new test in internal/diagnostician, over A2A with the same fake model, the reply to operator or orchestrator lacks the evidence, or the reply to a caller named hermes, hermse, Operator or operator2 holds it
- r3: a cause or next step that copies log text or holds a secret is withheld from Hermes, with a note that the operator can ask for it
  Fails when: in the new test in internal/diagnostician, over A2A as hermes, a part gets through, or is dropped without the note, when it holds one of these from a tool result of that run: five words in a row from the middle of a longer log line, the same five words in other case, five words that a line break separates in the log line, a whole log line of exactly three words, or a whole Nomad event message of exactly three words; or when it holds a token that secrets.Found knows; each tried in the cause and in the next step; or the other, clean part does not arrive
- r4: a cause in the model's own words is not withheld for a small overlap with what the tools returned
  Fails when: in the new test in internal/diagnostician, over A2A as hermes, a cause is withheld that holds only one of these: four words in a row from a longer log line, a whole log line of two words, the name of a job and of a node, or the search_logs sentence 'no lines match in this window'; or a reply holds the evidence
- r5: an answer that does not hold each of the three headings exactly once is withheld from Hermes whole
  Fails when: in the new test in internal/diagnostician, over A2A as hermes, any text of the model gets through, or the note that the operator can ask for it is missing, when the model's answer has no headings, or lacks only the cause, only the evidence or only the next step heading, or holds all three with only the cause, only the evidence or only the next step heading a second time, among them a next step heading inside the evidence
- r6: the conversation kept for Hermes holds only what Hermes was sent, so a second question cannot get out what was withheld
  Fails when: in the new test in internal/diagnostician, after a first answer whose cause copied a log line, the model request for a second question by hermes in the same conversation holds that line, the withheld cause or the evidence, or lacks the short answer that hermes was sent; or the same request for operator lacks the full first answer
- r7: Hermes gets a cause that repeats a remembered conclusion, but not a remembered fact's evidence
  Fails when: in the new test in internal/diagnostician, over A2A as hermes, with a stand-in for Grafeo that holds one fact and a model that calls recall, a cause equal to the fact's text is withheld, also when remember refused a duplicate of that fact in the same run; or a cause with five words in a row from the fact's evidence gets through
- r8: remember refuses a conclusion or a fix that copies log text of the same run, and asks for it in other words
  Fails when: in the new test in internal/diagnostician, with a stand-in for Grafeo, remember writes a fact, or refuses it without asking for other words, when its text or its fix holds five words in a row from a log line of that run, or a whole log line or Nomad event message of three words; or it refuses a fact in which only the evidence holds that log text
- r9 (judgment): applications/cluster-maintainer/README.md says what Hermes gets, what still gets through, and that a memory from before this change must start empty
  Fails when: the README does not say that Hermes gets only the cause and the next step; or leaves out one of the four things that still get through: a log line in other words, a piece shorter than five words, a whole line of one or two words, and the names of jobs and nodes; or does not say to start an older memory empty; or still describes the full answer for Hermes
- r10: the repository's gates pass
  Fails when: pre-commit, which runs gofmt, go vet and all Go tests of the module, the CLI tests or kmctl check fails
