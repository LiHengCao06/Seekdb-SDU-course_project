import {setup,cover} from "./home.js";
import {api, setCsrf} from "/assets/shared/api.js";
const $ = (selector) => document.querySelector(selector);
const escape = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const state = {user: null, view: "catalog", booksPage: 1, loansPage: 1, readersPage: 1, epoch: 0, requests: new Map(), busy: new Set()};
state.categories=[];
const home=setup({showView,showBook,escape,state,empty});
let toastTimer;
function toast(message, error = false) { clearTimeout(toastTimer); $("#toast").textContent = message; $("#toast").classList.toggle("error", error); $("#toast").hidden = false; toastTimer = setTimeout(() => $("#toast").hidden = true, 5000); }
function empty(message, error = false) { return `<div class="empty-state ${error ? "error-state" : ""}">${escape(message)}</div>`; }
function signedOut() { $("#semantic-result").replaceChildren(); $("#loan-items").replaceChildren(); $("#reader-items").replaceChildren(); $("#quick").reset(); $("#mode").onchange(); $("#semantic-form").reset(); $("#catalog-form").reset(); state.epoch++; state.user = null; state.requests.clear(); setCsrf(""); $("#login-view").hidden = false; $("#app-view").hidden = true; if ($("#book-dialog").open) $("#book-dialog").close(); if ($("#reader-dialog").open) $("#reader-dialog").close(); }
window.addEventListener("session-expired", signedOut);
function date(value) { return new Intl.DateTimeFormat("zh-CN", {year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(value)); }
function paginate(target, response, callback) {
  const total = Math.max(1, Math.ceil(response.total / response.page_size));
  $(target).innerHTML = `<button ${response.page <= 1 ? "disabled" : ""} data-step="-1">上一页</button><span>${response.page} / ${total}</span><button ${response.page >= total ? "disabled" : ""} data-step="1">下一页</button>`;
  $(target).querySelectorAll("button").forEach(button => button.addEventListener("click", () => callback(response.page + Number(button.dataset.step))));
}
async function signedIn(session) {
  state.epoch++; state.user = session.user; setCsrf(session.csrf_token); state.requests.clear();
  $("#login-view").hidden = true; $("#app-view").hidden = false;
  $("#identity-name").textContent = state.user.display_name;
  $("#identity-role").textContent = state.user.role === "ADMIN" ? "图书室管理员" : "普通读者";
  $("#admin-books").hidden = $("#admin-loans").hidden = true;
  $("#nav-readers").hidden = state.user.role !== "ADMIN"; $("#nav-loans").hidden = state.user.role !== "READER";
  state.booksPage = state.loansPage = state.readersPage = 1;
  const epoch = state.epoch;
  try {
    const [meta, categories] = await Promise.all([api("/system"), api("/categories")]);
    if (epoch !== state.epoch) return;
    $("#admin-books").hidden = state.user.role !== "ADMIN" || meta.components.catalog !== "connected";
    $("#admin-loans").hidden = state.user.role !== "ADMIN" || meta.components.loans !== "connected";
    $("#demo-notice").hidden = !meta.demo;
    state.categories=categories;
    $("#category-filter").innerHTML = '<option value="">全部类别</option>' + categories.map(c => `<option value="${c.id}">${escape(c.name)}</option>`).join("");
    $("#semantic-category").innerHTML=$("#category-filter").innerHTML;
  } catch (error) { if (state.user) toast(error.message, true); }
  if (epoch === state.epoch) showView("home");
}
$("#login-form").addEventListener("submit", async event => {
  event.preventDefault(); const form = event.currentTarget; const button = form.querySelector("[type=submit]"); button.disabled = true; button.textContent = "正在登录…"; $("#login-error").textContent = "";
  try { const data = Object.fromEntries(new FormData(form)); const session = await api("/auth/login", {method:"POST", body:data}); form.password.value = ""; await signedIn(session); }
  catch (error) { $("#login-error").textContent = error.message; }
  finally { button.disabled = false; button.textContent = "登录"; }
});
$("#logout").addEventListener("click", async () => { try { await api("/auth/logout", {method:"POST"}); signedOut(); $("#login-error").textContent = ""; } catch (error) { toast(error.message, true); } });
function showView(view) {
  if (!state.user || (view === "readers" && state.user.role !== "ADMIN") || (view === "loans" && state.user.role !== "READER")) return;
  state.view = view;
  window.scrollTo(0,0);
  if (view==="home") home();
  document.querySelectorAll(".view").forEach(section => section.hidden = section.id !== `view-${view}`);
  document.querySelectorAll(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.view === view));
  $("#breadcrumb").textContent = {home:"首页",catalog:"探索书库", loans:"我的借阅", search:"智能找书", readers:"读者管理"}[view];
  if (view === "catalog") loadBooks(); if (view === "loans") loadLoans(); if (view === "readers") loadReaders();
}
document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", () => showView(button.dataset.view)));
function bookCard(book) {
  return `<article class="book-card"><div class="book-top">${cover(book,escape)}<span class="category">${escape(book.category.name)}</span></div><h3>${escape(book.title)}</h3><p class="author">${escape(book.authors.map(a => a.name).join(" / "))}</p><p class="summary">${escape(book.summary)}</p><div class="book-bottom"><span class="stock ${book.available_copies ? "" : "empty"}">${book.available_copies ? `可借 ${book.available_copies} / ${book.total_copies} 册` : "暂无可借"}</span><button class="text-button" data-book="${book.id}">查看详情 →</button></div></article>`;
}
function bindBookDetails(target) { $(target).querySelectorAll("[data-book]").forEach(button => button.addEventListener("click", () => showBook(Number(button.dataset.book)))); }
async function loadBooks() {
  const epoch = state.epoch, query = new URLSearchParams(new FormData($("#catalog-form")));
  if (!query.get("category_id")) query.delete("category_id"); query.set("available_only", $("#catalog-form").available_only.checked); query.set("page", state.booksPage); query.set("page_size", 12);
  $("#catalog-items").innerHTML = empty("正在读取馆藏…"); $("#catalog-pagination").innerHTML = "";
  try { const result = await api(`/books?${query}`); if (epoch !== state.epoch) return;
    $("#catalog-count").textContent = `共 ${result.total} 种图书`;
    $("#catalog-items").innerHTML = result.items.length ? result.items.map(bookCard).join("") : empty("没有符合条件的图书，试试其他关键词或筛选条件。");
    bindBookDetails("#catalog-items"); paginate("#catalog-pagination", result, page => {state.booksPage = page; loadBooks();});
  } catch (error) { if (epoch === state.epoch) { $("#catalog-items").innerHTML = empty(error.message, true); $("#catalog-count").textContent = "读取失败"; } }
}
$("#catalog-form").addEventListener("submit", event => {event.preventDefault(); state.booksPage = 1; loadBooks();});
async function showBook(id) {
  const epoch = state.epoch;
  try { const book = await api(`/books/${id}`); if (epoch !== state.epoch) return;
    $("#book-detail").innerHTML = `<p class="eyebrow">${escape(book.category.name)}</p><h2>${escape(book.title)}</h2><p class="author">${escape(book.authors.map(a => a.name).join(" / "))}</p><p class="muted">ISBN　${escape(book.isbn || "暂无")}</p><p class="detail-summary">${escape(book.summary)}</p><div class="detail-info"><span>馆藏 ${book.total_copies} 册</span><span>可借 ${book.available_copies} 册</span></div><div class="detail-actions">${state.user.role === "READER" ? `<button id="borrow-book" class="primary" ${book.available_copies ? "" : "disabled"}>${book.available_copies ? "借阅这本书" : "暂无可借库存"}</button>` : '<p class="muted">借阅操作请使用读者账号，图书维护由管理模块提供。</p>'}</div>`;
    if ($("#borrow-book")) $("#borrow-book").addEventListener("click", () => borrowBook(book.id));
    $("#book-dialog").showModal();
  } catch (error) { toast(error.message, true); }
}
$(".dialog-close").addEventListener("click", () => $("#book-dialog").close());
async function borrowBook(id) {
  if (state.busy.has(`book-${id}`)) return; state.busy.add(`book-${id}`); const button = $("#borrow-book"); button.disabled = true; button.textContent = "正在办理…";
  if (!state.requests.has(id)) state.requests.set(id, crypto.randomUUID());
  try { await api("/loans", {method:"POST", body:{book_id:id, request_id:state.requests.get(id)}}); state.requests.delete(id); $("#book-dialog").close(); toast("借阅成功，可在“我的借阅”查看到期时间"); if(state.view==="search")$("#semantic-form").requestSubmit();else if(state.view==="catalog")await loadBooks(); }
  catch (error) { if (error.status >= 400 && error.status < 500) state.requests.delete(id); toast(error.message, true); }
  finally { state.busy.delete(`book-${id}`); button.disabled = false; button.textContent = "借阅这本书"; }
}
async function loadLoans() {
  const epoch = state.epoch; $("#loan-items").innerHTML = empty("正在读取借阅记录…"); $("#loan-pagination").innerHTML = "";
  try { const result = await api(`/loans/mine?page=${state.loansPage}&page_size=20`); if (epoch !== state.epoch) return;
    $("#loan-items").innerHTML = result.items.length ? `<div class="table-wrap"><table><thead><tr><th>图书</th><th>借阅日期</th><th>到期日期</th><th>状态</th><th>操作</th></tr></thead><tbody>${result.items.map(loan => {const overdue = loan.state === "ACTIVE" && new Date(loan.due_at) < new Date(); return `<tr><td>${escape(loan.book.title)}</td><td>${date(loan.borrowed_at)}</td><td>${date(loan.due_at)}</td><td><span class="badge ${overdue ? "danger" : loan.state === "ACTIVE" ? "" : "neutral"}">${overdue ? "已逾期" : {ACTIVE:"借阅中",RETURNED:"已归还",LOST:"丢失处理",DAMAGED:"损坏处理"}[loan.state]}</span></td><td><div class="row-actions">${loan.state === "ACTIVE" ? `<button data-renew="${loan.id}" ${loan.renew_count >= 1 || overdue ? "disabled" : ""}>${loan.renew_count ? "已续借" : "续借"}</button><button data-return="${loan.id}">归还</button>` : "—"}</div></td></tr>`;}).join("")}</tbody></table></div>` : empty("还没有借阅记录，去馆藏书目挑一本书吧。");
    $("#loan-items").querySelectorAll("[data-renew],[data-return]").forEach(button => button.addEventListener("click", () => loanAction(button, button.dataset.renew ? "renew" : "return", Number(button.dataset.renew || button.dataset.return))));
    paginate("#loan-pagination", result, page => {state.loansPage = page; loadLoans();});
  } catch (error) { if (epoch === state.epoch) $("#loan-items").innerHTML = empty(error.message, true); }
}
async function loanAction(button, action, id) {
  if (state.busy.has(`loan-${id}`)) return; state.busy.add(`loan-${id}`); button.disabled = true;
  try { await api(`/loans/${id}/${action}`, {method:"POST"}); toast(action === "renew" ? "续借成功，到期日期已更新" : "归还成功"); await loadLoans(); }
  catch (error) { toast(error.message, true); button.disabled = false; } finally { state.busy.delete(`loan-${id}`); }
}
$("#refresh-loans").addEventListener("click", loadLoans);
$("#semantic-form").addEventListener("submit", async event => {
  event.preventDefault(); const form = event.currentTarget, button = form.querySelector("button"), epoch = state.epoch; button.disabled = true; $("#semantic-result").innerHTML = empty("正在查找相关图书…");
  try { const result = await api("/search/semantic", {method:"POST", body:{query:form.query.value, category_id:Number(form.category_id.value)||null, top_k:Number(form.top_k.value), available_only:form.available_only.checked}}); if (epoch !== state.epoch) return;
    $("#semantic-result").innerHTML = result.items.length ? `<div class="book-grid">${result.items.map(item => bookCard(item.book)).join("")}</div>` : empty("没有找到相关图书，试试更具体的描述。"); bindBookDetails("#semantic-result");
  } catch (error) { if (epoch === state.epoch) $("#semantic-result").innerHTML = empty(error.code === "MODULE_NOT_CONNECTED" ? "语义找书服务正在接入。你可以先使用馆藏书目的普通查询。" : error.message, true); }
  finally { button.disabled = false; }
});
async function loadReaders() {
  const epoch = state.epoch, q = new FormData($("#readers-filter")).get("q"); $("#reader-items").innerHTML = empty("正在读取读者…"); $("#reader-pagination").innerHTML = "";
  try { const result = await api(`/readers?${new URLSearchParams({q,page:state.readersPage,page_size:20})}`); if (epoch !== state.epoch) return;
    $("#reader-items").innerHTML = result.items.length ? `<div class="table-wrap"><table><thead><tr><th>读者</th><th>账号</th><th>额度 / 天数</th><th>状态</th><th>操作</th></tr></thead><tbody>${result.items.map(r => `<tr><td>${escape(r.display_name)}</td><td>${escape(r.username)}</td><td>${r.max_loans} 本 / ${r.loan_days} 天</td><td><span class="badge ${r.enabled && r.eligible ? "" : "danger"}">${!r.enabled ? "账号停用" : r.eligible ? "可借阅" : "资格暂停"}</span></td><td><div class="row-actions"><button data-edit-reader="${r.id}">编辑</button><button data-reader="${r.id}" data-key="eligible" data-next="${!r.eligible}">${r.eligible ? "暂停借阅" : "恢复借阅"}</button><button data-reader="${r.id}" data-key="enabled" data-next="${!r.enabled}">${r.enabled ? "停用账号" : "启用账号"}</button></div></td></tr>`).join("")}</tbody></table></div>` : empty("没有符合条件的读者。");
    $("#reader-items").querySelectorAll("[data-reader]").forEach(button => button.addEventListener("click", async () => {button.disabled = true; try {await api(`/readers/${button.dataset.reader}`, {method:"PATCH", body:{[button.dataset.key]:button.dataset.next === "true"}}); toast("读者状态已更新"); await loadReaders();} catch(error) {toast(error.message,true); button.disabled = false;}}));
    $("#reader-items").querySelectorAll("[data-edit-reader]").forEach(button => button.addEventListener("click", () => {
      const reader = result.items.find(r => r.id === Number(button.dataset.editReader));
      const form = $("#edit-reader-form"); form.elements.id.value = reader.id; form.display_name.value = reader.display_name; form.max_loans.value = reader.max_loans; form.loan_days.value = reader.loan_days; $("#reader-dialog").showModal();
    }));
    paginate("#reader-pagination",result,page=>{state.readersPage=page;loadReaders();});
  } catch (error) { if (epoch === state.epoch) $("#reader-items").innerHTML = empty(error.message, true); }
}
$("#readers-filter").addEventListener("submit",event=>{event.preventDefault();state.readersPage=1;loadReaders();});
$("#reader-form").addEventListener("submit",async event=>{
  event.preventDefault();const form=event.currentTarget,button=form.querySelector("button");button.disabled=true;
  try {const body=Object.fromEntries(new FormData(form));body.max_loans=Number(body.max_loans);body.loan_days=Number(body.loan_days);await api("/readers",{method:"POST",body});form.reset();toast("读者账号已创建");state.readersPage=1;await loadReaders();}
  catch(error){toast(error.message,true);}finally{button.disabled=false;}
});
(async()=>{try{await signedIn(await api("/auth/me"));}catch{signedOut();}})();

