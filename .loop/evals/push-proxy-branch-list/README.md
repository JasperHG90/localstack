---
type: eval
title: 'Eval: push-proxy-branch-list'
description: 'Definition of done for push-proxy-branch-list: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T14:09:42+00:00'
slug: push-proxy-branch-list
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: b7aadb15c345d6d7018f218acdbdbba7789a5914fbaff1786273e271859749e6
  at: '2027-01-01T14:09:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: With the default of hermes_push_branches, the loop's state arrives in one atomic push, and hermes/ branches still work.
  Fails when: The new test fails. It runs the proxy from the rendered hermes job, whose GIT_BRANCHES comes from the default in deployments/applications/variables.tf and not from a list written in the test. `git push --atomic` of refs/heads/loop-state together with refs/loop-landed/x exits nonzero, or a later push of refs/heads/hermes/work does, or the bare repository does not hold exactly those three refs at the pushed commit.
- r2: An entry without a trailing slash allows that one ref and no longer name.
  Fails when: The new test fails. With the default list and no loop-state branch in the bare repository yet, so that git itself has no name conflict to refuse: a push of refs/heads/loop-state-x or of refs/heads/loop-state/x exits 0 or changes any ref, or its error output lacks the proxy's own refusal; or the push of refs/heads/loop-state after them does not arrive.
- r3: A push that names any ref outside the list is refused whole, and git shows every entry that is allowed.
  Fails when: The new test fails. With the default list, for any of main, a tag named loop-state, a tag named hermes/x, and one push of loop-state together with main, in both orders: git exits 0, any ref of the bare repository changed, or git's error output does not name all three of `hermes/`, `loop-state` and `refs/loop-landed/`.
- r4: A list that the operator changes in Terraform changes what the proxy passes.
  Fails when: The new test fails. It replaces the default in the hermes_push_branches block of variables.tf with ["hermes/", "release", "refs/notes/"], has terraform console evaluate the expression that services.tf passes to the hermes jobspec for it, and runs the proxy with the GIT_BRANCHES of the job rendered from that value. A push of refs/heads/release, refs/notes/x or refs/heads/hermes/work does not arrive; or a push of refs/heads/loop-state or refs/loop-landed/x exits 0 or changes a ref.
- r5: Terraform refuses an empty list and an entry that is not a ref name.
  Fails when: The new test fails. Like test_a_caller_list_that_breaks_the_login_is_refused in cli/tests/test_hermes_a2a.py, it copies the hermes_push_branches block into an empty root, replaces its default and runs `terraform plan`. For any of [], [""], ["/"], ["a b"], ["a..b"], ["hermes/*"], ["hermes//"] and ["hermes/", "a b"], the plan exits 0 or its error output lacks `Invalid value for variable`; or the plan of the unchanged block exits nonzero.
- r6 (judgment): A new draft decision record supersedes ADR 0080 and names the risk to the shared loop state.
  Fails when: No new record in .okf/decisions/ has status draft and supersedes ADR 0080; or it does not say that the Terraform list decides which refs pass; or it drops one of ADR 0080's other requirements without saying so; or its risks do not say that code in a sandbox can change, overwrite or delete the shared loop state, eval signatures and grants included, with no pull request that shows it; or the Context, Decision or Consequences of ADR 0080 were rewritten.
- r7 (judgment): Hermes's instructions and its component page say which refs a push may name.
  Fails when: deployments/applications/services/hermes/SOUL.md or .okf/components/hermes.md still says that only hermes/ branches can be pushed, or does not name loop-state and refs/loop-landed/ as allowed by default; or the component page does not name hermes_push_branches as the place to change the list.
