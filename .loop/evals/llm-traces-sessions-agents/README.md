---
type: eval
title: 'Eval: llm-traces-sessions-agents'
description: 'Definition of done for llm-traces-sessions-agents: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:57:04+00:00'
slug: llm-traces-sessions-agents
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: f2089e57f0fd169e82b5018cbff8c21cfd076145cddd2a7bcc81e47adb05e4a4
  at: '2026-12-10T06:57:04+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/applications/openobserve/gen_ai/agent_mapping.json holds exactly the four keys agent_name_fields ["bifrost.virtual_key.name"], agent_id_fields, env_fields and version_fields (empty lists), and services.tf runs scripts/openobserve_push_genai_settings.sh from a terraform_data on every apply after nomad_job.openobserve
  Fails when: a key is missing or extra, agent_name_fields differs, or no terraform_data runs the script on every apply
- r2: O1: run against a fake OpenObserve, the push script GETs /api/default/settings/gen_ai/agent_mapping, PUTs the whole file once when the stored mapping is missing or differs, sends no PUT when it matches, and keeps the root password off command lines
  Fails when: a PUT is sent on a match, none is sent on a difference, the PUT body differs from the file, or the password appears in argv
- r3: O2: the bifrost provider plugin rendered from deployments/applications/services/hermes.hcl, loaded with a stub ProviderProfile, returns extra_headers {"x-bf-dim-gen_ai.conversation.id": <session_id>} from build_api_kwargs_extras when a session id is given and adds no header without one; the profile's other settings are unchanged
  Fails when: the header is missing, misnamed or holds another value, appears without a session id, or the profile's name, base_url, env vars or aux model change
- r4: O3: gates pass and .okf/components/openobserve.md says how agents and sessions are filled and lists the known gaps (0-token session rows, ingest-only mapping, title calls without a session)
  Fails when: just pre_commit, the cli tests or kmctl check fails, or the page still says Sessions stays empty
- r5 (judgment): after the apply, OpenObserve's Agents view lists hermes and openviking (and any other key in use) for calls made after the push, and a two-message Hermes chat shows as one session with two traces
  Fails when: either agent is missing after its next call, or the chat shows as two sessions or none
