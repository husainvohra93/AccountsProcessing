/* ── F VOHRA & CO. — Bank Statement Processor ─────────────────────────────── */

/* ══════════════════════════════════════════════════════════════════════════════
   VIEW MANAGEMENT
══════════════════════════════════════════════════════════════════════════════ */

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

/* ══════════════════════════════════════════════════════════════════════════════
   CLIENT DROPDOWN (upload form)
══════════════════════════════════════════════════════════════════════════════ */

const clientSelect     = document.getElementById('client-select');
const btnAddClient     = document.getElementById('btn-add-client');
const newClientRow     = document.getElementById('new-client-row');
const newClientName    = document.getElementById('new-client-name');
const btnSaveClient    = document.getElementById('btn-save-client');
const btnCancelClient  = document.getElementById('btn-cancel-client');
const clientError      = document.getElementById('client-error');

async function loadClients(selectEl, preserveSlug = '') {
  try {
    const res  = await fetch('/clients');
    const list = await res.json();
    const prev = preserveSlug || selectEl.value;

    // keep the placeholder option
    while (selectEl.options.length > 1) selectEl.remove(1);

    list.forEach(c => {
      const opt = new Option(`${c.client_name} (${c.mapping_count} rule${c.mapping_count !== 1 ? 's' : ''})`, c.slug);
      selectEl.add(opt);
    });

    if (prev) selectEl.value = prev;
  } catch (_) {}
}

loadClients(clientSelect);

btnAddClient.addEventListener('click', () => {
  newClientRow.classList.remove('hidden');
  newClientName.focus();
});

btnCancelClient.addEventListener('click', () => {
  newClientRow.classList.add('hidden');
  newClientName.value = '';
  clientError.classList.add('hidden');
});

btnSaveClient.addEventListener('click', () => saveNewClient(
  newClientName, clientError, newClientRow,
  (slug) => { loadClients(clientSelect, slug); loadClients(modalClientSelect, slug); }
));

newClientName.addEventListener('keydown', e => {
  if (e.key === 'Enter') btnSaveClient.click();
  if (e.key === 'Escape') btnCancelClient.click();
});

async function saveNewClient(inputEl, errorEl, rowEl, onSuccess) {
  const name = inputEl.value.trim();
  if (!name) { showFieldError(errorEl, 'Please enter a client name.'); return; }

  errorEl.classList.add('hidden');
  try {
    const res  = await fetch('/clients', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ client_name: name }),
    });
    const data = await res.json();
    if (!res.ok) { showFieldError(errorEl, data.detail || 'Could not create client.'); return; }

    rowEl.classList.add('hidden');
    inputEl.value = '';
    onSuccess(data.slug);
  } catch (_) {
    showFieldError(errorEl, 'Network error — please try again.');
  }
}

function showFieldError(el, msg) {
  el.textContent = msg;
  el.classList.remove('hidden');
}

/* ══════════════════════════════════════════════════════════════════════════════
   FILE HANDLING
══════════════════════════════════════════════════════════════════════════════ */

const dropZone    = document.getElementById('drop-zone');
const fileInput   = document.getElementById('file-input');
const filePreview = document.getElementById('file-preview');
const fileNameEl  = document.getElementById('file-name');
const fileSizeEl  = document.getElementById('file-size');
const btnClear    = document.getElementById('btn-clear');
const btnSubmit   = document.getElementById('btn-submit');
const errorUpload = document.getElementById('error-upload');

const ALLOWED  = ['.pdf', '.xlsx', '.xls', '.xlsm'];
const MAX_BYTES = 20 * 1024 * 1024;

function formatBytes(bytes) {
  if (bytes < 1024)         return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function getExt(name) { return name.slice(name.lastIndexOf('.')).toLowerCase(); }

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

['dragenter', 'dragover'].forEach(ev =>
  dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.add('drag-over'); })
);
['dragleave', 'drop'].forEach(ev =>
  dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.remove('drag-over'); })
);
dropZone.addEventListener('drop', e => { if (e.dataTransfer?.files?.[0]) setFile(e.dataTransfer.files[0]); });
fileInput.addEventListener('change', () => { if (fileInput.files[0]) setFile(fileInput.files[0]); });
dropZone.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); } });
btnClear.addEventListener('click', clearFile);

/* ══════════════════════════════════════════════════════════════════════════════
   PROCESSING STEPS ANIMATION
══════════════════════════════════════════════════════════════════════════════ */

