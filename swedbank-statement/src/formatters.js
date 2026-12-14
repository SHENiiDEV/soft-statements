const escapeHtml = value => String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
/**
 * Formats a number with spaces as thousands separator and 2 decimal places.
 * Example: 18468.4 -> "18 468.40"
 * @param {number|string} value
 * @param {boolean} [useCommaForThousands=false]
 * @returns {string}
 */
function formatAmountNumber(value, useCommaForThousands = false, preserveSign = false) {
  if (value === null || value === undefined || value === '') return '';
  const num = typeof value === 'number' ? value : parseFloat(String(value).replace(/\s/g, '').replace(',', '.'));
  if (isNaN(num)) return String(value);

  const absVal = Math.abs(num).toFixed(2);
  const [intPart, decPart] = absVal.split('.');

  const sep = useCommaForThousands ? ',' : ' ';
  const formattedInt = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, sep);

  return `${preserveSign && num < 0 ? "-" : ""}${formattedInt}.${decPart}`;
}

/**
 * Pre-processes full statement JSON data before passing to Handlebars.
 * @param {Object} data
 * @returns {Object}
 */
function prepareStatementData(data) {
  const isLatvian = data.language === 'lv' || (!data.language && data.title && data.title.includes('Konta'));
  
  const defaultLabels = isLatvian ? {
    title: 'Konta pārskats',
    accountPrefix: 'Konts',
    periodPrefix: 'Periods',
    registerCodePrefix: 'Reģ. Nr.:',
    swiftPrefix: 'BIC/S.W.I.F.T.:',
    tableHeaderDate: 'Datums',
    tableHeaderParty: 'Saņēmējs / Maksātājs',
    tableHeaderDetails: 'Informācija saņēmējam',
    tableHeaderAmount: 'Summa',
    tableHeaderBalance: 'Atlikums',
    openingBalance: 'Sākuma atlikums',
    closingBalance: 'Beigu atlikums',
    debitTurnover: 'Debeta apgrozījums EUR',
    creditTurnover: 'Kredīta apgrozījums EUR',
    footerDocLine1: 'Dokuments ir izveidots Swedbank',
    footerDocLine2: 'Internetbankā:',
    pageLabel: 'Lapa',
    guaranteeFundNote: ''
  } : {
    title: 'Account statement',
    accountPrefix: 'Account',
    periodPrefix: 'Period',
    registerCodePrefix: 'Register code:',
    swiftPrefix: 'SWIFT/BIC:',
    tableHeaderDate: 'Date',
    tableHeaderParty: 'From / To',
    tableHeaderDetails: 'Details',
    tableHeaderAmount: 'Amount',
    tableHeaderBalance: 'Balance',
    openingBalance: 'opening balance',
    closingBalance: 'Closing balance',
    debitTurnover: 'Debit turnover EUR',
    creditTurnover: 'Credit turnover EUR',
    footerDocLine1: 'Document is generated from Swedbank',
    footerDocLine2: 'internet bank at:',
    pageLabel: 'Page',
    guaranteeFundNote: 'The funds on the accounts are guaranteed to the extent and with conditions stated in the Guarantee Fund Act and the information sheet.'
  };

  const labels = Object.assign({}, defaultLabels, data.labels || {});

  const customer = data.customer || {};
  const bank = data.bank || {};
  const summary = data.summary || {};
  const rawTransactions = Array.isArray(data.transactions) ? data.transactions : [];

  const transactions = rawTransactions.map((tx, idx) => {
    const rawAmount = typeof tx.amount === 'number'
      ? tx.amount
      : parseFloat(String(tx.amount || '0').replace(/\s/g, '').replace(',', '.'));

    const isNegative = rawAmount < 0;
    const isPositive = rawAmount > 0;

    const formattedAbs = formatAmountNumber(rawAmount);
    let formattedAmount = formattedAbs;
    if (isPositive) {
      formattedAmount = `+${formattedAbs}`;
    } else if (isNegative) {
      formattedAmount = `-${formattedAbs}`;
    } else {
      formattedAmount = '0.00';
    }

    const formattedBalance = tx.balance !== undefined && tx.balance !== null
      ? formatAmountNumber(tx.balance, false, true)
      : '';

    // Convert multi-line strings to <br> safely
    const partyHtml = tx.party ? escapeHtml(tx.party).trim().replace(/\r?\n/g, '<br>') : '';
    const detailsHtml = tx.details ? escapeHtml(tx.details).trim().replace(/\r?\n/g, '<br>') : '';

    return {
      index: tx.index !== undefined ? tx.index : idx + 1,
      date: tx.date || '',
      party: partyHtml,
      details: detailsHtml,
      amount: formattedAmount,
      balance: formattedBalance,
      isNegative,
      isPositive,
      amountClass: isNegative ? 'amount-negative' : (isPositive ? 'amount-positive' : '')
    };
  });

  const closingBalanceFormatted = summary.closingBalance !== undefined
    ? formatAmountNumber(summary.closingBalance, false, true)
    : (transactions.length > 0 ? transactions[transactions.length - 1].balance : '');

  const openingBalanceFormatted = summary.openingBalance !== undefined && summary.openingBalance !== null
    ? formatAmountNumber(summary.openingBalance, false, true)
    : '';

  const debitTurnoverFormatted = summary.debitTurnover !== undefined
    ? formatAmountNumber(summary.debitTurnover, false)
    : '';

  const creditTurnoverFormatted = summary.creditTurnover !== undefined
    ? formatAmountNumber(summary.creditTurnover, false)
    : '';

  const defaultBankAddress = isLatvian ? 'Balasta dambis 15, Rīga,\nLV-1048, Latvija' : 'Liivalaia 34, 15040 Tallinn, Estonia';
  const bankAddress = bank.address || defaultBankAddress;
  const bankAddressHtml = escapeHtml(bankAddress).replace(/\r?\n/g, '<br>');

  return {
    isLatvian,
    title: data.title || labels.title,
    labels,
    customer: {
      name: customer.name || '',
      personalCode: customer.personalCode || '',
      address: customer.address || '',
      account: customer.account || '',
      period: customer.period || data.period || ''
    },
    bank: {
      name: bank.name || (isLatvian ? 'AS Swedbank' : 'Swedbank AS'),
      address: bankAddress,
      addressHtml: bankAddressHtml,
      registerCode: bank.registerCode || (isLatvian ? '40003074764' : '10060701'),
      swiftBic: bank.swiftBic || (isLatvian ? 'HABALV22' : 'HABAEE2X'),
      swiftFirst: bank.swiftFirst !== undefined ? bank.swiftFirst : isLatvian
    },
    meta: {
      generatedAt: (data.meta && data.meta.generatedAt) || '24.09.2026 17:11:44',
      currency: data.currency || 'EUR'
    },
    summary: {
      openingBalanceDate: summary.openingBalanceDate || (customer.period ? customer.period.split('-')[0].trim() : '01.01.2026'),
      openingBalanceFormatted,
      closingBalanceDate: summary.closingBalanceDate || (customer.period ? customer.period.split('-')[1].trim() : '24.09.2026'),
      closingBalance: closingBalanceFormatted,
      debitTurnover: debitTurnoverFormatted,
      creditTurnover: creditTurnoverFormatted,
      guaranteeFundNote: summary.guaranteeFundNote !== undefined ? summary.guaranteeFundNote : labels.guaranteeFundNote
    },
    transactions
  };
}

module.exports = {
  formatAmountNumber,
  prepareStatementData
};
