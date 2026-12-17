/* Edit native JSON; the original bank engine owns typography and financial output. */
let editor=null,draftData=null,editorBusy=false,editorDirty=false,editorPanel='details';
const fieldNames={account_holder:'Владелец счёта',recipient_name:'Получатель',customer:'Клиент',customer_address:'Адрес клиента',
 account_details:'Реквизиты счёта',account:'Счёт',metadata:'Реквизиты',account_info:'Реквизиты счёта',summary:'Итоги',
 statement_info:'Параметры выписки',document_requested_by:'Владелец',name:'Имя / название',address:'Адрес',address_lines:'Строки адреса',
 lines:'Строки адреса',iban:'IBAN',bic:'BIC',swift_bic:'SWIFT / BIC',sort_code:'Sort code',account_number:'Номер счёта',account_name:'Название счёта',
 opening_balance:'Начальный баланс',openingBalance:'Начальный баланс',balance_start:'Начальный баланс',sold_initial:'Начальный баланс',previous_balance:'Начальный баланс',
 balance:'Остаток',closing_balance:'Конечный баланс',closingBalance:'Конечный баланс',balance_end:'Конечный баланс',sold_final:'Конечный баланс',new_balance:'Конечный баланс',
 current_balance:'Конечный баланс',money_in:'Приход',money_out:'Расход',paid_in:'Приход',paid_out:'Расход',withdrawn:'Расход',
 credit:'Приход',debit:'Расход',amount_in:'Приход',amount_out:'Расход',incoming:'Приход',outgoing:'Расход',amount:'Сумма (+ приход / − расход)',
 creditTurnover:'Общий приход',debitTurnover:'Общий расход',total_money_in:'Общий приход',total_money_out:'Общий расход',
 date:'Дата',date_from:'Дата с',date_to:'Дата по',start_date:'Дата с',end_date:'Дата по',period:'Период',description:'Описание',
 details:'Назначение',details_lines:'Назначение',description_lines:'Описание',beneficiary_lines:'Получатель',
 counterparty:'Контрагент',party:'Контрагент',sender_receiver_name:'Отправитель / получатель',type:'Тип операции',
 reference:'Номер операции',payment_no:'Номер платежа',bank_ref:'Банковская ссылка',currency:'Валюта',symbol:'Символ валюты',code:'Код валюты',
 statement_date:'Дата выписки',generated_date:'Дата создания',generated_on:'Дата создания',company_name:'Название компании',
 account_holder_name:'Владелец',registry_code:'Регистрационный номер',doc_nr:'Номер документа',title:'Заголовок',bank:'Банк',
 numar_cont:'Номер счёта',titular_cont:'Владелец счёта',valuta:'Валюта',adresa_line1:'Адрес',adresa_line2:'Город',
 period_start:'Дата с',period_end:'Дата по',account_type:'Тип счёта',account_type_title:'Заголовок счёта'};
const computedKeys=new Set(['closing_balance','closingBalance','balance_end','sold_final','new_balance','current_balance',
 'money_in','money_out','paid_in','withdrawn','creditTurnover','debitTurnover','total_money_in','total_money_out',
 'total_creditari_sum','total_debitari_sum','total_creditari_count','total_debitari_count']);
