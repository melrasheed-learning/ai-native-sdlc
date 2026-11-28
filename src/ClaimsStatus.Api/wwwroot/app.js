const form = document.getElementById('lookup');
const input = document.getElementById('claim-id');
const result = document.getElementById('result');

const formatDate = (iso) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' });

function render(html, isError = false) {
  result.hidden = false;
  result.classList.toggle('error', isError);
  result.innerHTML = html;
}

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = String(value);
  return div.innerHTML;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const claimId = input.value.trim();
  if (!input.checkValidity()) {
    render('<p>Please enter a claim reference like <code>C-1001</code>.</p>', true);
    input.focus();
    return;
  }

  render('<p>Checking your claim…</p>');
  try {
    const response = await fetch(`/api/claims/${encodeURIComponent(claimId)}/status`, {
      headers: { Accept: 'application/json' },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      render(`<p><strong>${escapeHtml(body.title ?? 'Something went wrong')}</strong></p>
              <p>${escapeHtml(body.detail ?? 'Please try again later, or call us.')}</p>`, true);
      return;
    }

    render(`<h2>Claim ${escapeHtml(body.claimId)}</h2>
      <dl>
        <dt>Status</dt><dd><span class="badge">${escapeHtml(body.status)}</span> ${escapeHtml(body.statusDescription)}</dd>
        <dt>Handled by</dt><dd>${escapeHtml(body.assignedTeam)}</dd>
        <dt>Last updated</dt><dd>${escapeHtml(formatDate(body.lastUpdated))}</dd>
      </dl>`);
  } catch {
    render('<p><strong>We could not reach the claims service.</strong></p><p>Please try again in a few minutes.</p>', true);
  }
});

fetch('/version')
  .then((r) => (r.ok ? r.json() : null))
  .then((v) => {
    if (v?.version) document.getElementById('version').textContent = `Release ${String(v.version).slice(0, 7)}`;
  })
  .catch(() => {});
