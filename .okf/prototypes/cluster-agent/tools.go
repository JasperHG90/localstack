package main

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"time"

	"github.com/cloudwego/eino/components/tool"
	"github.com/cloudwego/eino/components/tool/utils"
)

// maxResult bounds what one tool call may add to the model's context.
const maxResult = 16_000

// Cluster is what the diagnostician reads. OpenObserve holds the logs of every task
// and node and the main metrics, so the agent needs no access to the cluster itself.
// Nomad is an optional fallback for what OpenObserve cannot show: the state right
// now, and anything at all while OpenObserve or the log shipper is down.
type Cluster struct {
	OpenObserve API
	Nomad       *API
}

// Tools are the only ways the model can see the cluster.
func (c *Cluster) Tools() ([]tool.BaseTool, error) {
	logs, err1 := newTool("search_logs", "Search the logs in OpenObserve, newest first. Stream nomad has every task's output (columns host, nomad_job, task, alloc_id, stream). Stream journal has each node's system log (host, unit, level), where Nomad reports what happened to a task: search it for \"Task event\" with an alloc_id or task name to see exit codes, restarts and out-of-memory kills. With count_by you get the number of lines per value instead of the lines.", c.searchLogs)
	metrics, err2 := newTool("query_metrics", "Run a PromQL query in OpenObserve. Without minutes: the value now. With minutes: the series over that many past minutes. Metric names are all lowercase, and only the main ones are here: up (which targets answer), node_* (CPU, memory, disk, network, load), nomad_client_allocs_* (memory_rss, cpu_total_percent, restart and oom_killed; the job is in the label exported_job), nomad_client_allocations_* (running, pending, blocked), haproxy_backend_status, pg_up.", c.queryMetrics)
	tools := []tool.BaseTool{logs, metrics}
	if c.Nomad == nil {
		return tools, cmp.Or(err1, err2)
	}
	status, err3 := newTool("nomad_status", "Fallback: ask Nomad itself. Use it only when OpenObserve does not answer, has no recent lines, or cannot say what is running right now or why a job is not placed. Without a job: every node, and every job with its allocation counts. With a job: its newest allocations, their nodes, restarts and last task events.", c.nomadStatus)
	return append(tools, status), cmp.Or(err1, err2, err3)
}

// newTool turns a failure into an answer the model can read and act on. An error
// from a tool would end the whole run.
func newTool[In any](name, description string, call func(context.Context, In) (any, error)) (tool.InvokableTool, error) {
	return utils.InferTool(name, description, func(ctx context.Context, in In) (string, error) {
		out, err := call(ctx, in)
		if err != nil {
			return "error: " + err.Error(), ctx.Err()
		}
		if text, ok := out.(string); ok {
			return clip(text, maxResult), nil
		}
		body, err := json.Marshal(out)
		return clip(string(body), maxResult), err
	})
}

type statusInput struct {
	Job string `json:"job,omitempty" jsonschema:"description=Exact Nomad job name. Leave out for an overview."`
}

type nodeStatus struct {
	Name, Status, SchedulingEligibility string
	Drain                               bool
}

type jobStatus struct {
	Name, Type, Status string
	Groups             map[string]map[string]int
}

type allocStatus struct {
	ID, Node, Group, Desired, Status, Created string
	Version                                   uint64
	Tasks                                     map[string]taskStatus
}

type taskStatus struct {
	State    string
	Failed   bool
	Restarts uint64
	Events   []string
}

func (c *Cluster) nomadStatus(ctx context.Context, in statusInput) (any, error) {
	if in.Job != "" {
		return c.nomadJob(ctx, in.Job)
	}
	var nodes []nodeStatus
	if err := c.Nomad.getJSON(ctx, "/v1/nodes", nil, &nodes); err != nil {
		return nil, err
	}
	var jobs []struct {
		Name, Type, Status string
		JobSummary         struct{ Summary map[string]map[string]int }
	}
	if err := c.Nomad.getJSON(ctx, "/v1/jobs", nil, &jobs); err != nil {
		return nil, err
	}
	out := struct {
		Nodes []nodeStatus
		Jobs  []jobStatus
	}{Nodes: nodes}
	for _, job := range jobs {
		groups := job.JobSummary.Summary
		for _, counts := range groups {
			for state, n := range counts {
				if n == 0 {
					delete(counts, state)
				}
			}
		}
		out.Jobs = append(out.Jobs, jobStatus{job.Name, job.Type, job.Status, groups})
	}
	return out, nil
}