const ps = {
  parse: document.getElementById('ps-parse'),
  cat:   document.getElementById('ps-cat'),
  excel: document.getElementById('ps-excel'),
};
const statusEl = document.getElementById('processing-status');

function setStep(step) {
  const order = ['parse', 'cat', 'excel'];
  const idx   = order.indexOf(step);
  const messages = {
    parse: 'Extracting transactions from your file…',
    cat:   'Applying categorisation rules…',
    excel: 'Generating formatted Excel summary…',
  };
  order.forEach((s, i) => {
    ps[s].className = 'proc-step' + (i < idx ? ' done' : i === idx ? ' active' : '');
  });
  statusEl.textContent = messages[step] || '';
}

function animateSteps() {
  setStep('parse');
  const t1 = setTimeout(() => setStep('cat'),   1500);
  const t2 = setTimeout(() => setStep('excel'),  4000);
  return () => { clearTimeout(t1); clearTimeout(t2); };
}

/* ══════════════════════════════════════════════════════════════════════════════
   CURRENCY FORMATTING
══════════════════════════════════════════════════════════════════════════════ */

function formatINR(amount) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: 'INR',
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).format(amount);
}

/* ══════════════════════════════════════════════════════════════════════════════
   FORM SUBMISSION
══════════════════════════════════════════════════════════════════════════════ */

document.getElementById('upload-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearError();

  const file = fileInput.files[0];
  if (!file) { showError('Please select a file before processing.'); return; }

  showView('processing');
  const cancelAnim = animateSteps();

  const formData = new FormData();
  formData.append('file', file);
  formData.append('client_slug', clientSelect.value);

  try {
    const response = await fetch('/process', { method: 'POST', body: formData });
    const data     = await response.json();
    cancelAnim();

    if (!response.ok) {
      showView('error');
      document.getElementById('error-message').textContent =
        data.detail || 'An unexpected error occurred. Please try again.';
      return;
    }

    const s = data.stats;
    document.getElementById('stat-credit-total').textContent  = formatINR(s.credit_total);
    document.getElementById('stat-credit-count').textContent  = `${s.credit_count} transaction${s.credit_count !== 1 ? 's' : ''}`;
    document.getElementById('stat-debit-total').textContent   = formatINR(s.debit_total);
    document.getElementById('stat-debit-count').textContent   = `${s.debit_count} transaction${s.debit_count !== 1 ? 's' : ''}`;
    document.getElementById('stat-net-balance').textContent   = formatINR(s.net_balance);
    document.getElementById('stat-txn-count').textContent     = `${s.total_transactions} total`;
    document.getElementById('btn-download').href = `/download/${encodeURIComponent(data.filename)}`;

    showView('result');
  } catch (_) {
    cancelAnim();
    showView('error');
    document.getElementById('error-message').textContent =
      'Could not reach the server. Please check your connection and try again.';
  }
});

['btn-new', 'btn-retry'].forEach(id => {
  document.getElementById(id)?.addEventListener('click', () => { clearFile(); showView('upload'); });
});

/* ══════════════════════════════════════════════════════════════════════════════
   MANAGE RULES MODAL
══════════════════════════════════════════════════════════════════════════════ */

const rulesModal        = document.getElementById('rules-modal');
const modalClientSelect = document.getElementById('modal-client-select');
const rulesTabBar       = document.getElementById('rules-tab-bar');
const rulesPanel        = document.getElementById('rules-panel');
const rulesTbody        = document.getElementById('rules-tbody');
const rulesTable       = document.getElementById('rules-table');
const rulesEmpty       = document.getElementById('rules-empty');
const ruleCountBadge   = document.getElementById('rule-count-badge');
const ruleError        = document.getElementById('rule-error');

const modalNewClientRow    = document.getElementById('modal-new-client-row');
const modalNewClientName   = document.getElementById('modal-new-client-name');
const modalBtnSaveClient   = document.getElementById('modal-btn-save-client');
const modalBtnCancelClient = document.getElementById('modal-btn-cancel-client');
const modalBtnAddClient    = document.getElementById('modal-btn-add-client');
const modalClientError     = document.getElementById('modal-client-error');

let activeSlug = '';

// Open / close
document.getElementById('btn-open-rules').addEventListener('click', () => {
  loadClients(modalClientSelect);
  rulesModal.classList.remove('hidden');
  document.body.style.overflow = 'hidden';
});

function closeRulesModal() {
  rulesModal.classList.add('hidden');
  document.body.style.overflow = '';
}

