/* ── F VOHRA & CO. — Bank Statement Processor ─────────────────────────────── */

const views = {
  upload:     document.getElementById('view-upload'),
  processing: document.getElementById('view-processing'),
  result:     document.getElementById('view-result'),
  error:      document.getElementById('view-error'),
};

function showView(name) {
  Object.entries(views).forEach(([k, el]) => {
    el.classList.toggle('active', k === name);
    el.classList.toggle('hidden', k !== name);
  });
}

/* ── File handling ──────────────────────────────────────────────────────── */

const dropZone    = document.getElementById('drop-zone');
const fileInput   = document.getElementById('file-input');
const filePreview = document.getElementById('file-preview');
const fileNameEl  = document.getElementById('file-name');
const fileSizeEl  = document.getElementById('file-size');
const btnClear    = document.getElementById('btn-clear');
const btnSubmit   = document.getElementById('btn-submit');
const errorUpload = document.getElementById('error-upload');

const ALLOWED = ['.pdf', '.xlsx', '.xls', '.xlsm'];
const MAX_BYTES = 20 * 1024 * 1024;

function formatBytes(bytes) {
  if (bytes < 1024)       return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function getExt(name) {
  return name.slice(name.lastIndexOf('.')).toLowerCase();
}

function setFile(file) {
  clearError();
  const ext = getExt(file.name);

  if (!ALLOWED.includes(ext)) {
    showError(`"${file.name}" is not supported. Please upload a PDF or Excel file.`);
    return;
  }
  if (file.size > MAX_BYTES) {
    showError(`File is too large (${formatBytes(file.size)}). Maximum allowed size is 20 MB.`);
    return;
  }

  fileNameEl.textContent = file.name;
  fileSizeEl.textContent = formatBytes(file.size);
  filePreview.classList.remove('hidden');
  dropZone.classList.add('has-file');
  btnSubmit.disabled = false;
}

function clearFile() {
  fileInput.value = '';
  filePreview.classList.add('hidden');
  dropZone.classList.remove('has-file');
  btnSubmit.disabled = true;
  clearError();
}

function showError(msg) {
  errorUpload.textContent = msg;
  errorUpload.classList.remove('hidden');
}

function clearError() {
  errorUpload.classList.add('hidden');
  errorUpload.textContent = '';
}

/* ── Drag & Drop ────────────────────────────────────────────────────────── */

['dragenter', 'dragover'].forEach(ev =>
  dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.add('drag-over'); })
);
['dragleave', 'drop'].forEach(ev =>
  dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.remove('drag-over'); })
);
dropZone.addEventListener('drop', e => {
  const file = e.dataTransfer?.files?.[0];
  if (file) { setFile(file); }
});

fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) setFile(fileInput.files[0]);
});

dropZone.addEventListener('keydown', e => {
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
});

btnClear.addEventListener('click', clearFile);

/* ── Processing steps animation ────────────────────────────────────────── */

const ps = {
  parse: document.getElementById('ps-parse'),
  ai:    document.getElementById('ps-ai'),
  excel: document.getElementById('ps-excel'),
};
const statusEl = document.getElementById('processing-status');

function setStep(step) {
  const order = ['parse', 'ai', 'excel'];
  const idx = order.indexOf(step);
  const messages = {
    parse: 'Extracting transactions from your file…',
    ai:    'Claude AI is categorising transactions…',
    excel: 'Generating formatted Excel summary…',
  };
  order.forEach((s, i) => {
    ps[s].className = 'proc-step' + (i < idx ? ' done' : i === idx ? ' active' : '');
  });
  statusEl.textContent = messages[step] || '';
}

/* Simulate step progression during server-side processing */
function animateSteps() {
  setStep('parse');
  const t1 = setTimeout(() => setStep('ai'),   2500);
  const t2 = setTimeout(() => setStep('excel'), 8000);
  return () => { clearTimeout(t1); clearTimeout(t2); };
}

/* ── Format currency ────────────────────────────────────────────────────── */

function formatINR(amount) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/* ── Form submission ────────────────────────────────────────────────────── */

document.getElementById('upload-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearError();

  const file = fileInput.files[0];
  if (!file) { showError('Please select a file before processing.'); return; }

  showView('processing');
  const cancelAnim = animateSteps();

  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await fetch('/process', { method: 'POST', body: formData });
    const data = await response.json();

    cancelAnim();

    if (!response.ok) {
      showView('error');
      document.getElementById('error-message').textContent =
        data.detail || 'An unexpected error occurred. Please try again.';
      return;
    }

    // Populate stats
    const s = data.stats;
    document.getElementById('stat-credit-total').textContent  = formatINR(s.credit_total);
    document.getElementById('stat-credit-count').textContent  = `${s.credit_count} transaction${s.credit_count !== 1 ? 's' : ''}`;
    document.getElementById('stat-debit-total').textContent   = formatINR(s.debit_total);
    document.getElementById('stat-debit-count').textContent   = `${s.debit_count} transaction${s.debit_count !== 1 ? 's' : ''}`;
    document.getElementById('stat-net-balance').textContent   = formatINR(s.net_balance);
    document.getElementById('stat-txn-count').textContent     = `${s.total_transactions} total`;

    // Set download link
    document.getElementById('btn-download').href = `/download/${encodeURIComponent(data.filename)}`;

    showView('result');

  } catch (err) {
    cancelAnim();
    showView('error');
    document.getElementById('error-message').textContent =
      'Could not reach the server. Please check your connection and try again.';
  }
});

/* ── Reset actions ──────────────────────────────────────────────────────── */

['btn-new', 'btn-retry'].forEach(id => {
  document.getElementById(id)?.addEventListener('click', () => {
    clearFile();
    showView('upload');
  });
});