type nomadAlloc struct {
	ID, NodeName, TaskGroup, DesiredStatus, ClientStatus string
	JobVersion                                           uint64
	CreateTime                                           int64
	TaskStates                                           map[string]struct {
		State    string
		Failed   bool
		Restarts uint64
		Events   []struct {
			Time                 int64
			Type, DisplayMessage string
		}
	}
}

// nomadJob reads allocations and never the job itself, whose spec holds templates
// and environment variables that do not belong in a prompt.
func (c *Cluster) nomadJob(ctx context.Context, job string) (any, error) {
	var allocs []nomadAlloc
	if err := c.Nomad.getJSON(ctx, "/v1/job/"+url.PathEscape(job)+"/allocations", nil, &allocs); err != nil {
		return nil, err
	}
	if len(allocs) == 0 {
		return "no allocations for a job with that exact name", nil
	}
	slices.SortFunc(allocs, func(a, b nomadAlloc) int {
		return cmp.Compare(b.CreateTime, a.CreateTime)
	})
	var out []allocStatus
	for _, a := range allocs[:min(len(allocs), 8)] {
		tasks := map[string]taskStatus{}
		for name, state := range a.TaskStates {
			t := taskStatus{State: state.State, Failed: state.Failed, Restarts: state.Restarts}
			for _, e := range state.Events[max(0, len(state.Events)-5):] {
				t.Events = append(t.Events, clip(fmt.Sprintf("%s %s: %s", stamp(e.Time), e.Type, e.DisplayMessage), 400))
			}
			tasks[name] = t
		}
		out = append(out, allocStatus{a.ID, a.NodeName, a.TaskGroup, a.DesiredStatus, a.ClientStatus, stamp(a.CreateTime), a.JobVersion, tasks})
	}
	return out, nil
}

func stamp(nanos int64) string { return time.Unix(0, nanos).UTC().Format(time.RFC3339) }

type logsInput struct {
	Stream   string `json:"stream" jsonschema:"required,enum=nomad,enum=journal"`
	Host     string `json:"host,omitempty" jsonschema:"description=Exact node name"`
	NomadJob string `json:"nomad_job,omitempty" jsonschema:"description=Exact job name. Stream nomad only."`
	Task     string `json:"task,omitempty" jsonschema:"description=Exact task name. Stream nomad only."`
	AllocID  string `json:"alloc_id,omitempty" jsonschema:"description=Full allocation ID. Stream nomad only: in journal use contains."`
	Unit     string `json:"unit,omitempty" jsonschema:"description=Exact systemd unit such as nomad.service. Stream journal only."`
	Contains string `json:"contains,omitempty" jsonschema:"description=Text the line must contain, in any case. Not a pattern."`
	CountBy  string `json:"count_by,omitempty" jsonschema:"enum=host,enum=nomad_job,enum=task,enum=alloc_id,enum=unit,enum=level"`
	Minutes  int    `json:"minutes,omitempty" jsonschema:"description=Length of the window. Default 60, at most 1440."`
	EndedAgo int    `json:"ended_minutes_ago,omitempty" jsonschema:"description=End the window this many minutes ago instead of now. Logs are kept 30 days."`
	Limit    int    `json:"limit,omitempty" jsonschema:"description=Most lines to return. Default 50, at most 200."`
}

var logColumns = map[string][]string{
	"nomad":   {"host", "nomad_job", "task", "alloc_id", "stream"},
	"journal": {"host", "unit", "level"},
}