document.getElementById('btn-close-rules').addEventListener('click', closeRulesModal);
rulesModal.addEventListener('click', e => { if (e.target === rulesModal) closeRulesModal(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !rulesModal.classList.contains('hidden')) closeRulesModal(); });

// Client selection inside modal
modalClientSelect.addEventListener('change', () => {
  activeSlug = modalClientSelect.value;
  if (activeSlug) {
    rulesTabBar.classList.remove('hidden');
    rulesPanel.classList.remove('hidden');
    loadRules(activeSlug);
    loadComments(activeSlug);
  } else {
    rulesTabBar.classList.add('hidden');
    rulesPanel.classList.add('hidden');
  }
});

// New client inside modal
modalBtnAddClient.addEventListener('click', () => {
  modalNewClientRow.classList.remove('hidden');
  modalNewClientName.focus();
});
modalBtnCancelClient.addEventListener('click', () => {
  modalNewClientRow.classList.add('hidden');
  modalNewClientName.value = '';
  modalClientError.classList.add('hidden');
});
modalBtnSaveClient.addEventListener('click', () => saveNewClient(
  modalNewClientName, modalClientError, modalNewClientRow,
  (slug) => {
    loadClients(modalClientSelect, slug);
    loadClients(clientSelect, slug);
    activeSlug = slug;
    modalClientSelect.value = slug;
    rulesTabBar.classList.remove('hidden');
    rulesPanel.classList.remove('hidden');
    loadRules(slug);
    loadComments(slug);
  }
));
modalNewClientName.addEventListener('keydown', e => {
  if (e.key === 'Enter') modalBtnSaveClient.click();
  if (e.key === 'Escape') modalBtnCancelClient.click();
});

/* ── Load rules table ────────────────────────────────────────────────────── */

async function loadRules(slug) {
  rulesTbody.innerHTML = '';
  try {
    const res   = await fetch(`/clients/${slug}/rules`);
    const rules = await res.json();

    ruleCountBadge.textContent = rules.length;

    if (rules.length === 0) {
      rulesEmpty.classList.remove('hidden');
      rulesTable.classList.add('hidden');
    } else {
      rulesEmpty.classList.add('hidden');
      rulesTable.classList.remove('hidden');
      rules.forEach(r => rulesTbody.appendChild(buildRuleRow(r)));
    }
  } catch (_) {
    rulesEmpty.classList.remove('hidden');
    rulesTable.classList.add('hidden');
  }
}

function buildRuleRow(rule) {
  const tr = document.createElement('tr');
  tr.dataset.id = rule.id;
  tr.innerHTML = `
    <td class="rule-keyword-cell"><span class="rule-keyword-tag">${escHtml(rule.keyword)}</span></td>
    <td><span class="rule-type-badge rule-type-${rule.type}">${rule.type}</span></td>
    <td class="rule-cat-cell">${escHtml(rule.category)}</td>
    <td class="rule-actions">
      <button class="btn-row-action btn-edit-rule" title="Edit">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
          <path d="M9.5 2.5l2 2L4 12H2v-2L9.5 2.5z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" fill="none"/>
        </svg>
      </button>
      <button class="btn-row-action btn-delete-rule" title="Delete">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
          <path d="M2 3.5h10M5 3.5V2h4v1.5M5.5 6v4M8.5 6v4M3 3.5l.7 8h6.6l.7-8" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
    </td>`;

  tr.querySelector('.btn-edit-rule').addEventListener('click',   () => openEditModal(rule));
  tr.querySelector('.btn-delete-rule').addEventListener('click', () => deleteRule(rule.id, tr));
  return tr;
}

function escHtml(str) {
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* ── Add rule ────────────────────────────────────────────────────────────── */

document.getElementById('btn-add-rule').addEventListener('click', async () => {
  ruleError.classList.add('hidden');
  const keyword  = document.getElementById('rule-keyword').value.trim();
  const type     = document.getElementById('rule-type').value;
  const category = document.getElementById('rule-category').value;

  if (!keyword) { showFieldError(ruleError, 'Please enter a keyword or phrase.'); return; }
  if (!activeSlug) return;

  try {
    const res  = await fetch(`/clients/${activeSlug}/rules`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ keyword, category, type }),
    });
    const data = await res.json();
    if (!res.ok) { showFieldError(ruleError, data.detail || 'Could not add rule.'); return; }

    document.getElementById('rule-keyword').value = '';
    loadRules(activeSlug);
    loadClients(clientSelect);
    loadClients(modalClientSelect, activeSlug);
  } catch (_) {
    showFieldError(ruleError, 'Network error — please try again.');
  }
});

