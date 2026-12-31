---
type: eval
title: 'Eval: loop-judgements-dataset'
description: 'Definition of done for loop-judgements-dataset: 17 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:13:15+00:00'
slug: loop-judgements-dataset
signoff:
  signer: delegated:jasperginn@gmail.com/planner
  hash: 590f046a31f969d1a4acaca18f59a664f91df0d9b6efd6bd9705782becf4c359
  at: '2026-12-31T10:13:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The feeder's judgement query finds an answered call for each of the six loop questions.
  Fails when: The SQL that feed.py defines for judgements, run over sqlite spans shaped as in spike 1 (path /v1/systemone, both message attributes JSON in a JSON string, operation name chat), does not return exactly one row for each of review.again, review.repeat, review.hides-defect, review.reviewers, ask.route and plan.split. The builder writes this test.
- r2: llm-guard's decision calls never become judgements, even when their text quotes a loop call.
  Fails when: The judgement query returns a row for a /v1/systemone span whose answer holds only llm-guard's policy names, either with a plain state or with a state (string or object) that quotes a plan.split question and its answer; or it fails to return the one real plan.split call stored beside them. The builder writes this test.
- r3: Calls of OpenObserve's own scorers never become judgements, even when their text quotes a loop call.
  Fails when: The judgement query returns a row for a scorer's /v1/systemone span whose question has a name other than the six and whose input quotes a plan.split question and answer; or it fails to return the one real plan.split call stored beside it. The builder writes this test.
- r4: A chat reply that quotes a loop answer is not a judgement.
  Fails when: The judgement query returns a row for a span with path /v1/chat/completions whose output quotes {"plan.split":{"type":"noul","noul":0.8}}; or it fails to return the one real plan.split call stored beside it. The builder writes this test.
- r5: A loop call without an answer gets no item.
  Fails when: The judgement query returns a row for a plan.split span with status 401, the input present and no output attribute; or it fails to return the answered plan.split call stored beside it. The builder writes this test.
- r6: A judgement's item holds the state and the question as input and the model's answer as output, as JSON values.
  Fails when: After a feeder run on one plan.split span whose state is an object with quotes, a newline and non-ASCII text, the posted item is not a manual item, or its input is not an object holding that state unchanged and the plan.split question's definition, or its expectedOutput is a string or lacks the answer's type noul and value 0.8. The builder writes this test.
- r7: A judgement's item says which question was asked, which model answered, who called, and which span it came from.
  Fails when: The item's tags or metadata, taken together, lack the question id plan.split, the model or the caller of the fake span; or its metadata lacks the span's span_id or trace_id. The builder writes this test.
- r8: The same question asked twice about the same state gives two items.
  Fails when: One feeder run over two spans with different span ids and identical input and answer exits nonzero or leaves a number of items other than 2; or a third identical call that arrives before a second run does not bring the total to 3. The builder writes this test.
- r9: A repeated feeder run adds no judgement a second time.
  Fails when: With more than 50 judgement spans (more than one page), the first run does not add every one, or a second run over the same spans exits nonzero or posts any judgement item. The builder writes this test.
- r10: The companion question review.hides-defect-quote gets no item.
  Fails when: A span that answers both review.hides-defect and review.hides-defect-quote does not give exactly one item, for review.hides-defect; or that item's tags or expectedOutput contain the quote question's id or its answer; or a span that answers only review.hides-defect-quote gives an item. The builder writes this test and gets the feeder's rows by running its real judgement query over the spans.
- r11: A judgement whose text holds <masked> is left out of the dataset.
  Fails when: With three answered judgements whose gateway_masked is false, one with <masked> inside its state and one with <masked> inside its answer, the dataset does not end with exactly the third one, or the run exits nonzero. The builder writes this test and gets the feeder's rows by running its real judgement query over the spans.
- r12: One feeder run fills all three datasets, each with its own kind of item.
  Fails when: One run over one OpenViking call, one guarded prompt and one loop judgement exits nonzero, or viking_search_calls, guard_prompts and loop_judgements do not each hold exactly the one item of their own kind. The builder writes this test.
- r13: The Nomad job fills the loop_judgements dataset that git defines.
  Fails when: deployments/applications/openobserve/evals/datasets/loop_judgements.json is missing or its name is not loop_judgements; or services.tf does not pass that name to the jobspec template; or the jobspec does not set the environment variable that feed.py reads for this dataset. The builder writes this test.
- r14: The job looks back for judgements over more than one five-minute period, so one failed run loses none.
  Fails when: The time window of the judgement query that the fake OpenObserve receives does not equal the look-back set in the environment, or the look-back the jobspec sets for judgements is under 1 hour. The builder writes this test.
- r15: The feeder's login may read and write the loop_judgements dataset.
  Fails when: The grants of terraform_data.openobserve_dataset_feeder_login in secrets.tf, with locals resolved, lack dataset:@loop_judgements=AllowGet or dataset:@loop_judgements=AllowPut, or lack either grant for viking_search_calls or guard_prompts. The builder writes this test.
- r16: The knowledge bundle, the evals README and the gateway reference each name the dataset.
  Fails when: Any of .okf/components/openobserve.md, deployments/applications/openobserve/evals/README.md and docs/reference/llm-gateway.md does not contain loop_judgements.
- r17 (judgment): The docs tell an operator how a repository joins the dataset and how to confirm after the apply that a real judgement arrived.
  Fails when: The three pages taken together do not say that a repository joins by pointing a judgement provider in its .loop/config.toml at agentgateway's /v1/systemone; or that the provider's key must be set where loopctl runs; or how to find one real judgement in loop_judgements after the apply; or that an answer is the model's guess until a person corrects it.
