// tlsfront stands in for the cluster's HAProxy: it ends TLS and forwards
// plain HTTP to a backend. Usage: tlsfront cert key listen=backend ...
package main

import (
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strings"
)

func main() {
	cert, key := os.Args[1], os.Args[2]
	for _, pair := range os.Args[3:] {
		listen, backend, _ := strings.Cut(pair, "=")
		target, err := url.Parse(backend)
		if err != nil {
			log.Fatal(err)
		}
		proxy := httputil.NewSingleHostReverseProxy(target)
		go func() { log.Fatal(http.ListenAndServeTLS(listen, cert, key, proxy)) }()
	}
	select {}
}