/* ── Delete rule ─────────────────────────────────────────────────────────── */

async function deleteRule(ruleId, rowEl) {
  if (!confirm('Delete this rule?')) return;
  try {
    await fetch(`/clients/${activeSlug}/rules/${ruleId}`, { method: 'DELETE' });
    rowEl.remove();
    const remaining = rulesTbody.querySelectorAll('tr').length;
    ruleCountBadge.textContent = remaining;
    if (remaining === 0) {
      rulesEmpty.classList.remove('hidden');
      rulesTable.classList.add('hidden');
    }
    loadClients(clientSelect);
    loadClients(modalClientSelect, activeSlug);
  } catch (_) {}
}

/* ══════════════════════════════════════════════════════════════════════════════
   EDIT RULE MODAL
══════════════════════════════════════════════════════════════════════════════ */

const editModal      = document.getElementById('edit-modal');
const editRuleId     = document.getElementById('edit-rule-id');
const editKeyword    = document.getElementById('edit-keyword');
const editType       = document.getElementById('edit-type');
const editCategory   = document.getElementById('edit-category');
const editRuleError  = document.getElementById('edit-rule-error');

function openEditModal(rule) {
  editRuleId.value    = rule.id;
  editKeyword.value   = rule.keyword;
  editType.value      = rule.type;
  editCategory.value  = rule.category;
  editRuleError.classList.add('hidden');
  editModal.classList.remove('hidden');
}

function closeEditModal() { editModal.classList.add('hidden'); }

document.getElementById('btn-close-edit').addEventListener('click',  closeEditModal);
document.getElementById('btn-cancel-edit').addEventListener('click', closeEditModal);
editModal.addEventListener('click', e => { if (e.target === editModal) closeEditModal(); });

document.getElementById('btn-save-edit').addEventListener('click', async () => {
  editRuleError.classList.add('hidden');
  const keyword  = editKeyword.value.trim();
  if (!keyword) { showFieldError(editRuleError, 'Keyword cannot be empty.'); return; }

  try {
    const res  = await fetch(`/clients/${activeSlug}/rules/${editRuleId.value}`, {
      method:  'PUT',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({
        keyword,
        category: editCategory.value,
        type:     editType.value,
      }),
    });
    const data = await res.json();
    if (!res.ok) { showFieldError(editRuleError, data.detail || 'Could not update rule.'); return; }

    closeEditModal();
    loadRules(activeSlug);
  } catch (_) {
    showFieldError(editRuleError, 'Network error — please try again.');
  }
});

/* ══════════════════════════════════════════════════════════════════════════════
   RULES MODAL — TAB SWITCHING
══════════════════════════════════════════════════════════════════════════════ */