$("#close-reader-dialog").addEventListener("click", () => $("#reader-dialog").close());
$("#edit-reader-form").addEventListener("submit", async event => {
  event.preventDefault();const form=event.currentTarget,button=form.querySelector("button");button.disabled=true;
  try {await api(`/readers/${form.elements.id.value}`, {method:"PATCH", body:{display_name:form.display_name.value,max_loans:Number(form.max_loans.value),loan_days:Number(form.loan_days.value)}});$("#reader-dialog").close();toast("读者资料已保存");await loadReaders();}
  catch(error){toast(error.message,true);}finally{button.disabled=false;}
});

for (const input of document.querySelectorAll('input[type="password"]')) {
  const label = input.closest("label");
  const field = document.createElement("div");
  field.className = "password-field";
  label.before(field);
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "password-toggle";
  toggle.innerHTML = '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2 12Q12 -4 22 12Q12 28 2 12Z"/><circle cx="12" cy="12" r="3"/><path class="slash" d="M4 4L20 20"/></svg>';
  field.append(label, toggle);
  function reveal(visible) {
    input.type = visible ? "text" : "password";
    toggle.title = visible ? "隐藏密码" : "显示密码";
    toggle.setAttribute("aria-label", toggle.title);
    toggle.classList.toggle("visible", visible);
  }
  reveal(false);
  toggle.addEventListener("click", () => reveal(input.type === "password"));
  input.form.addEventListener("reset", () => reveal(false));
  input.form.addEventListener("submit", () => reveal(false));
  field.closest("details")?.addEventListener("toggle", () => reveal(false));
}
