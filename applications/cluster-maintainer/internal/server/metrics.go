package server

import (
	"fmt"
	"io"
	"maps"
	"net/http"
	"slices"
	"sync"
	"time"
)

// results are the ways a task ends, which are the values of the label result.
var results = []string{"completed", "failed", "refused"}

type tally struct {
	tasks   map[string]int // by result
	seconds float64
}

// metrics counts the tasks that ended, per caller, for Prometheus.
type metrics struct {
	mu      sync.Mutex
	callers map[string]*tally
	more    func(io.Writer) // may be nil
}

// newMetrics starts every caller at zero, because Prometheus sees no increase in a
// count that first shows up as one.
func newMetrics(callers []string, more func(io.Writer)) *metrics {
	m := &metrics{callers: map[string]*tally{}, more: more}
	for _, name := range callers {
		m.callers[name] = &tally{tasks: map[string]int{}}
	}
	return m
}

func (m *metrics) ended(caller, result string, took time.Duration) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if t := m.callers[caller]; t != nil {
		t.tasks[result]++
		t.seconds += took.Seconds()
	}
}

func (m *metrics) ServeHTTP(w http.ResponseWriter, _ *http.Request) {
	m.mu.Lock()
	defer m.mu.Unlock()
	names := slices.Sorted(maps.Keys(m.callers))
	w.Header().Set("Content-Type", "text/plain; version=0.0.4")
	fmt.Fprint(w, "# HELP cluster_maintainer_tasks_total Tasks that ended.\n# TYPE cluster_maintainer_tasks_total counter\n")
	for _, name := range names {
		for _, result := range results {
			fmt.Fprintf(w, "cluster_maintainer_tasks_total{caller=%q,result=%q} %d\n", name, result, m.callers[name].tasks[result])
		}
	}
	fmt.Fprint(w, "# HELP cluster_maintainer_task_seconds_total Seconds the tasks took.\n# TYPE cluster_maintainer_task_seconds_total counter\n")
	for _, name := range names {
		fmt.Fprintf(w, "cluster_maintainer_task_seconds_total{caller=%q} %g\n", name, m.callers[name].seconds)
	}
	if m.more != nil {
		m.more(w)
	}
}
