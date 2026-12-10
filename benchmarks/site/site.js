const data = JSON.parse(document.getElementById("benchmark-data").textContent);
const matrix = document.getElementById("matrix");
const detail = document.getElementById("detail");
const detailTitle = document.getElementById("detail-title");
const explanation = document.getElementById("score-explanation");
const attempts = document.getElementById("attempts");
const selector = document.getElementById("mode");
const taskList = document.getElementById("task-list");
const statuses = {
  valid: "合格", invalid: "不合格", timeout: "超时", no_submission: "缺交", tool_error: "工具故障"
};
const listing = {
  available: "可下载", qualification: "复跑验证中", catalog: "待发布"
};
const protocols = {
  "published-aes-v1": "AES-128 原始试验",
  "btassign-native-v1": "BTAssign 限时评测",
  "suite-timed-v1": "题库限时评测",
  "suite-practice-v1": "本地练习"
};
const scoreDetails = {
  routing: "依次比较布线溢出、95% 分位利用率、超出 90% 容量的用量。数值越小越好。",
  points: "满分 100。分数综合各工作条件下的分层选择和提交的时序证据。",
  placement: "依次比较各情景最大位移合计、总位移、官方连线代价变化。数值越小越好。",
  "placement-joined": "先比较整份布局相对原版的官方连线代价变化。相同时再依次比较各窗口的最大位移合计和总位移。数值越小越好。",
  "placement-robust": "同一份布局必须通过四种接点条件。取四种条件中最高的整版官方连线代价，与原版相比。相同时再比较各窗口的最大位移合计和总位移。数值越小越好。",
  contest: "分数为 ICCAD 官方连线代价。数值越小越好。"
};
const placementModes = {
  nominal: "常规",
  signal_escape: "信号接点预留",
  test_escape: "测试接点预留",
  congested_escape: "拥塞区接点预留"
};

function element(tag, value, className) {
  const item = document.createElement(tag);
  if (value != null) item.textContent = value;
  if (className) item.className = className;
  return item;
}

function heading(table, columns) {
  const row = table.createTHead().insertRow();
  for (const name of columns) {
    const cell = element("th", name);
    cell.scope = "col";
    row.append(cell);
  }
}

function isPlacement(spec) {
  return ["placement", "placement-joined", "placement-robust"].includes(spec.score_format);
}

function displayScore(row, spec) {
  if (row.score == null) return "—";
  if (isPlacement(spec)) {
    return row.score[0] === 1 ? "—" : row.score.slice(1).join(" / ");
  }
  if (spec.score_format !== "routing") {
    return Array.isArray(row.score) ? row.score.join(" / ") : String(row.score);
  }
  const [overflow, utilization, excess] = routingScore(row.score);
  return `${overflow} / ${(100 * utilization).toFixed(2)}% / ${(excess / 10).toFixed(1)} 轨道`;
}

function routingScore(score) {
  const [overflow, utilization, excess] = score.split(",");
  const [numerator, denominator = 1] = utilization.split("/").map(Number);
  return [Number(overflow), numerator / denominator, Number(excess)];
}

function showAttempts(button, name, spec, rows) {
  for (const previous of matrix.querySelectorAll("button[aria-pressed=true]")) {
    previous.setAttribute("aria-pressed", "false");
  }
  button.setAttribute("aria-pressed", "true");
  detail.hidden = false;
  detailTitle.textContent = `${name} · ${spec.title}`;
  const budget = rows[0].budget_seconds;
  const limit = budget == null ? "" : `每次限时 ${budget} 秒。`;
  explanation.textContent = (scoreDetails[spec.score_format] || "") + limit;
  attempts.replaceChildren();
  const showGap = spec.score_format === "contest";
  const showModes = spec.score_format === "placement-robust";
  const showJoined = showModes || spec.score_format === "placement-joined";
  const showScenarios = rows.some(row => Object.keys(row.scenario_ranks || row.scenarios || {}).length);
  const checkLabel = isPlacement(spec) ? "局部核对次数" : "候选复跑次数";
  const headings = ["题目版本", "第几次", "结果", "分数", "用时", checkLabel, "说明"];
  if (showGap) headings.push("比参考多出的代价");
  if (showJoined) headings.push(showModes ? "四种条件中最高的连线代价" : "整版官方连线代价");
  if (showModes) headings.push("各接点条件的整版连线代价");
  if (showScenarios) headings.push(isPlacement(spec) ? "各维修情景" : "各工作条件得分");
  heading(attempts, headings);
  const body = attempts.createTBody();
  for (const [index, row] of rows.entries()) {
    const seconds = row.elapsed_seconds;
    const values = [
      row.case_version, row.attempt ?? index + 1,
      row.full_credit ? "满分" : statuses[row.status],
      displayScore(row, spec), seconds == null ? "—" : `${seconds.toFixed(1)} 秒`,
      (row.feedback_calls ?? row.native_replay_count) ?? "—",
      row.reason || "—"
    ];
    if (showGap) values.push(row.reference_gap == null ? "—" : row.reference_gap.toLocaleString("zh-CN"));
    if (showJoined) values.push(row.joined_wire_score == null ? "—" : row.joined_wire_score.toLocaleString("zh-CN"));
    const target = body.insertRow();
    target.append(...values.map(value => element("td", value)));
    if (showModes) {
      const cell = target.insertCell();
      for (const [mode, label] of Object.entries(placementModes)) {
        const score = row.joined_mode_scores?.[mode];
        if (score != null) cell.append(element("small", `${label} ${score.toLocaleString("zh-CN")}`));
      }
      if (!cell.firstChild) cell.textContent = "—";
    }
    if (showScenarios) {
      const cell = target.insertCell();
      const conditions = {
        compute: "常规计算", late_activation: "输入晚到", tight_result: "输出时序收紧",
        activation_window: "输入时间窗口", compact: "层面积缩小", nominal: "正常工作",
        reset_release: "复位释放", tight_results: "输出时序收紧", late_quantizer: "量化器输入晚到"
      };
      if (isPlacement(spec)) {
        for (const [condition, score] of Object.entries(row.scenario_ranks || {})) {
          const label = condition.replace("scenario-", "情景 ");
          const value = score[0] === 1 ? "不合格" : displayScore({score}, spec);
          cell.append(element("small", `${label} ${value}`));
        }
      } else {
        for (const [condition, result] of Object.entries(row.scenarios || {})) {
          cell.append(element("small", `${conditions[condition] || condition} ${result.score}`));
        }
      }
      if (!cell.firstChild) cell.textContent = "—";
    }
  }
}

