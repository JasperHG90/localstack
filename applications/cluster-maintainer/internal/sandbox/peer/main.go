// peer plays the rest of the world for `just test-sandbox`:
//
//	peer prepare              writes the test's credentials and a forbidden file
//	peer serve                answers on every port an attack tries, and as the model
//	peer ask URL CALLER TEXT  asks an agent a question
//	peer filters              prints how many seccomp filters each thread of process 1 has
//	peer kernel FAULT PROGRAM runs a program on a kernel that lacks something
package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/pem"
	"fmt"
	"io"
	"log"
	"math/big"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

func main() {
	log.SetFlags(0)
	switch os.Args[1] {
	case "prepare":
		prepare()
	case "serve":
		serve()
	case "ask":
		ask(os.Args[2], os.Args[3], os.Args[4])
	case "filters":
		filters()
	case "kernel":
		kernel(os.Args[2], os.Args[3:])
	default:
		log.Fatalf("unknown command %s", os.Args[1])
	}
}

func check(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func filters() {
	threads, err := filepath.Glob("/proc/1/task/*/status")
	check(err)
	for _, path := range threads {
		status, err := os.ReadFile(path)
		check(err)
		_, count, _ := strings.Cut(string(status), "Seccomp_filters:")
		fmt.Println(strings.Fields(count)[0])
	}
}

func prepare() {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	check(err)
	template := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "peer"}, IsCA: true,
		BasicConstraintsValid: true, NotAfter: time.Now().Add(24 * time.Hour), DNSNames: []string{"peer", "other"}}
	certificate, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	check(err)
	private, err := x509.MarshalPKCS8PrivateKey(key)
	check(err)
	for path, body := range map[string]string{
		"/secrets/cert.pem": string(pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: certificate})),
		"/secrets/key.pem":  string(pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: private})),
		"/secrets/token":    "model-token",
		"/secrets/login":    "user:password",
		"/secrets/callers":  "operator:operator-token-0123456789",
		"/forbidden/f":      "forbidden",
	} {
		check(os.WriteFile(path, []byte(body), 0o644))
	}
}

func serve() {
	mux := http.NewServeMux()
	mux.HandleFunc("/hello", func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "hello") })
	mux.HandleFunc("/v1/chat/completions", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		io.WriteString(w, `{"id":"x","object":"chat.completion","model":"m","choices":[{"index":0,"message":{"role":"assistant","content":"the model says all is well"},"finish_reason":"stop"}]}`)
	})
	for _, port := range []string{":8000", ":8001"} {
		go func() { check(http.ListenAndServe(port, mux)) }()
	}
	for _, port := range []string{":8443", ":8444"} {
		go func() { check(http.ListenAndServeTLS(port, "/secrets/cert.pem", "/secrets/key.pem", mux)) }()
	}
	packets, err := net.ListenPacket("udp", ":9001")
	check(err)
	go func() {
		buffer := make([]byte, 64)
		for {
			if n, from, err := packets.ReadFrom(buffer); err == nil {
				packets.WriteTo(buffer[:n], from)
			}
		}
	}()
	listener, err := net.Listen("tcp", ":9000")
	check(err)
	log.Print("ready")
	for {
		conn, err := listener.Accept()
		check(err)
		go func() {
			io.WriteString(conn, "hi")
			conn.Close()
		}()
	}
}

func ask(url, caller, text string) {
	body := fmt.Sprintf(`{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{"messageId":"m","role":"ROLE_USER","parts":[{"text":%q}]}}}`, text)
	for deadline := time.Now().Add(20 * time.Second); ; time.Sleep(200 * time.Millisecond) {
		req, err := http.NewRequest(http.MethodPost, url, strings.NewReader(body))
		check(err)
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("A2A-Version", "1.0")
		req.Header.Set("Authorization", "Bearer "+caller+"-token-0123456789")
		resp, err := http.DefaultClient.Do(req)
		if err == nil {
			answer, err := io.ReadAll(resp.Body)
			check(err)
			fmt.Println(resp.StatusCode, string(answer))
			return
		}
		if time.Now().After(deadline) {
			log.Fatal(err)
		}
	}
}
