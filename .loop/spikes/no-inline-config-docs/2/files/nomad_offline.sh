#!/usr/bin/env bash
# Spike: does `nomad job run -output` render a jobspec offline (no server
# reachable), and keep a `${...}` left for runtime and consul-template quotes
# in a template whose data is a document Terraform substituted into the
# heredoc at column 0?
set -euo pipefail
d=$(mktemp -d)
cat > "$d/job.hcl" <<'EOF'
job "x" {
  datacenters = ["dc1"]
  group "g" {
    task "t" {
      driver = "raw_exec"
      config { command = "true" }
      template {
        data = <<EOT
a: "${GITHUB_PERSONAL_ACCESS_TOKEN}"
b: '{{ with secret "kv/x" }}{{ .Data.data.y }}{{ end }}'
EOT
        destination = "local/x"
      }
    }
  }
}
EOF
out=$(NOMAD_ADDR=http://127.0.0.1:1 timeout 20 nomad job run -output "$d/job.hcl" \
  | jq -r '.Job.TaskGroups[0].Tasks[0].Templates[0].EmbeddedTmpl')
printf '%s\n' "$out"
grep -qF 'a: "${GITHUB_PERSONAL_ACCESS_TOKEN}"' <<<"$out"
grep -qF "b: '{{ with secret \"kv/x\" }}{{ .Data.data.y }}{{ end }}'" <<<"$out"
echo "offline render keeps both: yes"
