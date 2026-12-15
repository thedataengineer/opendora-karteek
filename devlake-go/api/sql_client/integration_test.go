package sql_client

import (
	"os"
	"testing"
	"time"

	q "github.com/devoteamnl/opendora/api/sql_client/sql_queries"
	"github.com/jmoiron/sqlx"
)

// Only temporary tables on one connection are used. Run against a disposable database.
func TestMetricQueries(t *testing.T) {
	dsn := os.Getenv("OPENDORA_TEST_DSN")
	if dsn == "" {
		t.Skip("set OPENDORA_TEST_DSN to run database checks")
	}
	conn, err := sqlx.Connect("mysql", dsn)
	if err != nil {
		t.Fatal(err)
	}
	previous := db
	db = conn
	conn.SetMaxOpenConns(1)
	t.Cleanup(func() {
		db = previous
		conn.Close()
	})
	for _, statement := range []string{
		"CREATE TEMPORARY TABLE repos (id int, name varchar(100))",
		"CREATE TEMPORARY TABLE project_mapping (row_id int, `table` varchar(50), project_name varchar(50))",
		"CREATE TEMPORARY TABLE cicd_deployment_commits (id int, cicd_deployment_id int, repo_id int, finished_date datetime, result varchar(50), environment varchar(50))",
		"CREATE TEMPORARY TABLE project_issue_metrics (id int, deployment_id int)",
		"CREATE TEMPORARY TABLE issues (id int, type varchar(50), created_date datetime, lead_time_minutes int)",
		"CREATE TEMPORARY TABLE boards (id int)",
		"CREATE TEMPORARY TABLE board_issues (board_id int, issue_id int)",
		"CREATE TEMPORARY TABLE pull_requests (id int, base_repo_id int, merged_date datetime)",
		"CREATE TEMPORARY TABLE project_pr_metrics (id int, deployment_commit_id int, pr_cycle_time int)",
		"INSERT INTO repos VALUES (1,'org/app_one'),(2,'org/appXone')",
		"INSERT INTO project_mapping VALUES (1,'repos','p1'),(2,'repos','p2'),(3,'boards','p1'),(4,'boards','p2')",
		"INSERT INTO boards VALUES (3),(4)",
		"INSERT INTO board_issues VALUES (3,1),(3,2),(3,3),(4,4),(3,5)",
		"INSERT INTO issues VALUES (1,'INCIDENT','2026-06-02',60),(2,'INCIDENT','2026-06-03',120),(3,'INCIDENT','2026-06-04',360),(4,'INCIDENT','2026-06-04',999),(5,'INCIDENT','2026-06-06',900)",
		"INSERT INTO project_issue_metrics VALUES (1,10),(2,10)",
		"INSERT INTO cicd_deployment_commits VALUES (1,10,1,'2026-06-02','SUCCESS','PRODUCTION'),(2,20,1,'2026-06-03','SUCCESS','PRODUCTION'),(3,30,2,'2026-06-04','SUCCESS','PRODUCTION'),(4,40,1,'2026-06-06','SUCCESS','PRODUCTION')",
		"INSERT INTO pull_requests VALUES (1,1,'2026-06-01'),(2,1,'2026-06-02')",
		"INSERT INTO project_pr_metrics VALUES (1,1,60),(2,2,180)",
	} {
		if _, err := conn.Exec(statement); err != nil {
			t.Fatal(err)
		}
	}
	client := Client{}
	params := QueryParams{
		Project: "app_one",
		From:    time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC).Unix(),
		To:      time.Date(2026, 6, 5, 0, 0, 0, 0, time.UTC).Unix(),
	}
	for _, period := range []struct {
		name, df, mltc, cfr, mttr string
	}{
		{"weekly", q.WeeklyDeploymentSql, q.WeeklyMltcSql, q.WeeklyCfrSql, q.WeeklyMttrSql},
		{"monthly", q.MonthlyDeploymentSql, q.MonthlyMltcSql, q.MonthlyCfrSql, q.MonthlyMttrSql},
		{"quarterly", q.QuarterlyDeploymentSql, q.QuarterlyMltcSql, q.QuarterlyCfrSql, q.QuarterlyMttrSql},
	} {
		for _, metric := range []struct {
			name, sql string
			want      float32
		}{
			{"df_count", period.df + q.CountSql, 2}, {"df_average", period.df + q.AverageSql, 2},
			{"mltc", period.mltc, 2}, {"cfr", period.cfr, 0.5}, {"mttr", period.mttr, 3},
		} {
			rows, err := client.QueryDeployments(metric.sql, params)
			if err != nil || len(rows) != 1 || rows[0].Value != metric.want {
				t.Errorf("%s %s expected %v, got %v (%v)", period.name, metric.name, metric.want, rows, err)
			}
		}
	}
	for _, benchmark := range []struct {
		sql, key, value string
	}{
		{q.BenchmarkDfSql, "week-high", "2.0"}, {q.BenchmarkMltcSql, "elite", "2.0"},
		{q.BenchmarkCfrSql, "low", "50.0"}, {q.BenchmarkMttrSql, "high", "3.0"},
	} {
		got, err := client.QueryBenchmark(benchmark.sql, params)
		if err != nil || got.Key != benchmark.key || got.Value != benchmark.value {
			t.Errorf("expected %s %s, got %+v (%v)", benchmark.key, benchmark.value, got, err)
		}
	}

	// Full slugs keep repositories with the same last segment isolated.
	if _, err := conn.Exec("UPDATE repos SET name = 'other/app_one' WHERE id = 2"); err != nil {
		t.Fatal(err)
	}
	params.Project = "org/app_one"
	for query, value := range map[string]string{
		q.BenchmarkDfSql: "2.0", q.BenchmarkMttrSql: "3.0", q.BenchmarkCfrSql: "50.0",
	} {
		got, err := client.QueryBenchmark(query, params)
		if err != nil || got.Value != value {
			t.Errorf("scoped benchmark expected %s, got %+v (%v)", value, got, err)
		}
	}

	params.Project = "absent"
	for query, key := range map[string]string{
		q.BenchmarkDfSql:   "na-deployments",
		q.BenchmarkMltcSql: "na-deployments-pullrequests",
		q.BenchmarkCfrSql:  "na-deployments",
		q.BenchmarkMttrSql: "na-incidents",
	} {
		got, err := client.QueryBenchmark(query, params)
		if err != nil || got.Key != key || got.Value != "" {
			t.Errorf("empty project expected %s without value, got %+v (%v)", key, got, err)
		}
	}

	params.Project = "org/app_one"
	params.To = time.Date(2026, 6, 10, 0, 0, 0, 0, time.UTC).Unix()
	rows, err := client.QueryDeployments(q.WeeklyDeploymentSql+q.AverageSql, params)
	if err != nil || len(rows) != 2 || rows[0].Value != 1.5 || rows[1].Value != 3 {
		t.Errorf("running average across an empty week: got %v (%v)", rows, err)
	}
}