// logsSQL builds the query, so that the model can neither pick another stream nor
// run something OpenObserve's small node cannot carry.
func logsSQL(in logsInput) (string, error) {
	columns, ok := logColumns[in.Stream]
	if !ok {
		return "", errors.New("stream must be nomad or journal")
	}
	var where []string
	for _, f := range [][2]string{{"host", in.Host}, {"nomad_job", in.NomadJob}, {"task", in.Task}, {"alloc_id", in.AllocID}, {"unit", in.Unit}} {
		if f[1] == "" {
			continue
		}
		if !slices.Contains(columns, f[0]) {
			return "", fmt.Errorf("stream %s has no column %s", in.Stream, f[0])
		}
		where = append(where, f[0]+" = "+quote(f[1]))
	}
	if in.Contains != "" {
		where = append(where, "str_match_ignore_case(body, "+quote(in.Contains)+")")
	}
	from := fmt.Sprintf(" FROM %q", in.Stream)
	if len(where) > 0 {
		from += " WHERE " + strings.Join(where, " AND ")
	}
	if in.CountBy == "" {
		return "SELECT _timestamp, " + strings.Join(columns, ", ") + ", body" + from + " ORDER BY _timestamp DESC", nil
	}
	if !slices.Contains(columns, in.CountBy) {
		return "", fmt.Errorf("stream %s has no column %s", in.Stream, in.CountBy)
	}
	return "SELECT " + in.CountBy + ", count(*) AS lines, max(_timestamp) AS newest" + from + " GROUP BY " + in.CountBy + " ORDER BY lines DESC", nil
}

func quote(s string) string { return "'" + strings.ReplaceAll(s, "'", "''") + "'" }

func (c *Cluster) searchLogs(ctx context.Context, in logsInput) (any, error) {
	sql, err := logsSQL(in)
	if err != nil {
		return nil, err
	}
	end := time.Now().Add(-time.Duration(max(in.EndedAgo, 0)) * time.Minute)
	start := end.Add(-time.Duration(min(cmp.Or(max(in.Minutes, 0), 60), 1440)) * time.Minute)
	body, err := json.Marshal(map[string]any{"query": map[string]any{
		"sql": sql, "start_time": start.UnixMicro(), "end_time": end.UnixMicro(),
		"from": 0, "size": min(cmp.Or(max(in.Limit, 0), 50), 200),
	}})
	if err != nil {
		return nil, err
	}
	var out struct{ Hits []map[string]any }
	if err := c.OpenObserve.post(ctx, "/_search?type=logs", body, http.StatusOK, &out); err != nil {
		return nil, err
	}
	if len(out.Hits) == 0 {
		return "no lines match in this window. That is no proof of health: check that the host still ships lines at all", nil
	}
	for _, hit := range out.Hits {
		for _, key := range []string{"_timestamp", "newest"} {
			if micros, ok := hit[key].(float64); ok {
				hit[key] = stamp(int64(micros) * 1000)
			}
		}
		if line, ok := hit["body"].(string); ok {
			hit["body"] = clip(line, 1000)
		}
	}
	return out.Hits, nil
}

// Known reports whether a job or node wrote a log line in the last three days.
func (c *Cluster) Known(ctx context.Context, kind, name string) (bool, error) {
	in := logsInput{Stream: "nomad", NomadJob: name, Minutes: 1440, Limit: 1}
	if kind == "node" {
		in = logsInput{Stream: "journal", Host: name, Minutes: 1440, Limit: 1}
	}
	for day := range 3 {
		in.EndedAgo = day * 1440
		out, err := c.searchLogs(ctx, in)
		if err != nil {
			return false, err
		}
		if _, found := out.([]map[string]any); found {
			return true, nil
		}
	}
	return false, nil
}

type metricsInput struct {
	Query   string `json:"query" jsonschema:"required,description=PromQL expression"`
	Minutes int    `json:"minutes,omitempty" jsonschema:"description=Look back this many minutes. At most 10080."`
}

func (c *Cluster) queryMetrics(ctx context.Context, in metricsInput) (any, error) {
	now := time.Now()
	path, query := "/prometheus/api/v1/query", url.Values{"query": {in.Query}, "time": {strconv.FormatInt(now.Unix(), 10)}}
	if in.Minutes > 0 {
		span := time.Duration(min(in.Minutes, 10080)) * time.Minute
		path = "/prometheus/api/v1/query_range"
		query = url.Values{
			"query": {in.Query},
			"start": {strconv.FormatInt(now.Add(-span).Unix(), 10)},
			"end":   {strconv.FormatInt(now.Unix(), 10)},
			"step":  {strconv.Itoa(max(30, int(span.Seconds())/30))},
		}
	}
	var out struct {
		Data struct {
			Result json.RawMessage `json:"result"`
		} `json:"data"`
	}
	if err := c.OpenObserve.getJSON(ctx, path, query, &out); err != nil {
		return nil, err
	}
	if len(out.Data.Result) == 0 || string(out.Data.Result) == "[]" {
		return "no series match. Either the condition is false, or OpenObserve does not hold this metric", nil
	}
	return string(out.Data.Result), nil
}
