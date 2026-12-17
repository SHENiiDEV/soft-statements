const $ = (id) => document.getElementById(id);
const form = $("form");
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const day = (s) => s.split("-").reverse().join(".");
const banksById = Object.fromEntries(BANKS.map((b) => [b.id, b]));
let currentStatementId = null;

// По умолчанию — три последних полных месяца.
const now = new Date();
form.date_from.value = iso(new Date(now.getFullYear(), now.getMonth() - 3, 1));
form.date_to.value = iso(new Date(now.getFullYear(), now.getMonth(), 0));

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// ---------- банк и миниатюра шаблона ----------
function selectedBank() {
  return banksById[form.bank_id.value];
}

function templateThumb(bank) {
  const p = bank.palette;
  const s = bank.layout_style;
  const wrap = el("div", undefined, `thumb thumb-${s}`);
  wrap.style.setProperty("--p", p.primary);
  wrap.style.setProperty("--a", p.accent);
  wrap.style.setProperty("--bg", p.header_bg);
  wrap.style.setProperty("--tb", p.table_bg);
  const add = (cls) => { const n = el("div", undefined, cls); wrap.append(n); return n; };
  add("t-head");
  if (s === "classic" || s === "international") { add("t-left"); add("t-box"); }
  if (s === "nordic") { add("t-title"); add("t-meta"); add("t-line"); }
  if (s === "private") { add("t-grid"); add("t-big"); }
  if (s === "commercial") { add("t-left"); add("t-strip"); }
  if (s === "neobank") { add("t-card c1"); add("t-card c2"); add("t-card c3"); }
  if (s === "fintech") { add("t-period"); add("t-meta"); }
  for (let i = 0; i < 7; i += 1) add("t-row");
  return wrap;
}

let activeVariantKey = null;
const variantDrafts = new Map();
function renderBankFields() {
  if (activeVariantKey) variantDrafts.set(activeVariantKey, Object.fromEntries(
    [...$("bank-fields").querySelectorAll('input')].map(input => [input.name, input.value])));
  const bank = selectedBank();
  activeVariantKey = `${bank.id}:${form.country.value}`;
  const saved = variantDrafts.get(activeVariantKey) || {};
  $("bank-fields").replaceChildren(...bank.variants[form.country.value].fields.map(spec => {
    const label = el('label', `${spec.label}${spec.required ? ' *' : ' (необязательно)'}`);
    const input = document.createElement('input');
    input.name = spec.key;
    input.maxLength = spec.max_length;
    input.required = spec.required;
    input.value = saved[spec.key] || '';
    label.append(input);
    return label;
  }));
}

function renderBank() {
  const bank = selectedBank();
  const previous = form.country.value;
  form.country.replaceChildren(...bank.supported_countries.map(code => new Option(`${COUNTRIES[code].name} (${code})`, code)));
  form.country.value = bank.supported_countries.includes(previous) ? previous : bank.default_country;
  if (form.iban.value && !form.iban.value.replace(/\s/g, '').toUpperCase().startsWith(form.country.value)) form.iban.value = '';
  renderBankFields();
  for (const option of form.currency.options) option.disabled = !bank.supported_currencies.includes(option.value);
  if (!bank.supported_currencies.includes(form.currency.value)) form.currency.value = bank.default_currency;
  $("native-samples").hidden = !bank.native;
  $("sample-editor").hidden = true;
  $("sample-select").replaceChildren(new Option("Выберите пример", ""));
  if (bank.native) loadSamples(bank.id);
  $("bank-desc").textContent = `${bank.name} — ${bank.layout_label}. ${bank.legal_entity}, BIC ${bank.bic}.`;
  $("template-preview").replaceChildren(bank.native
    ? el("p", "Выберите тестовый пример, чтобы посмотреть исходную вёрстку банка.", "muted")
    : templateThumb(bank));
  if (!form.currency.dataset.touched) form.currency.value = bank.default_currency;
  invalidate();
  if (typeof loadTransactionCatalog === 'function' && catalogMode) loadTransactionCatalog(true);
}
form.bank_id.forEach((radio) => radio.addEventListener("change", renderBank));
["currency", "country"].forEach((name) => form[name].addEventListener("change", () => { form[name].dataset.touched = "1"; }));
form.country.addEventListener("change", () => {
  if (form.iban.value && !form.iban.value.replace(/\s/g, '').toUpperCase().startsWith(form.country.value)) form.iban.value = '';
  if (!form.currency.dataset.touched) form.currency.value = COUNTRIES[form.country.value].currency;
  renderBankFields();
  $("sample-editor").hidden = true;
  $("sample-select").replaceChildren(new Option('Загрузка примеров…', ''));
  loadSamples(selectedBank().id);
  if (typeof loadTransactionCatalog === 'function' && catalogMode) loadTransactionCatalog(true);
  invalidate();
});

