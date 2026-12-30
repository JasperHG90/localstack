# Runs in the sandbox as the agent, over the same ssh Hermes uses. Leaves nothing behind.
set -u
W=$(mktemp -d) && cd "$W" || exit 1
echo "cpus $(nproc) memory $(free -g | awk '/Mem/{print $2}')G"
mkdir g && cd g && printf 'package main\nimport "fmt"\nfunc main(){fmt.Println("go program ran")}\n' >main.go && go mod init x >/dev/null 2>&1 && go build -o x . && ./x
cd .. && cargo new -q r 2>/dev/null && (cd r && sed -i 's/Hello, world!/rust program ran/' src/main.rs && cargo build -q 2>&1 | tail -3; ./target/debug/r)
echo "push address: $(git config --system --get-regexp pushinsteadof)"
git clone -q --depth 1 https://github.com/JasperHG90/localstack l && cd l
git commit -q --allow-empty -m "Sandbox push check, to be deleted"
echo "== allowed"; git push origin HEAD:refs/heads/hermes/sandbox-check 2>&1 | tail -1
git ls-remote origin refs/heads/hermes/sandbox-check | grep -q "$(git rev-parse HEAD)" && echo "GitHub has the commit"
echo "== main"; git push origin HEAD:refs/heads/main 2>&1 | grep -i 'push to' || echo "no refusal text"
echo "== delete"; git push origin :refs/heads/hermes/sandbox-check 2>&1 | tail -1
echo "token variables: $(env | grep -ciE 'token|secret|_key')"
python3 -c 'import docx; d=docx.Document(); d.add_paragraph("hi"); d.save("t.docx")' && soffice --headless --convert-to pdf --outdir . t.docx >/dev/null 2>&1; file t.pdf | cut -c1-50
cd /tmp && rm -rf "${W:?}"