document.querySelectorAll('.rules-tab').forEach(tabBtn => {
  tabBtn.addEventListener('click', () => {
    document.querySelectorAll('.rules-tab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
    tabBtn.classList.add('active');
    document.getElementById('tab-' + tabBtn.dataset.tab).classList.add('active');
  });
});

/* ══════════════════════════════════════════════════════════════════════════════
   KEYWORD COMMENTS
══════════════════════════════════════════════════════════════════════════════ */

const commentsTbody     = document.getElementById('comments-tbody');
const commentsTable     = document.getElementById('comments-table');
const commentsEmpty     = document.getElementById('comments-empty');
const commentCountBadge = document.getElementById('comment-count-badge');
const commentError      = document.getElementById('comment-error');

async function loadComments(slug) {
  commentsTbody.innerHTML = '';
  try {
    const res      = await fetch(`/clients/${slug}/comments`);
    const comments = await res.json();

    commentCountBadge.textContent = comments.length;

    if (comments.length === 0) {
      commentsEmpty.classList.remove('hidden');
      commentsTable.classList.add('hidden');
    } else {
      commentsEmpty.classList.add('hidden');
      commentsTable.classList.remove('hidden');
      comments.forEach(c => commentsTbody.appendChild(buildCommentRow(c)));
    }
  } catch (_) {
    commentsEmpty.classList.remove('hidden');
    commentsTable.classList.add('hidden');
  }
}

function buildCommentRow(c) {
  const tr = document.createElement('tr');
  tr.dataset.id = c.id;
  tr.innerHTML = `
    <td class="rule-keyword-cell"><span class="rule-keyword-tag">${escHtml(c.keyword)}</span></td>
    <td><span class="rule-type-badge rule-type-${c.type}">${c.type}</span></td>
    <td class="rule-cat-cell">${escHtml(c.comment)}</td>
    <td class="rule-actions">
      <button class="btn-row-action btn-edit-comment" title="Edit">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
          <path d="M9.5 2.5l2 2L4 12H2v-2L9.5 2.5z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" fill="none"/>
        </svg>
      </button>
      <button class="btn-row-action btn-delete-comment" title="Delete">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
          <path d="M2 3.5h10M5 3.5V2h4v1.5M5.5 6v4M8.5 6v4M3 3.5l.7 8h6.6l.7-8" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
    </td>`;
  tr.querySelector('.btn-edit-comment').addEventListener('click',   () => openEditCommentModal(c));
  tr.querySelector('.btn-delete-comment').addEventListener('click', () => deleteComment(c.id, tr));
  return tr;
}

document.getElementById('btn-add-comment').addEventListener('click', async () => {
  commentError.classList.add('hidden');
  const keyword = document.getElementById('comment-keyword').value.trim();
  const type    = document.getElementById('comment-type').value;
  const comment = document.getElementById('comment-text').value.trim();

  if (!keyword) { showFieldError(commentError, 'Please enter a keyword or phrase.'); return; }
  if (!comment) { showFieldError(commentError, 'Please enter comment text.'); return; }
  if (!activeSlug) return;

  try {
    const res  = await fetch(`/clients/${activeSlug}/comments`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ keyword, comment, type }),
    });
    const data = await res.json();
    if (!res.ok) { showFieldError(commentError, data.detail || 'Could not add comment.'); return; }

    document.getElementById('comment-keyword').value = '';
    document.getElementById('comment-text').value    = '';
    loadComments(activeSlug);
  } catch (_) {
    showFieldError(commentError, 'Network error — please try again.');
  }
});

async function deleteComment(commentId, rowEl) {
  if (!confirm('Delete this keyword comment?')) return;
  try {
    await fetch(`/clients/${activeSlug}/comments/${commentId}`, { method: 'DELETE' });
    rowEl.remove();
    const remaining = commentsTbody.querySelectorAll('tr').length;
    commentCountBadge.textContent = remaining;
    if (remaining === 0) {
      commentsEmpty.classList.remove('hidden');
      commentsTable.classList.add('hidden');
    }
  } catch (_) {}
}

/* ══════════════════════════════════════════════════════════════════════════════
   EDIT COMMENT MODAL
══════════════════════════════════════════════════════════════════════════════ */

const editCommentModal   = document.getElementById('edit-comment-modal');
const editCommentId      = document.getElementById('edit-comment-id');
const editCommentKeyword = document.getElementById('edit-comment-keyword');
const editCommentType    = document.getElementById('edit-comment-type');
const editCommentText    = document.getElementById('edit-comment-text');
const editCommentError   = document.getElementById('edit-comment-error');

function openEditCommentModal(c) {
  editCommentId.value      = c.id;
  editCommentKeyword.value = c.keyword;
  editCommentType.value    = c.type;
  editCommentText.value    = c.comment;
  editCommentError.classList.add('hidden');
  editCommentModal.classList.remove('hidden');
}

function closeEditCommentModal() { editCommentModal.classList.add('hidden'); }

document.getElementById('btn-close-edit-comment').addEventListener('click',  closeEditCommentModal);
document.getElementById('btn-cancel-edit-comment').addEventListener('click', closeEditCommentModal);
editCommentModal.addEventListener('click', e => { if (e.target === editCommentModal) closeEditCommentModal(); });

document.getElementById('btn-save-edit-comment').addEventListener('click', async () => {
  editCommentError.classList.add('hidden');
  const keyword = editCommentKeyword.value.trim();
  const comment = editCommentText.value.trim();
  if (!keyword) { showFieldError(editCommentError, 'Keyword cannot be empty.'); return; }
  if (!comment) { showFieldError(editCommentError, 'Comment text cannot be empty.'); return; }

  try {
    const res  = await fetch(`/clients/${activeSlug}/comments/${editCommentId.value}`, {
      method:  'PUT',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ keyword, comment, type: editCommentType.value }),
    });
    const data = await res.json();
    if (!res.ok) { showFieldError(editCommentError, data.detail || 'Could not update comment.'); return; }

    closeEditCommentModal();
    loadComments(activeSlug);
  } catch (_) {
    showFieldError(editCommentError, 'Network error — please try again.');
  }
});
