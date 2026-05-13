
    const API = 'http://localhost:8002';
    let selectedDocType = null; // null = auto
    let selectedFile = null;
    let currentResult = null;
    let currentTab = 'json';

    // ─── Init ───────────────────────────────────────────────────────────────

    window.addEventListener('load', () => {
      checkHealth();
      loadResults();
      loadStats();
    });

    // ─── Health Check ────────────────────────────────────────────────────────

    async function checkHealth() {
      const dot = document.getElementById('statusDot');
      const txt = document.getElementById('statusText');
      try {
        const r = await fetch(`${API}/health`, { signal: AbortSignal.timeout(3000) });
        const d = await r.json();
        if (d.ollama_connected) {
          dot.className = 'status-dot online';
          txt.textContent = `${d.ollama_model} · Online`;
        } else {
          dot.className = 'status-dot offline';
          txt.textContent = 'Ollama Offline';
        }
      } catch {
        dot.className = 'status-dot offline';
        txt.textContent = 'API Unreachable';
      }
    }

    // ─── Stats ───────────────────────────────────────────────────────────────

    async function loadStats() {
      try {
        const r = await fetch(`${API}/stats`);
        const d = await r.json();
        document.getElementById('statTotal').textContent = d.total_extractions;
        document.getElementById('statReceipts').textContent = d.by_document_type?.receipt || 0;
        document.getElementById('statInvoices').textContent = d.by_document_type?.invoice || 0;
        document.getElementById('statRx').textContent = d.by_document_type?.prescription || 0;
        document.getElementById('statDiag').textContent = d.by_document_type?.diagnostic_report || 0;
      } catch {
        ['statTotal','statReceipts','statInvoices','statRx','statDiag'].forEach(id => {
          document.getElementById(id).textContent = '?';
        });
      }
    }

    // ─── File Handling ────────────────────────────────────────────────────────

    const dropZone = document.getElementById('dropZone');

    document.getElementById('fileInput').addEventListener('change', e => {
      if (e.target.files[0]) setFile(e.target.files[0]);
    });

    dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
    dropZone.addEventListener('drop', e => {
      e.preventDefault();
      dropZone.classList.remove('dragover');
      if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]);
    });

    const FILE_ICONS = {
      'pdf': '📑', 'jpg': '🖼️', 'jpeg': '🖼️',
      'png': '🖼️', 'tiff': '🖼️', 'webp': '🖼️', 'bmp': '🖼️'
    };

    function setFile(file) {
      selectedFile = file;
      const ext = file.name.split('.').pop().toLowerCase();
      const icon = FILE_ICONS[ext] || '📄';

      document.getElementById('dropZone').classList.add('hidden');
      const preview = document.getElementById('filePreview');
      preview.classList.remove('hidden');
      document.getElementById('filePreviewIcon').textContent = icon;
      document.getElementById('filePreviewName').textContent = file.name;
      document.getElementById('filePreviewSize').textContent = formatBytes(file.size);
      document.getElementById('btnExtract').disabled = false;
      hideStatus();
    }

    function clearFile() {
      selectedFile = null;
      document.getElementById('fileInput').value = '';
      document.getElementById('dropZone').classList.remove('hidden');
      document.getElementById('filePreview').classList.add('hidden');
      document.getElementById('btnExtract').disabled = true;
    }

    function formatBytes(b) {
      if (b < 1024) return b + ' B';
      if (b < 1048576) return (b / 1024).toFixed(1) + ' KB';
      return (b / 1048576).toFixed(1) + ' MB';
    }

    // ─── Doc Type ─────────────────────────────────────────────────────────────

    function selectDocType(btn, type) {
      document.querySelectorAll('.doc-type-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      selectedDocType = type === 'auto' ? null : type;
    }

    // ─── Extraction ───────────────────────────────────────────────────────────

    async function startExtraction() {
      if (!selectedFile) return;

      setProcessing(true);
      hideStatus();

      try {
        const formData = new FormData();
        formData.append('file', selectedFile);
        if (selectedDocType) formData.append('doc_type', selectedDocType);
        formData.append('async_mode', 'false');

        setProgressMsg('Running OCR and Extracting JSON from document...');

        const response = await fetch(`${API}/extract`, {
          method: 'POST',
          body: formData
        });

        setProgressMsg('Extracting structure with Ollama qwen3.5:2b...');

        if (!response.ok) {
          const err = await response.json();
          throw new Error(err.detail || `HTTP ${response.status}`);
        }

        const job = await response.json();
        currentResult = job.result;

        setProgressMsg('Saving JSON to output folder...');
        await new Promise(r => setTimeout(r, 400));

        displayResult(job.result);
        showStatus('success', `✅ Extraction complete — saved to output_json/`);
        loadResults();
        loadStats();
        toast('✅ JSON extracted and saved!', 'success');

      } catch (err) {
        showStatus('error', `❌ ${err.message}`);
        toast('❌ Extraction failed', 'error');
      } finally {
        setProcessing(false);
      }
    }

    function setProcessing(on) {
      document.getElementById('btnExtract').disabled = on;
      const wrapper = document.getElementById('progressWrapper');
      if (on) {
        wrapper.classList.remove('hidden');
        document.getElementById('btnText').textContent = 'Extracting...';
        document.getElementById('btnIcon').textContent = '⏳';
      } else {
        wrapper.classList.add('hidden');
        document.getElementById('btnText').textContent = 'Extract Document';
        document.getElementById('btnIcon').textContent = '⚡';
        if (selectedFile) document.getElementById('btnExtract').disabled = false;
      }
    }

    function setProgressMsg(msg) {
      document.getElementById('progressMsg').textContent = msg;
    }

    // ─── Display Result ───────────────────────────────────────────────────────

    function displayResult(data) {
      if (!data) return;
      currentResult = data;

      const docType = data.document_type || data._extraction_metadata?.detected_doc_type || 'general';
      const badgeEl = document.getElementById('docTypeBadge');
      badgeEl.textContent = docType.replace(/_/g, ' ').toUpperCase();
      badgeEl.className = `doc-type-badge badge-${docType}`;

      const meta = data._extraction_metadata;
      if (meta) {
        document.getElementById('jsonMeta').textContent =
          `${meta.source_file} · ${meta.raw_text_length} chars OCR'd`;
      }

      renderJson(data);
    }

    function renderJson(data) {
      const viewer = document.getElementById('jsonViewer');
      const json = JSON.stringify(data, null, 2);
      viewer.innerHTML = syntaxHighlight(json);
      viewer.style.padding = '18px';
      viewer.classList.add('fade-up');
      setTimeout(() => viewer.classList.remove('fade-up'), 500);
    }

    function syntaxHighlight(json) {
      return json.replace(
        /("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g,
        match => {
          if (/^"/.test(match)) {
            if (/:$/.test(match)) return `<span class="json-key">${match}</span>`;
            return `<span class="json-string">${match}</span>`;
          }
          if (/true|false/.test(match)) return `<span class="json-bool">${match}</span>`;
          if (/null/.test(match)) return `<span class="json-null">${match}</span>`;
          return `<span class="json-number">${match}</span>`;
        }
      );
    }

    // ─── Results History ──────────────────────────────────────────────────────

    const TYPE_COLORS = {
      receipt: 'var(--receipt)',
      invoice: 'var(--invoice)',
      prescription: 'var(--prescription)',
      diagnostic_report: 'var(--diagnostic)',
    };

    async function loadResults() {
      try {
        const r = await fetch(`${API}/results`);
        const d = await r.json();
        const list = document.getElementById('resultsList');

        if (!d.results.length) {
          list.innerHTML = '<div style="text-align:center; color: var(--text-faint); font-size: 0.75rem; padding: 20px;">No extractions yet</div>';
          return;
        }

        list.innerHTML = d.results.slice(0, 30).map(item => `
          <div class="result-item" onclick="loadResultFile('${item.filename}')">
            <div class="result-type-dot" style="background:${TYPE_COLORS[item.document_type] || 'var(--text-faint)'}"></div>
            <div class="result-info">
              <div class="result-name">${item.source_file || item.filename}</div>
              <div class="result-meta">${item.document_type} · ${formatDate(item.processed_at)} · ${formatBytes(item.size_bytes)}</div>
            </div>
            <button class="result-delete" onclick="deleteResult(event, '${item.filename}')">🗑</button>
          </div>
        `).join('');
      } catch {
        /* API not running */
      }
    }

    async function loadResultFile(filename) {
      try {
        const r = await fetch(`${API}/results/${filename}`);
        const data = await r.json();
        displayResult(data);
      } catch (e) {
        toast('❌ Could not load result', 'error');
      }
    }

    async function deleteResult(event, filename) {
      event.stopPropagation();
      try {
        await fetch(`${API}/results/${filename}`, { method: 'DELETE' });
        toast('🗑 Deleted', 'success');
        loadResults();
        loadStats();
      } catch {
        toast('❌ Delete failed', 'error');
      }
    }

    function formatDate(iso) {
      if (!iso) return '';
      try {
        return new Date(iso).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' });
      } catch { return iso; }
    }

    // ─── Tabs ─────────────────────────────────────────────────────────────────

    function switchTab(btn, tab) {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      btn.classList.add('active');
      currentTab = tab;
      if (currentResult) {
        if (tab === 'json') renderJson(currentResult);
        else {
          const raw = currentResult._raw_ocr_text || '(no raw text stored in output)';
          document.getElementById('jsonViewer').innerHTML = `<span style="color:var(--text-dim)">${escapeHtml(raw)}</span>`;
        }
      }
    }

    function escapeHtml(s) {
      return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }

    // ─── Copy / Download ─────────────────────────────────────────────────────

    function copyJson() {
      if (!currentResult) return toast('Nothing to copy', 'error');
      navigator.clipboard.writeText(JSON.stringify(currentResult, null, 2));
      toast('⎘ JSON copied to clipboard', 'success');
    }

    function downloadJson() {
      if (!currentResult) return toast('Nothing to download', 'error');
      const blob = new Blob([JSON.stringify(currentResult, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `extraction_${Date.now()}.json`;
      a.click();
      URL.revokeObjectURL(url);
    }

    // ─── Status / Toast ───────────────────────────────────────────────────────

    function showStatus(type, msg) {
      const box = document.getElementById('statusMsgBox');
      box.className = `status-msg ${type}`;
      box.textContent = msg;
      box.classList.remove('hidden');
    }

    function hideStatus() {
      document.getElementById('statusMsgBox').classList.add('hidden');
    }

    function toast(msg, type = 'success') {
      const el = document.createElement('div');
      el.className = `toast ${type}`;
      el.textContent = msg;
      document.body.appendChild(el);
      setTimeout(() => el.remove(), 3000);
    }
