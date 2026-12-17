import {api, setCsrf} from "../../shared/api.js";

const $ = (id) => document.getElementById(id);
const notice = $("notice");
let categories = [];
let authors = [];
let editingBookId = null;
let inventoryBook = null;
let bookFilters = new URLSearchParams();
let syncFilters = new URLSearchParams();
let bookPage = 1;
let syncPage = 1;

function message(text) {
  notice.textContent = text || "";
}

function cell(row, text) {
  const td = row.insertCell();
  td.textContent = text == null ? "" : String(text);
  return td;
}

function actionButton(parent, label, handler, className = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  if (className) button.className = className;
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await handler();
    } catch (error) {
      message(error.message);
    } finally {
      button.disabled = false;
    }
  });
  parent.append(button);
  return button;
}

// ---------------- session ----------------
async function boot() {
  try {
    const me = await api("/auth/me");
    setCsrf(me.csrf_token);
    if (me.user.role !== "ADMIN") {
      $("login-hint").hidden = false;
      $("login-hint").textContent = "当前账号不是管理员，无法使用图书管理页面。";
      return;
    }
  } catch (error) {
    $("login-hint").hidden = false;
    return;
  }
  $("workspace").hidden = false;
  $("open-create").hidden = false;
  window.addEventListener("session-expired", () => {
    $("workspace").hidden = true;
    $("open-create").hidden = true;
    $("login-hint").hidden = false;
    $("login-hint").textContent = "会话已过期，请重新登录。";
  });
  await Promise.all([loadCategories(), loadAuthors()]);
  await Promise.all([loadBooks(1), loadSync(1)]);
}

// ---------------- categories & authors ----------------
function renderManageList(container, items, renamePath, deletePath, withQuery) {
  container.textContent = "";
  if (!items.length) {
    const li = document.createElement("li");
    li.className = "muted";
    li.textContent = "暂无数据";
    container.append(li);
    return;
  }
  for (const item of items) {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = `${item.name}（#${item.id}）`;
    li.append(name);
    const actions = document.createElement("span");
    actions.className = "row-actions";
    actionButton(actions, "改名", async () => {
      const next = window.prompt("新的名称", item.name);
      if (next === null) return;
      await api(renamePath(item.id), {method: "PATCH", body: {name: next}});
      message("已保存。");
      await afterTaxonomyChange(withQuery);
    });
    actionButton(actions, "删除", async () => {
      if (!window.confirm(`确定删除“${item.name}”吗？`)) return;
      await api(deletePath(item.id), {method: "DELETE"});
      message("已删除。");
      await afterTaxonomyChange(withQuery);
    }, "danger");
    li.append(actions);
    container.append(li);
  }
}

async function afterTaxonomyChange(kind) {
  await Promise.all([loadCategories(), loadAuthors(), loadBooks(bookPage), loadSync(syncPage)]);
}

async function loadCategories() {
  categories = await api("/categories");
  const filter = $("filter-category");
  const formSelect = $("form-category");
  const current = filter.value;
  filter.textContent = "";
  const all = document.createElement("option");
  all.value = "";
  all.textContent = "全部类别";
  filter.append(all);
  formSelect.textContent = "";
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "请选择类别";
  formSelect.append(placeholder);
  for (const item of categories) {
    const option = document.createElement("option");
    option.value = String(item.id);
    option.textContent = item.name;
    filter.append(option);
    formSelect.append(option.cloneNode(true));
  }
  if (current && categories.some((c) => String(c.id) === current)) filter.value = current;
  renderManageList($("category-list"), categories,
    (id) => `/categories/${id}`, (id) => `/categories/${id}`, "category");
}

async function loadAuthors() {
  authors = await api("/authors");
  const container = $("author-checks");
  const checked = new Set(
    Array.from(container.querySelectorAll("input:checked")).map((input) => Number(input.value))
  );
  container.textContent = "";
  if (!authors.length) {
    const span = document.createElement("span");
    span.className = "muted";
    span.textContent = "暂无作者，请先在“作者维护”中添加。";
    container.append(span);
  }
  for (const item of authors) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = String(item.id);
    if (checked.has(item.id)) input.checked = true;
    const text = document.createElement("span");
    text.textContent = item.name;
    label.append(input, text);
    container.append(label);
  }
  renderManageList($("author-list"), authors,
    (id) => `/authors/${id}`, (id) => `/authors/${id}`, "author");
}

