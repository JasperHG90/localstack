---
type: eval
title: 'Eval: remember-refusals'
description: 'Definition of done for remember-refusals: 15 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:28:29+00:00'
slug: remember-refusals
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 8c70a355587fa9ed65074b10f715e62637d4484eae46daba1dca8e09a6c0fa1b
  at: '2026-12-31T11:28:29+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: remember accepts a periodic job by its parent name when Nomad's job list has that exact name, without reading the job itself.
  Fails when: The new Go test TestAPeriodicJobIsKnownByItsParentName is missing or fails. It calls remember through Cluster.Known with a graph that does not hold the entity yet. Nomad's /v1/jobs lists backup-postgres and backup-postgres/periodic-1766570400, and there are no log lines and no up series. It must fail when job:backup-postgres is refused, when job:backup (only a prefix) is accepted, or when any request goes to a path under /v1/job/.
- r2: remember accepts a job that runs in Nomad and has written no logs.
  Fails when: The new Go test TestARunningJobWithoutLogsIsKnown is missing or fails. Nomad's /v1/jobs lists ov-dash as running, log searches return no hits and up has no series. It must fail when a fact about job:ov-dash is not saved.
- r3: remember accepts a node outside Nomad that ships no logs, when it is an instance of the job node in the metric up.
  Fails when: The new Go test TestANodeSeenOnlyInUpIsKnown is missing or fails. The fake answers only for the series up{job="node",instance="orange-pi-rv2"}, and log searches return no hits. It must fail when node:orange-pi-rv2 is refused with the series at value 1 or at value 0 (a target that is down still exists), or when node:pg-exporter, an instance only of another job, is accepted.
- r4: remember accepts a job name that only the job label of the metric up holds.
  Fails when: The new Go test TestAMetricsJobIsKnown is missing or fails. Nomad's list lacks cluster_maintainer, log searches return no hits, and up has a series with job="cluster_maintainer". It must fail when a fact about job:cluster_maintainer is not saved.
- r5: A name that nothing knows is still refused, and the refusal says where it looked.
  Fails when: The new Go test TestAnUnknownNameIsRefusedWithWhereItLooked is missing or fails. Every source answers and none has the name. It must fail when job:typo or node:typo is saved, when the refusal does not hold the name and "may not exist", when the refusal for the job does not name Nomad, the logs and the metric up, or when the refusal for the node does not name the logs and the metric up.
- r6: A source that does not answer does not decide: the ones that do answer decide.
  Fails when: The new Go test TestASourceThatIsDownDoesNotDecide is missing or fails. For a job it makes each of Nomad, the log search and the metrics query answer HTTP 500 in turn, and for a node each of the log search and the metrics query. It must fail when a name that one of the other sources knows is not saved, or when a name that none of the others knows is saved or gets "could not check" instead of "may not exist".
- r7: When no source answers, remember returns an error that says the check failed, and that error counts as text the model was shown.
  Fails when: The new Go test TestNoSourceAnsweringIsAnError is missing or fails. Every source answers HTTP 500 with a body of at least five words. It must fail when the fact is saved, when the answer lacks "could not check" or says "may not exist", or when a later remember in the same task, about a name that is known by then, may save a text that repeats error text the first answer showed.
- r8: Without Nomad configured, remember checks a job in the logs and the metric up only.
  Fails when: The new Go test TestKnownWorksWithoutNomad is missing or fails. Cluster.Nomad is nil. It must fail on a panic, when a job found only in the logs or only in up is not saved, when job:typo is saved, or when the refusal for job:typo names Nomad as a place it looked.
- r9: A name with quotes or backslashes cannot change the metrics query.
  Fails when: The new Go test TestANameCannotChangeTheMetricsQuery is missing or fails. It sends job and node names such as x"} or up{job="node and x\ and reads the query parameter the fake OpenObserve received. It must fail when no metrics query was sent, or when the name does not stand in the query as one escaped string literal that unquotes to the exact name inside a single up{...} selector.
- r10: What a lookup finds, and an error of a lookup that the model is not told, do not count as text the model was shown.
  Fails when: The new Go test TestALookupIsNotShownText is missing or fails. In one task it first saves a fact about a name found through a log line of at least five words, while another source fails with an error of at least five words. It then saves a second fact whose text repeats that log line, and a third that repeats that error. It must fail when the second or third is refused as copied text. It must also fail when a text that repeats a line search_logs returned in that task is saved.
- r11: The tool's description and the schema the model gets state every limit of remember.
  Fails when: The new Go test TestTheSchemaStatesEveryLimit is missing or fails. It reads the JSON schema generated by the tool's Info, not the struct tags, because an unescaped comma in a jsonschema tag cuts the description off there. It must fail when the description of text or fix lacks 600 or the word characters, when that of evidence lacks 1000 or characters, when that of about lacks job:<name>, node:<name> or its maximum of five entries, or when the tool's description does not say that a task may save three facts and that text and fix must not copy log text or earlier messages.
- r12: One refusal lists everything wrong with the input.
  Fails when: The new Go test TestOneRefusalListsEveryProblem is missing or fails. One call has a text of 601 characters that repeats a line the model was shown, an evidence of 1001 characters, job:typo and node:typo that nothing knows, and an entry without job: or node:. It must fail when the single answer lacks any of: text with 601, evidence with 1001, the copied-text problem, job:typo, node:typo, or the malformed entry. A second call with no evidence and a fix of 601 characters must fail the test when its answer lacks either problem.
- r13: The length limits count characters, not bytes.
  Fails when: The new Go test TestLimitsCountCharacters is missing or fails. It uses a two-byte character such as é. It must fail when a fact with 600 characters in text, 1000 in evidence and 600 in fix is refused, or when 601, 1001 or 601 characters in one of them is saved or is refused without that field's name and its length in characters.
- r14: A secret or copied text is still refused, also when the input has other problems.
  Fails when: The new Go test TestSecretsAndCopiesAreRefusedAmongOtherProblems is missing or fails, or the existing TestRememberRefusesCopiedLogText or TestAnEarlierLogLineCannotBeRemembered fails. The new test puts a made-up token in text, evidence and fix in turn, and copied log text in text and fix in turn, each together with job:typo. It must fail when anything is saved, when the answer does not name both the secret or copy and job:typo, or when the answer repeats the token.
- r15: With the real memory library, a refused input saves nothing, and the input corrected from that one refusal is saved at the second try.
  Fails when: The new Go test TestACorrectedFactIsSavedAtTheSecondTry in memory_test.go (build tag grafeo) is missing or fails, or any other diagnostician test fails with the real library. The new test's first call has a text over 600 characters and job:typo. It must fail when that one refusal lacks either problem, when recall or facts.json then holds the refused fact or it used up one of the task's three, or when the second call, with both corrected, is not saved and recalled.
