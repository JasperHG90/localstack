job "macbook-sandbox" {
  datacenters = ["localstack"]
  node_pool   = "macbook"
  group "g" {
    task "probe" {
      driver = "docker"
      vault {
        env          = false
        disable_file = true
      }
      template {
        data        = "INPUT={{ with secret \"auth/token/lookup-self\" }}{{ .Data.display_name }}{{ end }}\n"
        destination = "secrets/in.env"
        env         = true
      }
      config {
        image   = "docker.io/library/python:3.13-slim"
        command = "bash"
        args = ["-c", <<EOF
echo "kernel: $(cat /proc/version)"
echo "input from Vault as env: $INPUT"
echo "files in /secrets: $(ls -A /secrets | wc -l)"
t(){ timeout 5 bash -c "</dev/tcp/$1/$2" 2>/dev/null && echo "open    $3" || echo "blocked $3"; }
t 1.1.1.1 443 internet & t 192.168.5.2 1934 "Mac 1934" & t 192.168.5.2 1935 "Mac 1935" & t 192.168.5.2 4646 "Mac Nomad" & t 192.168.2.32 4646 "Mac Nomad by LAN address" &
t 192.168.5.2 22 "Mac ssh" & t 192.168.2.30 8200 Vault & t 192.168.2.30 4646 Nomad & t 192.168.2.50 1933 OpenViking & wait
sleep 60
EOF
        ]
      }
      resources {
        cpu    = 200
        memory = 128
      }
    }
  }
}