// ---------- IBAN ----------
$("gen-iban").addEventListener("click", async () => {
  const params = new URLSearchParams({ country: form.country.value, bank_id: form.bank_id.value });
  const response = await fetch(`/api/iban?${params}`);
  if (response.status === 401) return location.assign("/login");
  const body = await response.json();
  if (response.ok) { form.iban.value = body.pretty; invalidate(); } else showError(body.error);
});

// ---------- пресеты сценария ----------
document.querySelectorAll(".chip").forEach((chip) => chip.addEventListener("click", () => {
  form.scenario.value = chip.dataset.text;
  form.scenario.focus();
  invalidate();
}));

// Любая правка формы делает предыдущий предпросмотр неактуальным.
function invalidate() { currentStatementId = null; }
form.addEventListener("input", invalidate);

// ---------- предпросмотр ----------
function payload() {
  const data = Object.fromEntries(new FormData(form));
  data.use_ai = form.use_ai.checked && !form.use_ai.disabled;
  return data;
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = false;
}

function busy(button, label, on) {
  button.disabled = on;
  button.textContent = on ? label : button.dataset.label;
}
["preview-btn", "download-btn"].forEach((id) => { $(id).dataset.label = $(id).textContent; });

function show(st) {
  $("catalog-panel").hidden = true;
  const money = (v) => new Intl.NumberFormat("ru-RU", { style: "currency", currency: st.currency }).format(v);
  $("title").textContent = `${st.bank.name} · ${st.account_holder}`;
  $("sub").textContent = `${st.iban_pretty} · ${st.country_name} · ${day(st.date_from)} – ${day(st.date_to)} · ${st.count} операций`;
  const source = $("source");
  const viaAI = st.source.startsWith("openai");
  source.textContent = viaAI ? `OpenAI · ${st.source.split(":")[1]}` : "Локальный генератор";
  source.className = `badge ${viaAI ? "badge-on" : "badge-off"}`;
  $("download").href = `/api/statements/${st.id}.pdf`;
  $("json-download").href = `/api/statements/${st.id}/data?download=1`;
  const warnings = $("warnings");
  warnings.replaceChildren(...st.warnings.map((w) => el("li", w)));
  warnings.hidden = st.warnings.length === 0;
  $("summary").replaceChildren(...[["Начальный баланс", st.opening_balance], ["Поступления (Paid In)", st.paid_in],
    ["Списания (Withdrawn)", st.withdrawn], ["Конечный баланс", st.closing_balance]].map(([label, value]) => {
    const box = document.createElement("div");
    box.append(el("dt", label), el("dd", money(value)));
    return box;
  }));
  $("rows").replaceChildren(...st.transactions.map((t) => {
    const row = document.createElement("tr");
    const desc = el("td");
    desc.append(el("strong", t.merchant), el("small", t.description ? ` ${t.description}` : ""));
    row.append(el("td", day(t.date)), el("td", t.time, "mono"), desc, el("td", t.category),
      el("td", money(t.amount), Number(t.amount) > 0 ? "num plus" : "num"), el("td", money(t.balance), "num"));
    return row;
  }));
  $("native-result").hidden = true;
  $("empty").hidden = true;
  $("preview").hidden = false;
  currentStatementId = st.id;
}

async function preview() {
  if (!form.reportValidity()) return;
  $("error").hidden = true;
  busy($("preview-btn"), "Генерируем…", true);
  try {
    const response = await fetch("/api/preview", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()),
    });
    if (response.status === 401) return location.assign("/login");
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    show(body);
  } catch (error) {
    showError(error instanceof TypeError ? "Нет связи с сервером." : error.message);
  } finally {
    busy($("preview-btn"), "", false);
  }
}
$("preview-btn").addEventListener("click", preview);

