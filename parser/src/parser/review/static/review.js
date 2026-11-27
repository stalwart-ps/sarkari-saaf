(() => {
  const body = document.body;
  const draftId = body.dataset.draftId;
  const notice = document.querySelector('#notice');
  const preview = document.querySelector('#pdf-preview');
  const pageInput = document.querySelector('#page-number');
  const publishButton = document.querySelector('#publish');
  const show = (message, error = false) => {
    if (!notice) return;
    notice.textContent = message;
    notice.style.color = error ? '#a22' : '#075b2a';
  };
  const request = async (url, payload) => {
    const response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || `Request failed (${response.status})`);
    return result;
  };
  const refreshGate = (needsReview) => {
    body.dataset.needsReview = String(needsReview);
    const pendingPatch = document.querySelectorAll('[data-patch-field] .status.review').length;
    if (publishButton) publishButton.disabled = needsReview > 0 || pendingPatch > 0;
  };

  document.querySelectorAll('[data-field-row]').forEach((row) => {
    row.addEventListener('click', (event) => {
      if (event.target.closest('button')) return;
      if (!row.dataset.page || !preview) return;
      const page = row.dataset.page;
      const quote = row.dataset.quote || '';
      preview.src = `/api/drafts/${draftId}/pages/${page}.png?quote=${encodeURIComponent(quote)}`;
      preview.alt = `PDF page ${page} with cited text highlighted`;
      if (pageInput) pageInput.value = page;
    });
    row.querySelectorAll('[data-field-action]').forEach((button) => {
      button.addEventListener('click', async () => {
        try {
          const action = button.dataset.fieldAction;
          const input = row.querySelector('.field-value');
          let value;
          if (action === 'edit') {
            try { value = JSON.parse(input.value); } catch { value = input.value; }
          }
          const result = await request(`/api/drafts/${draftId}/field`, {
            group: row.dataset.group, field: row.dataset.field, action, value,
          });
          const badge = row.querySelector('.status');
          badge.textContent = result.status.replaceAll('_', ' ');
          badge.className = `status ${result.status}`;
          if (result.status === 'missing') {
            input.value = '';
          } else if (result.job && result.job[row.dataset.field] !== undefined) {
            input.value = JSON.stringify(result.job[row.dataset.field]);
          }
          refreshGate(result.counts.needs_review);
          show(`Saved ${row.dataset.field}.`);
        } catch (error) { show(error.message, true); }
      });
    });
  });

  document.querySelectorAll('[data-evidence-jump]').forEach((button) => {
    button.addEventListener('click', () => {
      const row = button.closest('[data-field-row]');
      if (!row || !row.dataset.page || !preview) return;
      const page = row.dataset.page;
      preview.src = `/api/drafts/${draftId}/pages/${page}.png?quote=${encodeURIComponent(row.dataset.quote || '')}`;
      if (pageInput) pageInput.value = page;
    });
  });

  pageInput?.addEventListener('change', () => {
    if (preview) preview.src = `/api/drafts/${draftId}/pages/${pageInput.value}.png`;
  });

  document.querySelector('#save-job')?.addEventListener('click', async () => {
    try {
      const job = JSON.parse(document.querySelector('#job-json').value);
      const result = await request(`/api/drafts/${draftId}/job`, { job });
      if (result.draft_id !== draftId) {
        window.location.href = `/draft/${result.draft_id}`;
        return;
      }
      refreshGate(result.needs_review);
      show('Job data saved.');
    } catch (error) { show(error.message, true); }
  });

  document.querySelectorAll('[data-patch-field]').forEach((row) => {
    row.querySelectorAll('[data-patch-action]').forEach((button) => {
      button.addEventListener('click', async () => {
        try {
          const action = button.dataset.patchAction;
          const field = row.dataset.patchField;
          let value;
          if (action === 'edit') {
            const text = window.prompt(`Edit suggested value for ${field}`);
            if (text === null) return;
            try { value = JSON.parse(text); } catch { value = text; }
            await request(`/api/drafts/${draftId}/patch`, { field, action, value });
          } else {
            await request(`/api/drafts/${draftId}/patch`, { field, action });
          }
          row.querySelector('.status').textContent = action === 'clear' ? 'pending' : 'accepted';
          row.querySelector('.status').className = `status ${action === 'clear' ? 'review' : 'verified'}`;
          const pending = document.querySelectorAll('[data-patch-field] .status.review').length;
          if (publishButton) publishButton.disabled = pending > 0 || Number(body.dataset.needsReview) > 0;
          show(`Patch field ${field} updated.`);
        } catch (error) { show(error.message, true); }
      });
    });
  });

  publishButton?.addEventListener('click', async () => {
    if (!window.confirm('Run validation and publish this reviewed change to src/content/jobs?')) return;
    publishButton.disabled = true;
    show('Validating links and job data… this can take a few minutes.');
    try {
      const result = await request(`/api/drafts/${draftId}/publish`, {});
      show(`Published ${result.id}.`);
    } catch (error) {
      show(error.message, true);
      refreshGate(Number(body.dataset.needsReview));
    }
  });
})();
