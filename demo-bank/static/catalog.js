/* Browse immutable source operations; selection follows the account/template country. */
let catalogRequest = 0;
let catalogOffset = 0;
let catalogTotal = 0;
let catalogItems = [];
let catalogContext = '';
let catalogSelected = new Map();
let catalogMode = true;
const catalogLimit = 50;
const catalogBadgeOriginal = {text:$('ai-badge').textContent,title:$('ai-badge').title,className:$('ai-badge').className};

function setCatalogMode(active) {
  catalogMode=active;
  const badge=$('ai-badge');
  badge.textContent=active ? 'Каталог отчётов · без AI' : catalogBadgeOriginal.text;
  badge.title=active ? 'Операции из локальных источников' : catalogBadgeOriginal.title;
  badge.className=active ? 'badge badge-off' : catalogBadgeOriginal.className;
  for (const id of ['period-fields','income-section','scenario-section','scenario-actions']) $(id).hidden=active;
  form.date_from.disabled=active;form.date_to.disabled=active;form.currency.disabled=active;
  $('source-mode').setAttribute('aria-pressed',String(active));
  $('scenario-mode').setAttribute('aria-pressed',String(!active));
  $('source-mode').classList.toggle('secondary',!active);
  $('scenario-mode').classList.toggle('secondary',active);
}

