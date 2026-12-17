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

// Reference links only. No transaction data is included in external URLs.
const companyReferences = {
  LV: ['Uzņēmumu reģistrs','https://info.ur.gov.lv/', 'SIA Rimi Latvia · 40003053029','https://www.rimi.lv/par-rimi/kontakti'],
  LT: ['Registrų centras','https://www.registrucentras.lt/jar/p_en/', 'Maxima LT, UAB · 123033512','https://www.maxima.lt/kontaktai-ir-rekvizitai'],
  EE: ['e-Äriregister','https://ariregister.rik.ee/eng', 'Rimi Eesti Food AS · 10263574','https://ariregister.rik.ee/eng/company/10263574'],
  GB: ['Companies House','https://find-and-update.company-information.service.gov.uk/', 'Tesco Stores Limited · 00519500','https://find-and-update.company-information.service.gov.uk/company/00519500'],
  RO: ['ONRC','https://myportal.onrc.ro/', 'Dante International S.A. · CUI 14399840','https://marketplace.emag.ro/infocenter/politica-de-confidentialitate/']
};
function showCompanyReference() {
  const [name, url, company, source] = companyReferences[$('company-country').value];
  $('company-register').textContent = name + ' ↗';
  $('company-register').href = url;
  $('company-source').textContent = company + ' ↗';
  $('company-source').href = source;
}
$('company-country').addEventListener('change', showCompanyReference);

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
function refreshPageSelection() {
  $('catalog-all').textContent = catalogItems.length && catalogItems.every(item => catalogSelected.has(item.id))
    ? 'Снять выбор со страницы' : 'Выбрать страницу';
}
function catalogSelection() {
  refreshPageSelection();
  $('catalog-selected').textContent = `Выбрано ${catalogSelected.size} из 200`;
  const unknown = $('catalog-unknown').checked;
  $('catalog-clear').hidden = !catalogSelected.size;
  $('catalog-selection-details').hidden = !catalogSelected.size;
  $('catalog-selection-list').replaceChildren(...Array.from(catalogSelected.values(), item => {
    const line=el('div', undefined, 'catalog-audit-row');
    const date = item.date ? day(item.date) : item.source_date || 'Без даты';
    const title = item.group_count ? item.merchant : date + ' · ' + item.merchant;
    const value = item.group_count ? `Операций в группе · ${item.group_count}` : item.amount + ' ' + item.currency;
    line.append(el('span', title), el('strong', value));
    return line;
  }));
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
  clearTimeout(catalogSearchTimer);
  showCatalog();
  const bank = selectedBank();
  const context = `${bank.id}:${form.country.value}`;
  if (context !== catalogContext) {
    $('company-country').value = form.country.value;
    showCompanyReference();
    reset = true;
  }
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
  catalogItems = [];
  $('catalog-rows').replaceChildren();
  $('catalog-all').disabled = $('catalog-next').disabled = $('catalog-prev').disabled = true;
  const requestId = ++catalogRequest;
  const query = new URLSearchParams({bank_id:bank.id,country:form.country.value,limit:catalogLimit,offset:catalogOffset,
    search:$('catalog-search').value,currency:$('catalog-currency').value,
    unknown:$('catalog-unknown').checked ? '1' : '0',synthetic:$('catalog-synthetic').checked ? '1' : '0'});
  try {
    const body = await catalogFetch(`/api/catalog?${query}`);
    if (requestId !== catalogRequest || catalogContext !== context) return;
    catalogItems = body.items;
    catalogTotal = body.total;
    $('catalog-all').disabled = !body.items.length;
    refreshPageSelection();
    $('catalog-unknown-label').textContent = `Без подтверждённой страны (${body.unknown})`;
    $('catalog-status').textContent = body.grouped ? `Продавцов найдено · ${body.total}` : `Операций найдено · ${body.total}`;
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
      if (item.description !== item.merchant) operation.append(el('small',item.description,'catalog-description'));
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
      cell.textContent = body.demo_only && !$('catalog-synthetic').checked
        ? 'Для этого банка и страны есть только демо. Включите показ демо или импортируйте приватный каталог.'
        : $('catalog-unknown').checked ? 'Для этого банка нет операций, ожидающих подтверждения страны.' :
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
  clearTimeout(catalogSearchTimer);
  setCatalogMode(false);$('catalog-panel').hidden=true;$('native-result').hidden=true;$('preview').hidden=true;$('empty').hidden=false;
  invalidate();
});
$('catalog-prev').addEventListener('click',() => {catalogOffset=Math.max(0,catalogOffset-catalogLimit);loadTransactionCatalog();});
$('catalog-next').addEventListener('click',() => {catalogOffset+=catalogLimit;loadTransactionCatalog();});
for (const id of ['catalog-currency','catalog-unknown','catalog-synthetic']) $(id).addEventListener('change',() => loadTransactionCatalog(true));
let catalogSearchTimer;
$('catalog-search').addEventListener('input',() => {clearTimeout(catalogSearchTimer);catalogSearchTimer=setTimeout(() => {catalogOffset=0;loadTransactionCatalog();},300);});
$('catalog-clear').addEventListener('click',() => {
  catalogSelected.clear();
  loadTransactionCatalog();
});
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
    $('catalog-status').textContent=`По фильтрам ${catalogTotal} · во всех банках с демо ${result.operations} записей`;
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