function editorError(message){$('editor-error').textContent=message;$('editor-error').hidden=!message;}
async function editorFetch(url,options={}){
 const response=await fetch(url,options);
 if(response.status===401){location.assign('/login');throw new Error('Войдите снова.');}
 const body=await response.json();if(!response.ok)throw new Error(body.error||'Не удалось открыть документ.');return body;
}
function editorControls(){
 $('editor-status').textContent=editorBusy?'Пересчитываем и собираем PDF…':editorDirty?'Есть несохранённые изменения':'Все изменения применены';
 $('editor-status').classList.toggle('is-dirty',editorDirty);
 $('editor-apply').disabled=editorBusy||!editorDirty;$('editor-reset').disabled=editorBusy||!editorDirty;
 $('editor-undo').disabled=editorBusy||editorDirty||!editor?.can_undo;
 $('editor-prev').disabled=editorBusy||editorDirty||!editor||editor.page<=1;
 $('editor-next').disabled=editorBusy||editorDirty||!editor||editor.page>=editor.pages;
 $('editor-close').disabled=editorBusy||editorDirty;
 for(const id of ['editor-download','editor-json-download']){
  $(id).classList.toggle('is-disabled',editorBusy||editorDirty);$(id).setAttribute('aria-disabled',String(editorBusy||editorDirty));
 }
 document.querySelectorAll('#document-editor input, #document-editor textarea').forEach(input=>{input.disabled=editorBusy||input.dataset.computed==='1';});
}
function dirty(){editorDirty=JSON.stringify(draftData)!==JSON.stringify(editor.data);editorError('');editorControls();}
function setPath(path,value){let item=draftData;for(const key of path.slice(0,-1))item=item[key];item[path.at(-1)]=value;dirty();}
function fields(value,path,container){
 for(const [key,item] of Object.entries(value)){
  if(key.startsWith('_'))continue;
  if(path.length===0&&key==='transactions')continue;
  const current=[...path,key];const label=fieldNames[key]||key;
  if(item&&typeof item==='object'&&!Array.isArray(item)){
   const group=el('details',undefined,'data-group');group.open=path.length<1;group.append(el('summary',label));fields(item,current,group);container.append(group);continue;
  }
  if(Array.isArray(item)&&item.some(x=>x&&typeof x==='object')){
   const group=el('details',undefined,'data-group');group.append(el('summary',label));
   item.forEach((entry,index)=>{const sub=el('div',undefined,'data-nested');fields(entry,[...current,index],sub);group.append(sub);});container.append(group);continue;
  }
  const wrap=el('label',label,'data-field');
  const isRows=current[0]==='transactions';const computed=(isRows?key==='balance':computedKeys.has(key));
  const input=document.createElement(Array.isArray(item)||String(item??'').length>65?'textarea':'input');
  if(typeof item==='boolean'){input.type='checkbox';input.checked=item;wrap.classList.add('data-check');input.addEventListener('change',()=>setPath(current,input.checked));}
  else{
   input.value=Array.isArray(item)?item.join('\n'):item??'';
   if(input.tagName==='TEXTAREA')input.rows=2;
   input.addEventListener('input',()=>setPath(current,Array.isArray(item)?input.value.split('\n'):input.value));
  }
  input.setAttribute('aria-label',`${label} (${current.join('.')})`);
  if(computed){input.dataset.computed='1';input.disabled=true;wrap.append(el('small','Рассчитывается автоматически'));}
  wrap.append(input);container.append(wrap);
 }
}
function renderTransactions(){
 const host=$('editor-transactions');host.replaceChildren();
 const add=el('button','Добавить операцию','secondary');add.type='button';
 add.addEventListener('click',()=>{
  const last=draftData.transactions.at(-1)||editor.data.transactions[0]||{date:'',description:'',amount:'0.00'};
  const row=structuredClone(last);
  for(const key of ['amount','money_in','money_out','paid_in','paid_out','withdrawn','credit','debit','amount_in','amount_out','incoming','outgoing'])if(key in row)row[key]='0.00';
  for(const key of ['description','details','counterparty','party','sender_receiver_name'])if(typeof row[key]==='string')row[key]='';
  row.is_brought_forward=false;draftData.transactions.push(row);dirty();renderTransactions();host.lastElementChild.open=true;
 });host.append(add);
 draftData.transactions.forEach((tx,index)=>{
  const group=el('details',undefined,'data-transaction');
  const who=tx.description||tx.party||tx.counterparty||tx.sender_receiver_name||tx.beneficiary_lines?.[0]||'Операция';
  group.append(el('summary',`${index+1}. ${tx.date||'Без даты'} · ${Array.isArray(who)?who.join(' '):who}`));
  const body=el('div');fields(tx,['transactions',index],body);group.append(body);
  const actions=el('div',undefined,'data-row-actions');
  for(const [title,action]of [['Дублировать',()=>draftData.transactions.splice(index+1,0,structuredClone(tx))],['Удалить',()=>draftData.transactions.splice(index,1)]]){
   const button=el('button',title,'secondary');button.type='button';button.addEventListener('click',()=>{action();dirty();renderTransactions();});actions.append(button);
  }
  group.append(actions);host.append(group);
 });
}
function selectPanel(panel){
 if(editorPanel==='json'){
  try{draftData=JSON.parse($('editor-raw-json').value);if(!Array.isArray(draftData.transactions))throw new Error();dirty();}
  catch{editorError('Проверьте JSON: нужен объект со списком transactions.');return;}
 }
 editorPanel=panel;
 document.querySelectorAll('.data-tabs [role=tab]').forEach(button=>button.setAttribute('aria-selected',String(button.dataset.panel===panel)));
 $('editor-lines').hidden=panel!=='details';$('editor-transactions').hidden=panel!=='transactions';$('editor-raw-json').hidden=panel!=='json';
 if(panel==='details'){ $('editor-lines').replaceChildren();fields(draftData,[],$('editor-lines')); }
 if(panel==='transactions')renderTransactions();
 if(panel==='json')$('editor-raw-json').value=JSON.stringify(draftData,null,2);
 editorControls();
}
function renderEditor(data){
 editor=data;draftData=structuredClone(data.data);editorDirty=false;
 $('editor-bank').textContent=data.bank_name;
 $('editor-page-counter').textContent=`Страница ${data.page} из ${data.pages}`;
 $('editor-download').href=data.pdf_url;$('editor-json-download').href=`/api/statements/${data.id}/data?download=1`;
 $('editor-page-image').src=`/api/statements/${data.id}/pages/${data.page}.png?revision=${data.revision}`;
 $('editor-paper').style.aspectRatio=`${data.width} / ${data.height}`;
 $('editor-summary').replaceChildren(...[['Начальный',data.summary.opening_balance],['Приход',data.summary.paid_in],['Расход',data.summary.withdrawn],['Конечный',data.summary.closing_balance]].map(([label,value])=>{
  const box=el('div');box.append(el('small',label),el('strong',value));return box;
 }));
 const panel=editorPanel;editorPanel='details';selectPanel(panel);editorError('');editorControls();
}
async function openDocumentEditor(source){
 if(!source||editorBusy)return;editorBusy=true;
 [ $('edit-generated'),$('edit-native') ].forEach(b=>b.disabled=true);
 try{
  const data=await editorFetch('/api/data-editor',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(source)});
  renderEditor(data);document.querySelector('main.layout').hidden=true;$('document-editor').hidden=false;$('document-editor').scrollIntoView({block:'start'});
 }catch(error){showError(error.message);$('error').scrollIntoView({block:'center'});}
 finally{editorBusy=false;[ $('edit-generated'),$('edit-native') ].forEach(b=>b.disabled=false);if(editor)editorControls();}
}
async function loadEditorPage(page){
 if(editorBusy||editorDirty||!editor)return;editorBusy=true;editorControls();
 try{renderEditor(await editorFetch(`/api/data-editor/${editor.id}?page=${page}`));}catch(error){editorError(error.message);}
 finally{editorBusy=false;editorControls();}
}
async function applyEditor(undo=false){
 if(editorBusy||!editor||(!undo&&!editorDirty))return;
 if(editorPanel==='json'&&!undo){try{draftData=JSON.parse($('editor-raw-json').value);}catch{editorError('Проверьте синтаксис JSON.');return;}}
 editorBusy=true;editorControls();
 try{renderEditor(await editorFetch(`/api/data-editor/${editor.id}/apply`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:editor.revision,data:draftData,undo})}));}
 catch(error){editorError(error.message);}finally{editorBusy=false;editorControls();}
}
$('edit-generated').addEventListener('click',()=>openDocumentEditor(currentStatementId?{statement_id:currentStatementId}:null));
$('edit-native').addEventListener('click',()=>openDocumentEditor(currentPdfSource));
document.querySelectorAll('.data-tabs [role=tab]').forEach(button=>button.addEventListener('click',()=>selectPanel(button.dataset.panel)));
$('editor-raw-json').addEventListener('input',()=>{editorDirty=true;editorError('');editorControls();});
$('editor-apply').addEventListener('click',()=>applyEditor());$('editor-undo').addEventListener('click',()=>applyEditor(true));
$('editor-reset').addEventListener('click',()=>renderEditor(editor));
$('editor-prev').addEventListener('click',()=>loadEditorPage(editor.page-1));$('editor-next').addEventListener('click',()=>loadEditorPage(editor.page+1));
for(const id of ['editor-download','editor-json-download'])$(id).addEventListener('click',event=>{if(editorBusy||editorDirty)event.preventDefault();});
$('editor-close').addEventListener('click',()=>{
 if(editorBusy||editorDirty)return;$('document-editor').hidden=true;document.querySelector('main.layout').hidden=false;
 showNativePDF(editor.pdf_url,editor.pages,true);currentStatementId=editor.id;
});
window.addEventListener('beforeunload',event=>{if(editorDirty){event.preventDefault();event.returnValue='';}});