function catalogError(message) {
  $('catalog-error').textContent = message || '';
  $('catalog-error').hidden = !message;
}
async function catalogFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (response.status === 401) { location.assign('/login'); throw new Error('Войдите снова.'); }
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Не удалось прочитать каталог.');
  return body;
}
function catalogPost(url, data) {
  return catalogFetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
}
function catalogSelection() {
  $('catalog-selected').textContent = `Выбрано ${catalogSelected.size} из 200`;
  const unknown = $('catalog-unknown').checked;
  $('catalog-export').disabled = !catalogSelected.size || unknown;
  $('catalog-preview').disabled = !catalogSelected.size || unknown;
  $('catalog-confirm').hidden = !unknown;
  $('catalog-confirm').disabled = !catalogSelected.size;
  $('catalog-confirm').textContent = `Подтвердить страну ${form.country.value}`;
  const dates=[...catalogSelected.values()].map(item => item.date).filter(Boolean).sort();
  $('catalog-period').textContent=unknown ? 'Подтверждение относится ко всем операциям выбранных продавцов.' :
    dates.length ? `Исходный период: ${day(dates[0])} — ${day(dates[dates.length-1])}` : 'Даты и суммы будут взяты из выбранных отчётов.';
}
function showCatalog() {
  setCatalogMode(true);
  $('catalog-panel').hidden = false;
  $('empty').hidden = true;
  $('preview').hidden = true;
  $('native-result').hidden = true;
}
async function loadTransactionCatalog(reset = false) {
  showCatalog();
  const bank = selectedBank();
  const context = `${bank.id}:${form.country.value}`;
  if (reset) {
    catalogOffset = 0;
    catalogSelected.clear();
    if (context !== catalogContext) {
      $('catalog-unknown').checked = false;
      $('catalog-search').value = '';
      $('catalog-currency').value = '';
      $('catalog-audit').open = false;
    }
  }
  catalogContext = context;
  catalogSelection();
  $('catalog-currency').disabled = $('catalog-unknown').checked;
  catalogError('');
  $('catalog-context').textContent = `${bank.name} · ${COUNTRIES[form.country.value].name} (${form.country.value})`;
  $('catalog-status').textContent = 'Читаем операции…';
  const requestId = ++catalogRequest;
  const query = new URLSearchParams({bank_id:bank.id,country:form.country.value,limit:catalogLimit,offset:catalogOffset,
    search:$('catalog-search').value,currency:$('catalog-currency').value,
    unknown:$('catalog-unknown').checked ? '1' : '0',synthetic:$('catalog-synthetic').checked ? '1' : '0'});
  try {
    const body = await catalogFetch(`/api/catalog?${query}`);
    if (requestId !== catalogRequest || catalogContext !== context) return;
    catalogItems = body.items;
    catalogTotal = body.total;
    $('catalog-unknown-label').textContent = `Без подтверждённой страны (${body.unknown})`;
    $('catalog-status').textContent = `Найдено ${body.total} примеров`;
    $('catalog-rows').replaceChildren(...body.items.map(item => {
      const row = document.createElement('tr');
      const choice = document.createElement('input');
      choice.type = 'checkbox';choice.checked = catalogSelected.has(item.id);
      choice.setAttribute('aria-label',`Выбрать ${item.merchant} ${item.source_date || ''}`);
      choice.addEventListener('change',() => {
        if (choice.checked) {
          if (catalogSelected.size >= 200) { choice.checked=false;catalogError('За один раз можно выбрать 200 операций.');return; }
          catalogSelected.set(item.id,item);
        } else catalogSelected.delete(item.id);
        catalogSelection();
      });
      const cell = document.createElement('td');cell.append(choice);
      const operation = document.createElement('td');
      operation.append(el('strong',item.merchant));
      if (item.merchant_country) operation.append(el('small',`Страна продавца: ${item.merchant_country}`,'catalog-source'));
      operation.append(el('small',item.description,'catalog-description'));
      if (item.repeated_sources > 1) operation.append(el('small',`Совпадает в ${item.repeated_sources} источниках`,'catalog-source'));
      operation.append(el('small',`${item.synthetic ? 'Демо из репозитория · ' : ''}${item.source_name}`,'catalog-source'));
      const price = item.group_count ? `${item.group_count} операций` : new Intl.NumberFormat('ru-RU',{style:'currency',currency:item.currency}).format(Number(item.amount));
      if (item.group_count) operation.append(el('small',`${item.source_count} файлов · подтверждение для всей группы`,'catalog-source'));
      row.append(cell,el('td',item.date ? day(item.date) : item.source_date || 'Дата не распознана'),operation,
        el('td',item.category),el('td',price,'num'));
      return row;
    }));
    if (!body.items.length) {
      const row = document.createElement('tr');const cell = document.createElement('td');cell.colSpan=5;
      cell.textContent = $('catalog-unknown').checked ? 'Для этого банка нет операций, ожидающих подтверждения страны.' :
        'Нет операций по этим фильтрам. Просканируйте отчёты или включите демо из репозитория.';
      row.append(cell);$('catalog-rows').append(row);
    }
    $('catalog-page').textContent = body.total ? `${catalogOffset+1}–${Math.min(catalogOffset+catalogLimit,body.total)} из ${body.total}` : '0 операций';
    $('catalog-prev').disabled = catalogOffset === 0;
    $('catalog-next').disabled = catalogOffset+catalogLimit >= body.total;
  } catch (error) { if (requestId === catalogRequest) catalogError(error.message); }
}
$('catalog-open').addEventListener('click',() => loadTransactionCatalog());
$('source-mode').addEventListener('click',() => loadTransactionCatalog());
$('scenario-mode').addEventListener('click',() => {
  setCatalogMode(false);$('catalog-panel').hidden=true;$('native-result').hidden=true;$('preview').hidden=true;$('empty').hidden=false;
  invalidate();
});
$('catalog-prev').addEventListener('click',() => {catalogOffset=Math.max(0,catalogOffset-catalogLimit);loadTransactionCatalog();});
$('catalog-next').addEventListener('click',() => {catalogOffset+=catalogLimit;loadTransactionCatalog();});
for (const id of ['catalog-currency','catalog-unknown','catalog-synthetic']) $(id).addEventListener('change',() => loadTransactionCatalog(true));
let catalogSearchTimer;
$('catalog-search').addEventListener('input',() => {clearTimeout(catalogSearchTimer);catalogSearchTimer=setTimeout(() => loadTransactionCatalog(true),300);});
$('catalog-all').addEventListener('click',() => {
  const all = catalogItems.every(item => catalogSelected.has(item.id));
  for (const item of catalogItems) {
    if (all) catalogSelected.delete(item.id);
    else if (catalogSelected.size<200) catalogSelected.set(item.id,item);
  }
  loadTransactionCatalog();
});
$('catalog-rebuild').addEventListener('click',async () => {
  const button = $('catalog-rebuild');button.disabled=true;button.textContent='Сканируем отчёты…';catalogError('');
  try {
    const result = await catalogPost('/api/catalog/rebuild',{});
    await loadTransactionCatalog(true);
    $('catalog-status').textContent=`Проверено ${result.files} файлов · в каталоге ${result.operations} операций`;
    if ($('catalog-audit').open) loadCatalogSources();
  } catch (error) {catalogError(error.message);}
  finally {button.disabled=false;button.textContent='Сканировать отчёты';}
});
function selectionPayload() {
  const data={bank_id:selectedBank().id,country:form.country.value,ids:[...catalogSelected.keys()]};
  if ($('catalog-unknown').checked) data.merchants=[...catalogSelected.values()].map(item => item.merchant);
  return data;
}
$('catalog-confirm').addEventListener('click',async () => {
  try {await catalogPost('/api/catalog/country',selectionPayload());$('catalog-unknown').checked=false;await loadTransactionCatalog(true);}
  catch (error) {catalogError(error.message);}
});
$('catalog-export').addEventListener('click',async () => {
  try {
    const data = await catalogPost('/api/catalog/export',selectionPayload());
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    const link=document.createElement('a');link.href=url;link.download=`${selectedBank().id}-${form.country.value}-operations.json`;link.click();
    setTimeout(() => URL.revokeObjectURL(url),1000);
  } catch (error) {catalogError(error.message);}
});
$('catalog-preview').addEventListener('click',async () => {
  if (!form.reportValidity()) return;
  const button=$('catalog-preview');button.disabled=true;button.textContent='Собираем документ…';catalogError('');
  try {
    const result=await catalogPost('/api/catalog/preview',{...selectionPayload(),form:payload()});
    currentStatementId=null;
    showNativePDF(result.pdf_url,result.pages,true);
  } catch (error) {catalogError(error.message);}
  finally {button.textContent='Собрать тестовый документ';catalogSelection();}
});
async function loadCatalogSources() {
  try {
    const rows=await catalogFetch(`/api/catalog/sources?bank_id=${encodeURIComponent(selectedBank().id)}`);
    const labels={parsed:'Прочитан',duplicate:'Повтор файла',duplicate_data:'Повтор операций',paired_json:'Есть JSON-источник',review:'Нужна проверка',snapshot:'Сохранён в каталоге'};
    $('catalog-sources').replaceChildren(...rows.map(source => {
      const line=el('div',undefined,'catalog-audit-row');
      line.append(el('span',source.name),el('small',`${labels[source.status] || source.status} · ${source.included} из ${source.rows} операций`));
      return line;
    }));
    if (!rows.length) $('catalog-sources').textContent='Отчёты ещё не просканированы.';
  } catch (error) {catalogError(error.message);}
}
$('catalog-audit').addEventListener('toggle',() => {if ($('catalog-audit').open) loadCatalogSources();});
loadTransactionCatalog(true);
