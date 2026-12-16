import {api, setCsrf} from "../../shared/api.js";

const byId = (id) => document.getElementById(id);
const notice = byId("notice");
const stateNames = {ACTIVE: "借阅中", RETURNED: "已归还", LOST: "丢失", DAMAGED: "损坏"};
let page = 1;
let filters = new URLSearchParams();
let refreshId = 0;
let pendingBorrow;
let canWrite = false;

function message(text) {
  notice.textContent = text;
}

function cell(row, text) {
  const element = row.insertCell();
  element.textContent = text;
  return element;
}

function addAction(parent, label, action) {
  const button = document.createElement("button");
  button.textContent = label;
  button.type = "button";
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await action();
    } catch (error) {
      message(error.message);
    } finally {
      button.disabled = false;
    }
  });
  parent.append(button);
}

async function markIssue(loanId, state) {
  const note = window.prompt(state === "LOST" ? "请输入丢失说明" : "请输入损坏说明");
  if (note === null) return;
  if (!note.trim() || note.trim().length > 500) {
    message("说明应为 1 至 500 字。");
    return;
  }
  await api(`/admin/loans/${loanId}/resolve`, {
    method: "POST", body: {state, resolution_note: note.trim()},
  });
  await afterWrite("处理已登记。");
}

async function afterWrite(text) {
  message(text);
  try {
    await Promise.all([loadPage(page), loadStats()]);
  } catch (error) {
    message(`${text} 刷新失败，${error.message}`);
  }
}

async function loadPage(target) {
  const current = ++refreshId;
  const query = new URLSearchParams(filters);
  query.set("page", target);
  const result = await api(`/admin/loans?${query}`);
  if (current !== refreshId) return;
  const pages = Math.max(1, Math.ceil(result.total / result.page_size));
  if (target > pages) return loadPage(pages);
  page = target;
  const records = byId("records");
  records.replaceChildren();
  for (const entry of result.items) {
    const row = records.insertRow();
    cell(row, entry.id);
    cell(row, `${entry.reader_name}（${entry.reader_id}）`);
    cell(row, entry.book.title);
    cell(row, new Date(entry.due_at).toLocaleString("zh-CN", {hour12: false}));
    const badge = document.createElement("span");
    badge.className = entry.overdue ? "badge danger" : "badge";
    badge.textContent = entry.overdue ? "逾期" : stateNames[entry.state];
    row.insertCell().append(badge);
    const actions = row.insertCell();
    if (entry.state === "ACTIVE") {
      actions.className = "row-actions";
      addAction(actions, "归还", async () => {
        await api(`/loans/${entry.id}/return`, {method: "POST"});
        await afterWrite("归还已登记。");
      });
      addAction(actions, "登记丢失", () => markIssue(entry.id, "LOST"));
      addAction(actions, "登记损坏", () => markIssue(entry.id, "DAMAGED"));
      if (!canWrite) {
        for (const button of actions.children) {
          button.disabled = true;
          button.title = "借阅写入服务尚未接入";
        }
      }
    } else {
      actions.textContent = entry.resolution_note ?? "—";
    }
  }
  if (!result.items.length) cell(records.insertRow(), "无符合条件的记录").colSpan = 6;
  byId("page").textContent = `第 ${page} / ${pages} 页，共 ${result.total} 条`;
  byId("prev").disabled = page <= 1;
  byId("next").disabled = page >= pages;
}

async function loadStats() {
  const data = await api("/admin/stats/loans");
  const stats = byId("stats");
  stats.replaceChildren();
  for (const [title, items] of [
    ["热门图书", data.popular.map((row) => [row.title, `${row.loan_count} 次`])],
    ["分类借阅", data.categories.map((row) => [row.name, `${row.loan_count} 次`])],
    ["逾期读者", data.overdue.map((row) => [`${row.display_name}（${row.user_id}）`, `${row.overdue_count} 笔`])],
  ]) {
    const section = document.createElement("section");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const list = document.createElement("ul");
    for (const [name, count] of items.length ? items : [["暂无记录", ""]]) {
      const li = document.createElement("li");
      const value = document.createElement("span");
      value.textContent = count;
      li.append(name, value);
      list.append(li);
    }
    section.append(heading, list);
    stats.append(section);
  }
}

function report(error) {
  message(error.message);
}

byId("filters").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  filters = new URLSearchParams();
  for (const name of ["reader_id", "state"]) {
    if (form.get(name)) filters.set(name, form.get(name));
  }
  if (form.has("overdue_only")) filters.set("overdue_only", "true");
  if (canWrite) message("");
  loadPage(1).catch(report);
});
byId("prev").addEventListener("click", () => loadPage(page - 1).catch(report));
byId("next").addEventListener("click", () => loadPage(page + 1).catch(report));
byId("load-stats").addEventListener("click", () => loadStats().catch(report));
byId("open-borrow").addEventListener("click", () => {
  byId("borrow-error").textContent = "";
  byId("new-loan").showModal();
});
byId("cancel").addEventListener("click", () => byId("new-loan").close());
byId("borrow").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const reader_id = Number(form.get("reader_id"));
  const book_id = Number(form.get("book_id"));
  if (pendingBorrow?.reader_id !== reader_id || pendingBorrow?.book_id !== book_id) {
    pendingBorrow = {reader_id, book_id, request_id: crypto.randomUUID()};
  }
  const button = event.submitter;
  button.disabled = true;
  try {
    await api("/loans", {method: "POST", body: pendingBorrow});
    pendingBorrow = undefined;
    byId("new-loan").close();
    event.target.reset();
    await afterWrite("借出已登记。");
  } catch (error) {
    byId("borrow-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

window.addEventListener("session-expired", () => {
  byId("new-loan").close();
  byId("workspace").hidden = true;
  byId("open-borrow").hidden = true;
  message("请返回图书室重新登录。");
});

async function start() {
  const session = await api("/auth/me");
  if (session.user.role !== "ADMIN") {
    message("此页面需要管理员权限。");
    return;
  }
  setCsrf(session.csrf_token);
  const system = await api("/system");
  canWrite = system.components.loans === "connected";
  if (!canWrite) message("借阅写入服务尚未接入，当前仅开放查询与统计。");
  await loadPage(1);
  byId("open-borrow").hidden = !canWrite;
  byId("workspace").hidden = false;
  await loadStats();
}

start().catch(report);
