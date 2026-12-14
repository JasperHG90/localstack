package main

import (
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/json"
	"html/template"
	"log"
	"net/http"
	"net/url"
	"strings"
	"sync"
	"time"
)

// A headless agent cannot receive a browser redirect, so this service runs
// an RFC 8628-shaped device flow in front of Vault's authorization-code flow:
//
//	agent  -> POST /device/authorize        gets device_code + user_code
//	person -> GET  /consent?user_code=...   sees which agent asks, confirms
//	person -> Vault sign-in (PKCE)          Vault redirects to /callback
//	agent  -> POST /token (device_code)     gets the grant once approved
//
// The agent's OIDC client secret stays in this service; the person's ID token
// never leaves it. Pending logins live in memory: a restart drops them and
// the agent starts over.

const (
	deviceTTL          = 10 * time.Minute
	maxPendingPerAgent = 20 // any agent can start logins; one must not starve the rest
)

type deviceLogin struct {
	agent, deviceCode, userCode string
	csrf                        string
	state, nonce, verifier      string
	expires                     time.Time
	grant                       map[string]any
	denied                      string
}

type devices struct {
	mu      sync.Mutex
	byCode  map[string]*deviceLogin
	byUser  map[string]*deviceLogin
	byState map[string]*deviceLogin
}

func newDevices() *devices {
	return &devices{byCode: map[string]*deviceLogin{}, byUser: map[string]*deviceLogin{}, byState: map[string]*deviceLogin{}}
}

func randomString(n int) string {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return base64.RawURLEncoding.EncodeToString(b)
}

// userCode is 8 letters without vowels or look-alikes, shown as XXXX-XXXX.
func userCode() string {
	const alphabet = "BCDFGHJKLMNPQRSTVWXZ"
	b := make([]byte, 8)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	for i := range b {
		b[i] = alphabet[int(b[i])%len(alphabet)]
	}
	return string(b[:4]) + "-" + string(b[4:])
}

func (s *server) deviceAuthorize(r *http.Request) (map[string]any, error) {
	name, _, err := s.verifyActor(r.PostForm.Get("actor_token"))
	if err != nil {
		return nil, err
	}
	d := &deviceLogin{agent: name, deviceCode: randomString(32), userCode: userCode(), expires: time.Now().Add(deviceTTL)}
	s.devices.mu.Lock()
	defer s.devices.mu.Unlock()
	s.devices.sweep()
	n := 0
	for _, l := range s.devices.byCode {
		if l.agent == name {
			n++
		}
	}
	if n >= maxPendingPerAgent {
		return nil, bad("slow_down", "too many pending logins for %s", name)
	}
	s.devices.byCode[d.deviceCode] = d
	s.devices.byUser[d.userCode] = d
	return map[string]any{
		"device_code":               d.deviceCode,
		"user_code":                 d.userCode,
		"verification_uri":          s.cfg.Issuer + "/consent",
		"verification_uri_complete": s.cfg.Issuer + "/consent?user_code=" + d.userCode,
		"expires_in":                int(deviceTTL.Seconds()),
		"interval":                  2,
	}, nil
}

var consentPage = template.Must(template.New("c").Parse(`<!doctype html><title>Approve agent</title>
<p>The agent <b>{{.Agent}}</b> asks to act on your behalf. Code <code>{{.Code}}</code>.</p>
<p>Approve only if you started this on that agent just now.</p>
<form method="post" action="/consent"><input type="hidden" name="user_code" value="{{.Code}}">
<input type="hidden" name="csrf" value="{{.CSRF}}">
<button>Sign in with Vault and approve</button></form>`))

// The __Host- prefix makes the browser refuse this cookie unless this host
// set it itself, with Path=/ and Secure: a sibling service on the same
// domain cannot plant one.
const csrfCookie = "__Host-obo_consent"

// noFraming stops another site from showing the consent page in a frame
// and tricking the person into pressing the button.
func noFraming(w http.ResponseWriter) {
	w.Header().Set("X-Frame-Options", "DENY")
	w.Header().Set("Content-Security-Policy", "frame-ancestors 'none'")
}

// consentShow is the page that names the agent. It stores a fresh token on
// this login and sends it twice: as a cookie and in the form.
// consentStart accepts a POST only when the cookie, the form and the
// stored token all match. Another site can fetch the page and read a form
// value, but that fetch stores a new token, and it cannot put a cookie
// into the person's browser. SameSite=Strict keeps the browser from
// sending the real one on a cross-site POST.
func (s *server) consentShow(w http.ResponseWriter, r *http.Request) {
	noFraming(w)
	d := s.devices.pending(r.URL.Query().Get("user_code"))
	if d == nil {
		http.Error(w, "unknown or expired code", http.StatusNotFound)
		return
	}
	token := randomString(16)
	s.devices.mu.Lock()
	d.csrf = token
	s.devices.mu.Unlock()
	http.SetCookie(w, &http.Cookie{Name: csrfCookie, Value: token, Path: "/", Secure: true, HttpOnly: true, SameSite: http.SameSiteStrictMode, MaxAge: int(deviceTTL.Seconds())})
	_ = consentPage.Execute(w, map[string]string{"Agent": d.agent, "Code": d.userCode, "CSRF": token})
}