// ---------------- books ----------------
async function loadBooks(target) {
  const query = new URLSearchParams(bookFilters);
  query.set("page", String(target));
  query.set("page_size", "20");
  const result = await api(`/admin/books?${query}`);
  const pages = Math.max(1, Math.ceil(result.total / result.page_size));
  if (target > pages) return loadBooks(pages);
  bookPage = target;
  const rows = $("book-rows");
  rows.textContent = "";
  $("books-empty").hidden = result.items.length > 0;
  for (const book of result.items) {
    const tr = document.createElement("tr");
    cell(tr, book.id);
    cell(tr, book.isbn || "—");
    cell(tr, book.title);
    cell(tr, book.category.name);
    cell(tr, book.authors.map((a) => a.name).join("、"));
    cell(tr, `${book.available_copies} / ${book.total_copies}`);
    const statusCell = cell(tr, book.status === "ACTIVE" ? "在架" : "已下架");
    if (book.status !== "ACTIVE") statusCell.className = "badge-inactive";
    const ops = tr.insertCell();
    const actions = document.createElement("span");
    actions.className = "row-actions";
    if (book.status === "ACTIVE") {
      actionButton(actions, "编辑", () => openEditDialog(book), "text-button");
      actionButton(actions, "调馆藏", () => openInventoryDialog(book), "text-button");
      actionButton(actions, "下架", async () => {
        if (!window.confirm(`确定将《${book.title}》下架吗？下架后读者不再可见。`)) return;
        await api(`/books/${book.id}`, {method: "DELETE"});
        message(`《${book.title}》已下架，并已写入检索删除任务。`);
        await Promise.all([loadBooks(bookPage), loadSync(1)]);
      }, "danger");
    }
    ops.append(actions);
    rows.append(tr);
  }
  $("books-page").textContent = `第 ${bookPage} / ${pages} 页（共 ${result.total} 条）`;
  $("books-prev").disabled = bookPage <= 1;
  $("books-next").disabled = bookPage >= pages;
}

function fillBookForm(book) {
  const form = $("book-form");
  const fields = form.elements;
  form.reset();
  $("book-error").textContent = "";
  fields.title.value = book ? book.title : "";
  fields.isbn.value = book ? book.isbn || "" : "";
  $("form-category").value = book ? String(book.category.id) : "";
  fields.summary.value = book ? book.summary : "";
  fields.total_copies.value = book ? String(book.total_copies) : "1";
  $("total-row").hidden = Boolean(book);
  fields.total_copies.disabled = Boolean(book);
  $("edit-total-hint").hidden = !book;
  const selected = new Set(book ? book.authors.map((a) => a.id) : []);
  for (const input of $("author-checks").querySelectorAll("input")) {
    input.checked = selected.has(Number(input.value));
  }
  $("book-dialog-title").textContent = book ? `编辑《${book.title}》` : "新增图书";
}

function openCreateDialog() {
  editingBookId = null;
  if (!categories.length || !authors.length) {
    message("请先添加至少一个类别和一位作者。");
    return;
  }
  fillBookForm(null);
  $("book-dialog").showModal();
}

function openEditDialog(book) {
  editingBookId = book.id;
  fillBookForm(book);
  $("book-dialog").showModal();
}

async function submitBookForm(event) {
  event.preventDefault();
  const form = $("book-form");
  const fields = form.elements;
  $("book-error").textContent = "";
  const authorIds = Array.from($("author-checks").querySelectorAll("input:checked"))
    .map((input) => Number(input.value));
  const payload = {
    title: fields.title.value.trim(),
    isbn: fields.isbn.value.trim() || null,
    category_id: Number(fields.category_id.value),
    author_ids: authorIds,
    summary: fields.summary.value.trim(),
  };
  if (!payload.category_id) {
    $("book-error").textContent = "请选择类别。";
    return;
  }
  if (!authorIds.length) {
    $("book-error").textContent = "请至少选择一位作者。";
    return;
  }
  try {
    if (editingBookId === null) {
      payload.total_copies = Number(fields.total_copies.value);
      const created = await api("/books", {method: "POST", body: payload});
      message(`已新增《${created.title}》，并已写入检索同步任务。`);
    } else {
      await api(`/books/${editingBookId}`, {method: "PATCH", body: payload});
      message("已保存修改。");
    }
    $("book-dialog").close();
    await Promise.all([loadBooks(bookPage), loadSync(1)]);
  } catch (error) {
    $("book-error").textContent = error.message;
  }
}

function openInventoryDialog(book) {
  inventoryBook = book;
  const form = $("inventory-form");
  form.reset();
  $("inventory-error").textContent = "";
  $("inventory-book").textContent =
    `《${book.title}》 当前馆藏 ${book.total_copies}，可借 ${book.available_copies}`;
  $("inventory-dialog").showModal();
}

async function submitInventory(event) {
  event.preventDefault();
  const form = $("inventory-form");
  $("inventory-error").textContent = "";
  try {
    const delta = Number(form.elements.delta.value);
    const reason = form.elements.reason.value.trim();
    const updated = await api(`/books/${inventoryBook.id}/inventory-adjustments`, {
      method: "POST", body: {delta, reason},
    });
    $("inventory-dialog").close();
    message(`馆藏已调整：总量 ${updated.total_copies}，可借 ${updated.available_copies}。`);
    await loadBooks(bookPage);
  } catch (error) {
    $("inventory-error").textContent = error.message;
  }
}