function groupBy(values, key) {
  const groups = new Map();
  for (const value of values) {
    const id = key(value);
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(value);
  }
  return groups.values();
}

function caseScores(cell, name, spec, records) {
  const groups = groupBy(records, run => JSON.stringify(
    [run.case_version, run.budget_seconds, run.agent, run.effort, run.protocol]
  ));
  for (const items of groups) {
    const valid = items.filter(run => run.status === "valid");
    const full = items.filter(run => run.full_credit).length;
    const submitted = items.filter(run => ["valid", "invalid"].includes(run.status)).length;
    const group = element("div", null, "score-group");
    const run = items[0];
    const setup = [run.agent, run.effort, protocols[run.protocol] ?? run.protocol,
                   `版本 ${run.case_version}`].filter(Boolean).join(" · ");
    group.append(element("small", setup, "muted"));
    const button = element("button", `${submitted}/${items.length} 交卷 · ${valid.length} 通过 · ${full} 满分`, "score");
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("aria-label", `${name}，${spec.title}，${setup}，${button.textContent}`);
    button.addEventListener("click", () => showAttempts(button, `${name} · ${setup}`, spec, items));
    group.append(button);
    if (valid.length && (spec.score_format === "routing" || isPlacement(spec))) {
      const metrics = row => spec.score_format === "routing" ? routingScore(row.score) : row.score.slice(1);
      const sorted = valid.map(row => ({row, metrics: metrics(row)})).sort((a, b) =>
        a.metrics[0] - b.metrics[0] || a.metrics[1] - b.metrics[1] || a.metrics[2] - b.metrics[2]
      );
      group.append(element("small", `最好结果 ${displayScore(sorted[0].row, spec)}`));
    }
    if (valid.length && spec.score_format === "points") {
      group.append(element("small", `最高 ${Math.max(...valid.map(row => row.score))} / 100`));
    }
    if (valid.length && spec.score_format === "contest") {
      group.append(element("small", `最低代价 ${Math.min(...valid.map(row => row.score)).toLocaleString("zh-CN")}`));
    }
    cell.append(group);
  }
}

function showMatrix() {
  detail.hidden = true;
  matrix.replaceChildren();
  const selected = data.runs.filter(run => run.mode === selector.value);
  const modelGroups = groupBy(selected, run => run.model || "本地练习");
  const scoredCases = new Set(selected.map(run => run.case));
  const cases = Object.entries(data.cases).filter(([id]) => scoredCases.has(id));
  heading(matrix, ["模型", ...cases.map(([, spec]) => spec.title)]);
  const tbody = matrix.createTBody();
  for (const runs of modelGroups) {
    const name = runs[0].model || "本地练习";
    const row = tbody.insertRow();
    const nameCell = element("th", name);
    nameCell.scope = "row";
    row.append(nameCell);
    for (const [id, spec] of cases) {
      const cell = row.insertCell();
      cell.className = "matrix-cell";
      const items = runs.filter(run => run.case === id);
      if (items.length === 0) {
        cell.append(element("span", "待测", "muted"));
        continue;
      }
      caseScores(cell, name, spec, items);
    }
  }
  if (selected.length === 0) {
    const cell = tbody.insertRow().insertCell();
    cell.colSpan = cases.length + 1;
    cell.textContent = "这个视图暂无成绩";
  }
}

for (const spec of Object.values(data.cases)) {
  const row = element("div", null, "task");
  const title = spec.status === "available" ? element("a", spec.title) : element("strong", spec.title);
  if (title.tagName === "A") {
    title.href = `${data.source_tree}/benchmarks/${spec.directory}`;
  }
  row.append(title, element("span", spec.stage, "stage muted"),
             element("span", `${listing[spec.status]} · ${(spec.budget_seconds / 60).toFixed(1)} 分钟`));
  taskList.append(row);
}
selector.addEventListener("change", showMatrix);
showMatrix();