// ---------- скачивание PDF ----------
async function download() {
  $("error").hidden = true;
  busy($("download-btn"), "Собираем PDF…", true);
  try {
    const data = payload();
    if (currentStatementId) data.statement_id = currentStatementId; // PDF совпадает с предпросмотром
    const response = await fetch("/generate", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
    });
    if (response.status === 401) return location.assign("/login");
    if (!response.ok) {
      const body = await response.json().catch(() => ({ error: `Ошибка ${response.status}` }));
      throw new Error(body.error);
    }
    const blob = await response.blob();
    const match = /filename="?([^";]+)"?/.exec(response.headers.get("Content-Disposition") || "");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = match ? match[1] : "statement.pdf";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    const id = response.headers.get("X-Statement-Id");
    if (id && !currentStatementId) {
      // Покажем в предпросмотре ровно то, что ушло в PDF.
      const st = await fetch(`/api/statements/${id}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
      if (st) show(st);
    }
  } catch (error) {
    showError(error instanceof TypeError ? "Нет связи с сервером." : error.message);
  } finally {
    busy($("download-btn"), "", false);
  }
}
form.addEventListener("submit", (event) => { event.preventDefault(); download(); });

// ---------- исходные тестовые примеры ----------
let sampleRequest = 0;
async function loadSamples(bankId) {
  const requestId = ++sampleRequest;
  const country = form.country.value;
  try {
    const response = await fetch(`/api/banks/${bankId}/samples?country=${encodeURIComponent(country)}`);
    if (response.status === 401) return location.assign('/login');
    const items = await response.json();
    if (!response.ok) throw new Error(items.error);
    if (requestId !== sampleRequest || selectedBank().id !== bankId || form.country.value !== country) return;
    $("sample-select").replaceChildren(new Option(`Выберите пример (${items.length})`, ""),
      ...items.map(item => {const option = new Option(`${item.kind.toUpperCase()} · ${item.name}`, item.id); option.dataset.kind = item.kind; return option;}));
  } catch (error) { showError(error.message); }
}
let pdfPreview = {url:'',page:1,pages:1};
let currentPdfSource = null;
function renderPDFPage() {
  const base = pdfPreview.url.replace(/\.pdf$/, '');
  $("native-frame").src = `${base}/pages/${pdfPreview.page}.png`;
  $("page-counter").textContent = `Страница ${pdfPreview.page} из ${pdfPreview.pages}`;
  $("page-prev").disabled = pdfPreview.page <= 1;
  $("page-next").disabled = pdfPreview.page >= pdfPreview.pages;
}
$("page-prev").addEventListener('click', () => {pdfPreview.page -= 1;renderPDFPage();});
$("page-next").addEventListener('click', () => {pdfPreview.page += 1;renderPDFPage();});
function showNativePDF(url, pages, allowJson = false) {
  $("catalog-panel").hidden = true;
  pdfPreview = {url,page:1,pages};
  const stored = /^\/api\/statements\/([^/]+)\.pdf$/.exec(url);
  const sample = /^\/api\/banks\/([^/]+)\/samples\/([^/]+)$/.exec(url);
  currentPdfSource = stored ? {statement_id:stored[1]} : {bank_id:sample[1],sample_id:sample[2]};
  $("empty").hidden = true;
  $("preview").hidden = true;
  $("native-result").hidden = false;
  renderPDFPage();
  $("native-download").href = url;
  $("native-json-download").hidden = !allowJson || !stored;
  if (allowJson && stored) $("native-json-download").href = `/api/statements/${stored[1]}/data?download=1`;
  $("native-result").scrollIntoView({block:"start"});
}
$("sample-select").addEventListener('change', async () => {
  const bankId = selectedBank().id;
  const option = $("sample-select").selectedOptions[0];
  $("sample-editor").hidden = true;
  if (!option.value) return;
  const url = `/api/banks/${bankId}/samples/${option.value}`;
  if (option.dataset.kind === 'pdf') {
    try {
      const response = await fetch(url + '?info=1');
      if (response.status === 401) return location.assign('/login');
      const meta = await response.json();
      if (!response.ok) throw new Error(meta.error);
      if (selectedBank().id === bankId && $("sample-select").value === option.value) showNativePDF(url,meta.pages);
    } catch (error) {showError(error.message);}
    return;
  }
  try {
    const response = await fetch(url);
    if (response.status === 401) return location.assign('/login');
    const raw = await response.json();
    if (!response.ok) throw new Error(raw.error);
    if (selectedBank().id !== bankId || $("sample-select").value !== option.value) return;
    $("sample-json").value = JSON.stringify(raw, null, 2);
    $("sample-editor").hidden = false;
    $("sample-editor").open = true;
  } catch (error) { showError(error.message); }
});
$("sample-generate").addEventListener('click', async () => {
  const button = $("sample-generate");
  button.disabled = true;
  $("error").hidden = true;
  try {
    const data = JSON.parse($("sample-json").value);
    const response = await fetch('/api/native/preview', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({bank_id:selectedBank().id,data})});
    if (response.status === 401) return location.assign('/login');
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    showNativePDF(result.pdf_url,result.pages,true);
  } catch (error) { showError(error instanceof SyntaxError ? 'Ошибка JSON: проверьте данные примера.' : error.message); }
  finally {button.disabled = false;}
});
renderBank();