// consentStart sends the person's browser to Vault's sign-in for the
// agent's own OIDC client, with PKCE and a nonce bound to this login.
func (s *server) consentStart(w http.ResponseWriter, r *http.Request) {
	noFraming(w)
	_ = r.ParseForm()
	d := s.devices.pending(r.PostForm.Get("user_code"))
	if d == nil {
		http.Error(w, "unknown or expired code", http.StatusNotFound)
		return
	}
	c, err := r.Cookie(csrfCookie)
	s.devices.mu.Lock()
	stored := d.csrf
	s.devices.mu.Unlock()
	if err != nil || stored == "" || !equal(c.Value, stored) || !equal(r.PostForm.Get("csrf"), stored) {
		http.Error(w, "open the approval page first", http.StatusForbidden)
		return
	}
	s.devices.mu.Lock()
	delete(s.devices.byUser, d.userCode) // a code starts one sign-in only
	d.state, d.nonce, d.verifier = randomString(16), randomString(16), randomString(32)
	s.devices.byState[d.state] = d
	s.devices.mu.Unlock()

	challenge := sha256.Sum256([]byte(d.verifier))
	q := url.Values{
		"client_id":             {s.cfg.Agents[d.agent].clientID},
		"redirect_uri":          {s.cfg.Issuer + "/callback"},
		"response_type":         {"code"},
		"scope":                 {"openid groups"},
		"state":                 {d.state},
		"nonce":                 {d.nonce},
		"code_challenge":        {base64.RawURLEncoding.EncodeToString(challenge[:])},
		"code_challenge_method": {"S256"},
	}
	http.Redirect(w, r, s.cfg.VaultUI+"/ui/vault/identity/oidc/provider/"+s.cfg.Provider+"/authorize?"+q.Encode(), http.StatusFound)
}

func (s *server) callback(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	s.devices.mu.Lock()
	d := s.devices.byState[q.Get("state")]
	delete(s.devices.byState, q.Get("state"))
	s.devices.mu.Unlock()
	if d == nil || time.Now().After(d.expires) {
		http.Error(w, "unknown or expired state", http.StatusBadRequest)
		return
	}
	if e := q.Get("error"); e != "" {
		s.devices.finish(d, nil, e)
		http.Error(w, "sign-in refused: "+e, http.StatusForbidden)
		return
	}
	idToken, err := s.redeemCode(d, q.Get("code"))
	if err == nil {
		var m *minted
		ag := s.cfg.Agents[d.agent]
		if m, err = s.grantFromIDToken(idToken, d.agent, ag, d.nonce); err == nil {
			var grant map[string]any
			if grant, err = s.issue(m); err == nil {
				s.devices.finish(d, grant, "")
			}
		}
	}
	if err != nil {
		log.Printf("callback: %v", err)
		s.devices.finish(d, nil, "access_denied")
		http.Error(w, "approval failed", http.StatusForbidden)
		return
	}
	_, _ = w.Write([]byte("Approved. You can close this window."))
}

// redeemCode trades the code at Vault's token endpoint with the agent's
// client secret and the PKCE verifier only this login knows.
func (s *server) redeemCode(d *deviceLogin, code string) (string, error) {
	ag := s.cfg.Agents[d.agent]
	form := url.Values{
		"grant_type":    {"authorization_code"},
		"code":          {code},
		"redirect_uri":  {s.cfg.Issuer + "/callback"},
		"code_verifier": {d.verifier},
	}
	req, err := http.NewRequest("POST", s.cfg.VaultAddr+"/v1/identity/oidc/provider/"+s.cfg.Provider+"/token", strings.NewReader(form.Encode()))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	req.SetBasicAuth(ag.clientID, ag.clientSecret)
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	var out struct {
		IDToken string `json:"id_token"`
		Error   string `json:"error"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		return "", err
	}
	if out.IDToken == "" {
		return "", bad("access_denied", "vault token endpoint: %d %s", resp.StatusCode, out.Error)
	}
	return out.IDToken, nil
}

// pollDevice answers the agent's polling. The device code alone is not
// enough: the poll must carry the same agent's actor token.
func (s *server) pollDevice(r *http.Request) (map[string]any, error) {
	name, _, err := s.verifyActor(r.PostForm.Get("actor_token"))
	if err != nil {
		return nil, err
	}
	s.devices.mu.Lock()
	defer s.devices.mu.Unlock()
	d := s.devices.byCode[r.PostForm.Get("device_code")]
	switch {
	case d == nil:
		return nil, bad("invalid_grant", "unknown device_code")
	case d.agent != name:
		return nil, bad("invalid_grant", "device_code belongs to another agent")
	case time.Now().After(d.expires):
		delete(s.devices.byCode, d.deviceCode)
		return nil, bad("expired_token", "device login expired")
	case d.denied != "":
		delete(s.devices.byCode, d.deviceCode)
		return nil, bad("access_denied", "%s", d.denied)
	case d.grant == nil:
		return nil, bad("authorization_pending", "waiting for the person")
	}
	delete(s.devices.byCode, d.deviceCode)
	return d.grant, nil
}

func equal(a, b string) bool { return subtle.ConstantTimeCompare([]byte(a), []byte(b)) == 1 }

// sweep drops expired logins. The caller holds d.mu.
func (d *devices) sweep() {
	now := time.Now()
	for code, l := range d.byCode {
		if now.After(l.expires) {
			delete(d.byCode, code)
			delete(d.byUser, l.userCode)
			delete(d.byState, l.state)
		}
	}
}

func (d *devices) pending(code string) *deviceLogin {
	d.mu.Lock()
	defer d.mu.Unlock()
	l := d.byUser[code]
	if l == nil || time.Now().After(l.expires) {
		return nil
	}
	return l
}

func (d *devices) finish(l *deviceLogin, grant map[string]any, denied string) {
	d.mu.Lock()
	defer d.mu.Unlock()
	l.grant, l.denied = grant, denied
}