// ---------------- authors / categories forms ----------------
function bindManageForms() {
  $("author-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = event.target.elements.namedItem("name");
    try {
      await api("/authors", {method: "POST", body: {name: input.value.trim()}});
      input.value = "";
      message("已添加作者。");
      await afterTaxonomyChange("author");
    } catch (error) {
      message(error.message);
    }
  });
  $("category-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = event.target.elements.namedItem("name");
    try {
      await api("/categories", {method: "POST", body: {name: input.value.trim()}});
      input.value = "";
      message("已添加类别。");
      await afterTaxonomyChange("category");
    } catch (error) {
      message(error.message);
    }
  });
}

// ---------------- sync jobs ----------------
const stateNames = {PENDING: "待处理", RUNNING: "处理中", DONE: "完成", FAILED: "失败"};
const operationNames = {UPSERT: "重建/更新索引", DELETE: "删除索引"};

async function loadSync(target) {
  const [status, jobs] = await Promise.all([
    api("/admin/sync/status"),
    api(`/admin/sync-jobs?${new URLSearchParams({
      ...Object.fromEntries(syncFilters),
      page: String(target), page_size: "20",
    })}`),
  ]);
  $("sync-summary").textContent =
    `待处理 ${status.counts.PENDING} · 处理中 ${status.counts.RUNNING} · 完成 ${status.counts.DONE} · 失败 ${status.counts.FAILED} · 共 ${status.total}`;
  const pages = Math.max(1, Math.ceil(jobs.total / jobs.page_size));
  if (target > pages) return loadSync(pages);
  syncPage = target;
  const rows = $("sync-rows");
  rows.textContent = "";
  $("sync-empty").hidden = jobs.items.length > 0;
  for (const job of jobs.items) {
    const tr = document.createElement("tr");
    cell(tr, job.id);
    cell(tr, `#${job.book_id} ${job.book_title || ""}`);
    cell(tr, job.target_version);
    cell(tr, operationNames[job.operation] || job.operation);
    cell(tr, stateNames[job.state] || job.state);
    cell(tr, job.retry_count);
    const errCell = cell(tr, job.last_error || "");
    errCell.className = job.last_error ? "error-text" : "";
    cell(tr, job.created_at ? new Date(job.created_at).toLocaleString() : "");
    const ops = tr.insertCell();
    if (job.state === "FAILED") {
      actionButton(ops, "重试", async () => {
        await api(`/admin/sync-jobs/${job.id}/retry`, {method: "POST", body: {}});
        message(`任务 ${job.id} 已重新排队，等待 worker 处理。`);
        await loadSync(syncPage);
      }, "text-button");
    }
    rows.append(tr);
  }
  $("sync-page").textContent = `第 ${syncPage} / ${pages} 页（共 ${jobs.total} 条）`;
  $("sync-prev").disabled = syncPage <= 1;
  $("sync-next").disabled = syncPage >= pages;
}

// ---------------- wiring ----------------
function bindEvents() {
  $("open-create").addEventListener("click", openCreateDialog);
  $("book-cancel").addEventListener("click", () => $("book-dialog").close());
  $("book-form").addEventListener("submit", submitBookForm);
  $("inventory-cancel").addEventListener("click", () => $("inventory-dialog").close());
  $("inventory-form").addEventListener("submit", submitInventory);
  $("book-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    const data = new FormData(event.target);
    bookFilters = new URLSearchParams();
    for (const [key, value] of data.entries()) {
      if (String(value).trim() !== "") bookFilters.set(key, String(value).trim());
    }
    loadBooks(1).catch((error) => message(error.message));
  });
  $("books-prev").addEventListener("click", () => loadBooks(bookPage - 1).catch((e) => message(e.message)));
  $("books-next").addEventListener("click", () => loadBooks(bookPage + 1).catch((e) => message(e.message)));
  $("sync-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    const state = new FormData(event.target).get("state");
    syncFilters = new URLSearchParams(state ? {state: String(state)} : {});
    loadSync(1).catch((error) => message(error.message));
  });
  $("sync-prev").addEventListener("click", () => loadSync(syncPage - 1).catch((e) => message(e.message)));
  $("sync-next").addEventListener("click", () => loadSync(syncPage + 1).catch((e) => message(e.message)));
  $("sync-refresh").addEventListener("click", () => loadSync(syncPage).catch((e) => message(e.message)));
  $("sync-rebuild").addEventListener("click", async () => {
    if (!window.confirm("将为全部书目登记重建任务（在架生成 UPSERT，下架生成 DELETE），确认继续？")) return;
    try {
      const result = await api("/admin/sync/rebuild", {method: "POST", body: {}});
      message(`已登记 ${result.enqueued} 条重建任务（在架 ${result.active}，下架 ${result.inactive}）。`);
      await loadSync(1);
    } catch (error) {
      message(error.message);
    }
  });
  bindManageForms();
}

boot().catch((error) => message(error.message));
bindEvents();
