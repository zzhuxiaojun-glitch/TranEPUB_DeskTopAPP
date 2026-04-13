"""
TranEPUB Desktop — 图片/压缩包 → EPUB 桌面应用
启动后自动打开浏览器，通过 Web UI 操作
仅依赖 Python 标准库（Pillow 可选，用于 WebP/部分 JPEG 尺寸检测）
"""

import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
import zipfile
from pathlib import Path
from datetime import datetime

from epub_engine import (
    build_epub_from_folder, build_epub_from_zip,
    IMAGE_EXTS, natural_sort_key, get_image_size_from_bytes,
    MEDIA_TYPES, _escape_xml,
)

# ── Config ──────────────────────────────────────────────────
HOST = '127.0.0.1'
PORT = 18920
UPLOAD_DIR = Path(tempfile.mkdtemp(prefix='tranepub_'))

# ── Embedded HTML ───────────────────────────────────────────
HTML_PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TranEPUB Desktop</title>
<style>
  :root {
    --bg: #0f0f1a; --surface: #1a1a2e; --surface2: #16213e;
    --accent: #e94560; --accent2: #ff6b6b; --text: #eee; --text2: #99a;
    --border: #2a2a4a; --success: #4ecdc4; --warn: #f7d794;
    --radius: 12px;
  }
  * { margin:0; padding:0; box-sizing:border-box; }
  body {
    background: var(--bg); color: var(--text);
    font-family: -apple-system, "Segoe UI", "Noto Sans SC", sans-serif;
    min-height: 100vh;
  }

  /* Layout */
  .container { max-width: 860px; margin: 0 auto; padding: 32px 24px; }

  /* Header */
  .header { text-align: center; margin-bottom: 32px; }
  .header h1 { font-size: 32px; font-weight: 800; }
  .header h1 span { color: var(--accent); }
  .header p { color: var(--text2); font-size: 14px; margin-top: 6px; }

  /* Tabs */
  .tabs { display: flex; gap: 8px; margin-bottom: 24px; }
  .tab-btn {
    flex:1; padding: 12px; border: 2px solid var(--border); border-radius: var(--radius);
    background: var(--surface); color: var(--text2); cursor: pointer;
    font-size: 15px; font-weight: 700; transition: all .2s; text-align: center;
  }
  .tab-btn.active { background: var(--surface2); color: var(--text); border-color: var(--accent); }
  .tab-btn:hover { border-color: var(--accent2); }
  .tab-content { display: none; }
  .tab-content.active { display: block; }

  /* Cards */
  .card {
    background: var(--surface); border-radius: var(--radius);
    border: 1px solid var(--border); padding: 20px; margin-bottom: 16px;
  }
  .card h3 { font-size: 14px; color: var(--text2); margin-bottom: 12px; font-weight: 600; }

  /* Drop zones */
  .drop-zone {
    border: 2px dashed var(--border); border-radius: var(--radius);
    padding: 36px 20px; text-align: center; cursor: pointer;
    transition: all .25s; background: var(--surface); margin-bottom: 16px;
  }
  .drop-zone:hover, .drop-zone.dragover {
    border-color: var(--accent); background: rgba(233,69,96,.06);
  }
  .drop-zone .icon { font-size: 42px; margin-bottom: 10px; }
  .drop-zone .main { font-size: 16px; font-weight: 700; margin-bottom: 4px; }
  .drop-zone .sub { font-size: 12px; color: var(--text2); }

  /* Fields */
  .field { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
  .field:last-child { margin-bottom: 0; }
  .field label { min-width: 80px; font-size: 13px; color: var(--text2); }
  .field input, .field select {
    flex:1; padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--bg); color: var(--text); font-size: 13px; outline: none;
  }
  .field input:focus, .field select:focus { border-color: var(--accent); }

  /* Output path */
  .path-row { display: flex; gap: 8px; align-items: center; }
  .path-row input { flex: 1; }
  .path-row button {
    padding: 8px 14px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--surface2); color: var(--text); cursor: pointer; font-size: 12px;
    white-space: nowrap;
  }
  .path-row button:hover { border-color: var(--accent); }

  /* File list */
  .file-list {
    max-height: 240px; overflow-y: auto; border-radius: 8px;
    border: 1px solid var(--border); background: var(--surface); margin-bottom: 16px;
  }
  .file-list:empty { display: none; }
  .file-item {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 12px; border-bottom: 1px solid var(--border); font-size: 12px;
  }
  .file-item:last-child { border-bottom: none; }
  .file-item .idx { color: var(--text2); min-width: 32px; text-align: right; }
  .file-item .name { flex:1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .file-item .size { color: var(--text2); }
  .file-item .remove { cursor: pointer; color: var(--accent); padding: 0 4px; font-size: 15px; }

  /* Folder list */
  .folder-item {
    display: flex; align-items: center; gap: 10px;
    padding: 10px 12px; border-bottom: 1px solid var(--border); font-size: 13px;
  }
  .folder-item:last-child { border-bottom: none; }
  .folder-item .fi { font-size: 18px; }
  .folder-item .fn { flex:1; font-weight: 600; }
  .folder-item .fc { color: var(--text2); font-size: 12px; }

  /* Status */
  .status-bar {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 12px; color: var(--text2); margin-bottom: 12px; min-height: 20px;
  }

  /* Progress */
  .progress-wrap { display: none; margin-bottom: 16px; }
  .progress-wrap.active { display: block; }
  .progress-bar { height: 8px; border-radius: 4px; background: var(--surface2); overflow: hidden; margin-bottom: 8px; }
  .progress-fill {
    height: 100%; border-radius: 4px; width: 0%;
    background: linear-gradient(90deg, var(--accent), var(--success));
    transition: width .3s;
  }
  .progress-text { font-size: 12px; color: var(--text2); text-align: center; }

  /* Buttons */
  .btn-row { display: flex; gap: 10px; }
  .btn {
    flex:1; padding: 12px; border: none; border-radius: var(--radius);
    font-size: 15px; font-weight: 700; cursor: pointer; transition: all .2s;
  }
  .btn-primary {
    background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff;
  }
  .btn-primary:hover { filter: brightness(1.15); }
  .btn-primary:disabled { opacity: .35; cursor: not-allowed; filter: none; }
  .btn-secondary { background: var(--surface2); color: var(--text); }
  .btn-secondary:hover { background: #1a4a80; }

  /* Log */
  .log-area {
    background: #0a0a14; border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; font-family: "Consolas", "Fira Code", monospace; font-size: 11px;
    max-height: 200px; overflow-y: auto; color: var(--text2); margin-top: 16px;
    line-height: 1.6; white-space: pre-wrap; word-break: break-all;
  }
  .log-area:empty { display: none; }
  .log-ok { color: var(--success); }
  .log-err { color: var(--accent); }
  .log-info { color: var(--warn); }

  /* Scrollbar */
  ::-webkit-scrollbar { width: 6px; }
  ::-webkit-scrollbar-track { background: var(--surface); }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }

  /* Footer */
  .footer {
    text-align: center; margin-top: 32px; padding-top: 16px;
    border-top: 1px solid var(--border); font-size: 11px; color: var(--text2);
  }
</style>
</head>
<body>
<div class="container">

  <!-- Header -->
  <div class="header">
    <h1>📖 Tran<span>EPUB</span></h1>
    <p>图片 / 压缩包 → 固定布局 EPUB 电子书 · 桌面版</p>
  </div>

  <!-- Tabs -->
  <div class="tabs">
    <button class="tab-btn active" data-tab="single">📄 单本模式</button>
    <button class="tab-btn" data-tab="batch">📚 批量模式</button>
    <button class="tab-btn" data-tab="local">💻 本地路径</button>
  </div>

  <!-- ====== Single Mode ====== -->
  <div id="tab-single" class="tab-content active">
    <div class="drop-zone" id="dz-images">
      <div class="icon">🖼️</div>
      <div class="main">拖拽图片到这里，或点击选择</div>
      <div class="sub">支持 JPG / PNG / WebP / GIF / BMP，可多选</div>
      <input type="file" id="in-images" multiple accept="image/*" hidden>
    </div>
    <div class="drop-zone" id="dz-zip">
      <div class="icon">📦</div>
      <div class="main">或上传图片压缩包 (ZIP)</div>
      <div class="sub">自动解压并按文件名排序</div>
      <input type="file" id="in-zip" accept=".zip" hidden>
    </div>

    <div class="card">
      <h3>⚙️ EPUB 设置</h3>
      <div class="field"><label>书名</label><input id="s-title" placeholder="自动使用文件名"></div>
      <div class="field"><label>作者</label><input id="s-author" placeholder="（可选）"></div>
      <div class="field"><label>翻页方向</label>
        <select id="s-dir"><option value="rtl">右→左 (日漫)</option><option value="ltr">左→右 (韩漫)</option></select>
      </div>
    </div>

    <div class="file-list" id="s-filelist"></div>
    <div class="status-bar"><span id="s-status">等待上传图片...</span><span id="s-count"></span></div>
    <div class="progress-wrap" id="s-progress"><div class="progress-bar"><div class="progress-fill" id="s-pfill"></div></div><div class="progress-text" id="s-ptext"></div></div>
    <div class="btn-row">
      <button class="btn btn-secondary" id="s-clear">清空</button>
      <button class="btn btn-primary" id="s-gen" disabled>生成 EPUB</button>
    </div>
  </div>

  <!-- ====== Batch Mode ====== -->
  <div id="tab-batch" class="tab-content">
    <div class="drop-zone" id="dz-folder">
      <div class="icon">📂</div>
      <div class="main">点击选择文件夹</div>
      <div class="sub">包含多个子文件夹，每个子文件夹 → 一个 EPUB</div>
      <input type="file" id="in-folder" webkitdirectory hidden>
    </div>
    <div class="drop-zone" id="dz-bzip">
      <div class="icon">📦</div>
      <div class="main">或上传多文件夹 ZIP</div>
      <div class="sub">每个顶层文件夹 → 一个 EPUB</div>
      <input type="file" id="in-bzip" accept=".zip" hidden>
    </div>

    <div class="card">
      <h3>⚙️ 批量设置</h3>
      <div class="field"><label>作者</label><input id="b-author" placeholder="（可选，所有EPUB共用）"></div>
      <div class="field"><label>翻页方向</label>
        <select id="b-dir"><option value="rtl">右→左 (日漫)</option><option value="ltr">左→右 (韩漫)</option></select>
      </div>
    </div>

    <div class="file-list" id="b-folderlist"></div>
    <div class="status-bar"><span id="b-status">等待选择文件夹...</span><span id="b-count"></span></div>
    <div class="progress-wrap" id="b-progress"><div class="progress-bar"><div class="progress-fill" id="b-pfill"></div></div><div class="progress-text" id="b-ptext"></div></div>
    <div class="btn-row">
      <button class="btn btn-secondary" id="b-clear">清空</button>
      <button class="btn btn-primary" id="b-gen" disabled>批量生成 EPUB</button>
    </div>
  </div>

  <!-- ====== Local Path Mode ====== -->
  <div id="tab-local" class="tab-content">
    <div class="card">
      <h3>💻 直接指定本地路径（支持 Windows / WSL 路径）</h3>
      <div class="field"><label>输入路径</label>
        <input id="l-input" placeholder="文件夹路径 或 ZIP 文件路径">
      </div>
      <div class="field"><label>输出路径</label>
        <input id="l-output" placeholder="留空则输出到同目录">
      </div>
      <div class="field"><label>作者</label><input id="l-author" placeholder="（可选）"></div>
      <div class="field"><label>翻页方向</label>
        <select id="l-dir"><option value="rtl">右→左 (日漫)</option><option value="ltr">左→右 (韩漫)</option></select>
      </div>
      <div class="field">
        <label>模式</label>
        <select id="l-mode">
          <option value="single">单本 — 该文件夹的图片 → 一个 EPUB</option>
          <option value="batch">批量 — 每个子文件夹 → 各自一个 EPUB</option>
          <option value="zip">ZIP — 解压并转为 EPUB</option>
        </select>
      </div>
    </div>

    <div class="status-bar"><span id="l-status">输入路径后点击生成</span><span id="l-count"></span></div>
    <div class="progress-wrap" id="l-progress"><div class="progress-bar"><div class="progress-fill" id="l-pfill"></div></div><div class="progress-text" id="l-ptext"></div></div>
    <div class="btn-row">
      <button class="btn btn-primary" id="l-gen">生成 EPUB</button>
    </div>
  </div>

  <!-- Log -->
  <div class="log-area" id="log"></div>

  <div class="footer">TranEPUB Desktop v1.0 · 所有处理在本机完成 · Ctrl+C 关闭服务</div>
</div>

<script>
const API = '';
const $ = id => document.getElementById(id);
const IMAGE_RE = /\.(jpe?g|png|webp|gif|bmp)$/i;

// ── Tabs ─────────────────────────
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    btn.classList.add('active');
    $('tab-' + btn.dataset.tab).classList.add('active');
  };
});

// ── Helpers ──────────────────────
function fmtSize(b) {
  if (b < 1024) return b + ' B';
  if (b < 1048576) return (b/1024).toFixed(1) + ' KB';
  return (b/1048576).toFixed(1) + ' MB';
}
function log(msg, cls) {
  const el = $('log');
  const span = document.createElement('span');
  if (cls) span.className = 'log-' + cls;
  span.textContent = msg + '\n';
  el.appendChild(span);
  el.scrollTop = el.scrollHeight;
}

// ── Drop zone wiring ────────────
function wire(zoneId, inputId, handler) {
  const zone = $(zoneId), input = $(inputId);
  zone.onclick = () => input.click();
  input.onchange = () => { if (input.files.length) handler(input.files); };
  zone.ondragover = e => { e.preventDefault(); zone.classList.add('dragover'); };
  zone.ondragleave = () => zone.classList.remove('dragover');
  zone.ondrop = e => { e.preventDefault(); zone.classList.remove('dragover'); if (e.dataTransfer.files.length) handler(e.dataTransfer.files); };
}

// ══════════════════════════════════
// Single Mode
// ══════════════════════════════════
let sFiles = []; // [{name, file}]

function sRender() {
  const fl = $('s-filelist');
  fl.innerHTML = '';
  sFiles.forEach((f, i) => {
    fl.innerHTML += `<div class="file-item"><span class="idx">${i+1}</span><span class="name">${f.name}</span><span class="size">${fmtSize(f.file.size)}</span><span class="remove" data-i="${i}">✕</span></div>`;
  });
  fl.querySelectorAll('.remove').forEach(el => {
    el.onclick = () => { sFiles.splice(+el.dataset.i, 1); sRender(); sUpdate(); };
  });
}
function sUpdate() {
  if (!sFiles.length) {
    $('s-status').textContent = '等待上传图片...';
    $('s-count').textContent = '';
    $('s-gen').disabled = true;
  } else {
    const total = sFiles.reduce((s,f) => s + f.file.size, 0);
    $('s-status').textContent = '准备就绪';
    $('s-count').textContent = `${sFiles.length} 张 · ${fmtSize(total)}`;
    $('s-gen').disabled = false;
  }
}

wire('dz-images', 'in-images', files => {
  for (const f of files) {
    if (IMAGE_RE.test(f.name)) sFiles.push({name: f.name, file: f});
  }
  sFiles.sort((a,b) => a.name.localeCompare(b.name, undefined, {numeric:true}));
  sRender(); sUpdate();
});

wire('dz-zip', 'in-zip', files => {
  // Upload ZIP to server, let server handle it
  uploadAndGenerate(files[0], 'single');
});

$('s-clear').onclick = () => { sFiles = []; sRender(); sUpdate(); $('s-progress').classList.remove('active'); };

$('s-gen').onclick = async () => {
  if (!sFiles.length) return;
  $('s-gen').disabled = true;
  $('s-progress').classList.add('active');
  $('s-status').textContent = '正在上传图片...';

  const fd = new FormData();
  fd.append('mode', 'single');
  fd.append('title', $('s-title').value);
  fd.append('author', $('s-author').value);
  fd.append('direction', $('s-dir').value);
  for (const f of sFiles) fd.append('images', f.file);

  try {
    const res = await fetch(API + '/api/build', { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    const blob = await res.blob();
    const title = $('s-title').value || 'output';
    downloadBlob(blob, title.replace(/[<>:"/\\|?*]/g, '_') + '.epub');
    $('s-status').textContent = '✅ EPUB 已生成！';
    $('s-pfill').style.width = '100%';
    $('s-ptext').textContent = '完成';
    log(`[单本] ${title}.epub 生成成功 (${sFiles.length} pages)`, 'ok');
  } catch(e) {
    $('s-status').textContent = '❌ 失败: ' + e.message;
    log(`[错误] ${e.message}`, 'err');
  }
  $('s-gen').disabled = false;
};

// ══════════════════════════════════
// Batch Mode (upload)
// ══════════════════════════════════
let bFolders = new Map();

function bRender() {
  const fl = $('b-folderlist');
  fl.innerHTML = '';
  const names = [...bFolders.keys()].sort((a,b) => a.localeCompare(b, undefined, {numeric:true}));
  for (const name of names) {
    const cnt = bFolders.get(name).length;
    fl.innerHTML += `<div class="folder-item"><span class="fi">📁</span><span class="fn">${name}</span><span class="fc">${cnt} 张</span></div>`;
  }
}
function bUpdate() {
  if (!bFolders.size) {
    $('b-status').textContent = '等待选择文件夹...';
    $('b-count').textContent = '';
    $('b-gen').disabled = true;
  } else {
    const total = [...bFolders.values()].reduce((s,v) => s + v.length, 0);
    $('b-status').textContent = '准备就绪';
    $('b-count').textContent = `${bFolders.size} 个文件夹 · ${total} 张`;
    $('b-gen').disabled = false;
  }
}

wire('dz-folder', 'in-folder', files => {
  bFolders = new Map();
  for (const f of files) {
    if (!IMAGE_RE.test(f.name)) continue;
    const parts = f.webkitRelativePath.split('/');
    if (parts.length < 3) continue;
    const folder = parts[1];
    if (!bFolders.has(folder)) bFolders.set(folder, []);
    bFolders.get(folder).push(f);
  }
  for (const [k, v] of bFolders) {
    if (!v.length) bFolders.delete(k);
    else v.sort((a,b) => a.webkitRelativePath.localeCompare(b.webkitRelativePath, undefined, {numeric:true}));
  }
  bRender(); bUpdate();
});

wire('dz-bzip', 'in-bzip', files => uploadAndGenerate(files[0], 'batch'));

$('b-clear').onclick = () => { bFolders = new Map(); bRender(); bUpdate(); $('b-progress').classList.remove('active'); };

$('b-gen').onclick = async () => {
  if (!bFolders.size) return;
  $('b-gen').disabled = true;
  $('b-progress').classList.add('active');

  const names = [...bFolders.keys()].sort((a,b) => a.localeCompare(b, undefined, {numeric:true}));
  let done = 0;

  for (const name of names) {
    $('b-pfill').style.width = Math.round(done/names.length*100) + '%';
    $('b-ptext').textContent = `[${done+1}/${names.length}] ${name}`;
    $('b-status').textContent = `正在生成: ${name}`;

    const fd = new FormData();
    fd.append('mode', 'single');
    fd.append('title', name);
    fd.append('author', $('b-author').value);
    fd.append('direction', $('b-dir').value);
    for (const f of bFolders.get(name)) fd.append('images', f);

    try {
      const res = await fetch(API + '/api/build', { method: 'POST', body: fd });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      downloadBlob(blob, name.replace(/[<>:"/\\|?*]/g, '_') + '.epub');
      log(`[批量] ${name}.epub ✓ (${bFolders.get(name).length} pages)`, 'ok');
    } catch(e) {
      log(`[错误] ${name}: ${e.message}`, 'err');
    }
    done++;
    await new Promise(r => setTimeout(r, 300));
  }

  $('b-pfill').style.width = '100%';
  $('b-ptext').textContent = `✅ 全部完成！${done} 个 EPUB`;
  $('b-status').textContent = '✅ 批量生成完毕';
  $('b-gen').disabled = false;
};

// ══════════════════════════════════
// ZIP upload helper
// ══════════════════════════════════
async function uploadAndGenerate(file, mode) {
  log(`[上传] ${file.name} (${fmtSize(file.size)})`, 'info');
  const fd = new FormData();
  fd.append('mode', mode === 'batch' ? 'batch_zip' : 'single_zip');
  fd.append('zip', file);
  fd.append('title', mode === 'batch' ? '' : ($('s-title').value || file.name.replace(/\.zip$/i, '')));
  fd.append('author', mode === 'batch' ? $('b-author').value : $('s-author').value);
  fd.append('direction', mode === 'batch' ? $('b-dir').value : $('s-dir').value);

  try {
    const res = await fetch(API + '/api/build', { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());

    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/zip') || ct.includes('application/epub')) {
      const blob = await res.blob();
      const cd = res.headers.get('content-disposition') || '';
      const m = cd.match(/filename="?([^";]+)/);
      const fname = m ? m[1] : 'output.epub';
      downloadBlob(blob, fname);
      log(`[完成] ${fname}`, 'ok');
    } else {
      // JSON response with multiple files info
      const data = await res.json();
      if (data.files) {
        for (const f of data.files) {
          log(`[下载] ${f}`, 'info');
          const r2 = await fetch(API + '/api/download?f=' + encodeURIComponent(f));
          const blob = await r2.blob();
          downloadBlob(blob, f);
          await new Promise(r => setTimeout(r, 300));
        }
        log(`[完成] 共 ${data.files.length} 个 EPUB`, 'ok');
      }
    }
  } catch(e) {
    log(`[错误] ${e.message}`, 'err');
  }
}

// ══════════════════════════════════
// Local Path Mode
// ══════════════════════════════════
$('l-gen').onclick = async () => {
  const input = $('l-input').value.trim();
  if (!input) { log('[错误] 请输入路径', 'err'); return; }

  $('l-gen').disabled = true;
  $('l-progress').classList.add('active');
  $('l-status').textContent = '正在处理...';
  $('l-pfill').style.width = '30%';
  $('l-ptext').textContent = '处理中...';

  try {
    const res = await fetch(API + '/api/local', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        input: input,
        output: $('l-output').value.trim(),
        author: $('l-author').value,
        direction: $('l-dir').value,
        mode: $('l-mode').value,
      }),
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error);

    $('l-pfill').style.width = '100%';
    $('l-ptext').textContent = '完成';
    $('l-status').textContent = `✅ ${data.message}`;
    for (const line of (data.log || [])) {
      log(line, line.startsWith('[OK]') ? 'ok' : line.startsWith('[ERR]') ? 'err' : 'info');
    }
  } catch(e) {
    $('l-status').textContent = '❌ ' + e.message;
    log(`[错误] ${e.message}`, 'err');
  }
  $('l-gen').disabled = false;
};

// ── Download helper ──────────────
function downloadBlob(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { document.body.removeChild(a); URL.revokeObjectURL(a.href); }, 200);
}
</script>
</body>
</html>'''


# ── HTTP Handler ────────────────────────────────────────────
class TranEPUBHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Suppress default access logs
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == '/' or path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode('utf-8'))
            return

        if path == '/api/download':
            qs = urllib.parse.parse_qs(parsed.query)
            fname = qs.get('f', [''])[0]
            fpath = UPLOAD_DIR / fname
            if fpath.exists() and fpath.suffix == '.epub':
                self.send_response(200)
                self.send_header('Content-Type', 'application/epub+zip')
                self.send_header('Content-Disposition', f'attachment; filename="{fname}"')
                self.end_headers()
                self.wfile.write(fpath.read_bytes())
            else:
                self.send_error(404, 'File not found')
            return

        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == '/api/build':
            self._handle_build()
        elif path == '/api/local':
            self._handle_local()
        else:
            self.send_error(404)

    @staticmethod
    def _parse_multipart(rfile, content_type, content_length):
        """
        Parse multipart/form-data without the deprecated cgi module.
        Returns (fields: dict[str,str], files: dict[str, list[{filename,data}]])
        """
        boundary = None
        for part in content_type.split(';'):
            part = part.strip()
            if part.startswith('boundary='):
                boundary = part[len('boundary='):].strip('"')
                break
        if not boundary:
            return {}, {}

        raw = rfile.read(content_length)
        sep = b'--' + boundary.encode()
        parts = raw.split(sep)

        fields = {}
        files = {}

        for chunk in parts:
            if chunk in (b'', b'--', b'--\r\n', b'\r\n'):
                continue
            chunk = chunk.strip(b'\r\n')
            if chunk == b'--':
                continue

            # Split headers from body
            hdr_end = chunk.find(b'\r\n\r\n')
            if hdr_end < 0:
                continue
            header_block = chunk[:hdr_end].decode('utf-8', errors='replace')
            body = chunk[hdr_end + 4:]
            # Remove trailing \r\n
            if body.endswith(b'\r\n'):
                body = body[:-2]

            # Parse Content-Disposition
            name = None
            filename = None
            for line in header_block.split('\r\n'):
                if line.lower().startswith('content-disposition:'):
                    for param in line.split(';'):
                        param = param.strip()
                        if param.startswith('name='):
                            name = param[5:].strip('"')
                        elif param.startswith('filename='):
                            filename = param[9:].strip('"')

            if name is None:
                continue

            if filename:
                if name not in files:
                    files[name] = []
                files[name].append({'filename': filename, 'data': body})
            else:
                fields[name] = body.decode('utf-8', errors='replace')

        return fields, files

    def _handle_build(self):
        """Handle file upload based EPUB generation."""
        content_type = self.headers.get('Content-Type', '')
        if 'multipart/form-data' not in content_type:
            self.send_error(400, 'Expected multipart/form-data')
            return

        content_length = int(self.headers.get('Content-Length', 0))
        fields, files = self._parse_multipart(self.rfile, content_type, content_length)

        mode = fields.get('mode', 'single')
        title = fields.get('title', '')
        author = fields.get('author', '')
        direction = fields.get('direction', 'rtl')

        if mode == 'single':
            # Multiple image files uploaded
            work_dir = Path(tempfile.mkdtemp(dir=UPLOAD_DIR))
            for item in files.get('images', []):
                if item['filename']:
                    fpath = work_dir / item['filename']
                    fpath.write_bytes(item['data'])

            if not title:
                title = 'output'
            out_path = UPLOAD_DIR / f"{title.replace(os.sep, '_')}.epub"
            pages = build_epub_from_folder(work_dir, out_path, title, author, direction)
            shutil.rmtree(work_dir, ignore_errors=True)

            if pages == 0:
                self.send_error(400, 'No images found')
                return

            self._send_file(out_path)
            print(f"  [OK] {title}.epub ({pages} pages)")

        elif mode == 'single_zip':
            zip_items = files.get('zip', [])
            if not zip_items:
                self.send_error(400, 'No ZIP file')
                return
            zip_item = zip_items[0]
            zip_path = UPLOAD_DIR / 'upload.zip'
            zip_path.write_bytes(zip_item['data'])

            if not title:
                title = zip_item['filename'].replace('.zip', '') if zip_item['filename'] else 'output'
            out_path = UPLOAD_DIR / f"{title.replace(os.sep, '_')}.epub"
            pages = build_epub_from_zip(zip_path, out_path, title, author, direction)
            zip_path.unlink(missing_ok=True)

            if pages == 0:
                self.send_error(400, 'No images in ZIP')
                return

            self._send_file(out_path)
            print(f"  [OK] {title}.epub ({pages} pages)")

        elif mode == 'batch_zip':
            zip_items = files.get('zip', [])
            if not zip_items:
                self.send_error(400, 'No ZIP file')
                return
            zip_path = UPLOAD_DIR / 'batch_upload.zip'
            zip_path.write_bytes(zip_items[0]['data'])

            # Extract to temp, find subfolders
            extract_dir = Path(tempfile.mkdtemp(dir=UPLOAD_DIR))
            with zipfile.ZipFile(zip_path, 'r') as zf:
                zf.extractall(extract_dir)
            zip_path.unlink(missing_ok=True)

            # Find subfolders with images
            result_files = []
            for sub in sorted(extract_dir.iterdir(), key=lambda p: natural_sort_key(p.name)):
                if not sub.is_dir():
                    continue
                safe = re.sub(r'[<>:"/\\|?*]', '_', sub.name)
                out = UPLOAD_DIR / f"{safe}.epub"
                pages = build_epub_from_folder(sub, out, sub.name, author, direction)
                if pages > 0:
                    result_files.append(f"{safe}.epub")
                    print(f"  [OK] {safe}.epub ({pages} pages)")

            shutil.rmtree(extract_dir, ignore_errors=True)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'files': result_files}).encode())

    def _handle_local(self):
        """Handle local path based EPUB generation."""
        length = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(length))

        input_path = body.get('input', '').strip()
        output_path = body.get('output', '').strip()
        author = body.get('author', '')
        direction = body.get('direction', 'rtl')
        mode = body.get('mode', 'single')

        # Convert Windows paths
        if input_path.startswith(('C:', 'D:', 'E:', 'F:', 'G:')):
            drive = input_path[0].lower()
            rest = input_path[2:].replace('\\', '/')
            input_path = f'/mnt/{drive}{rest}'
        input_p = Path(input_path)

        if output_path:
            if output_path.startswith(('C:', 'D:', 'E:', 'F:', 'G:')):
                drive = output_path[0].lower()
                rest = output_path[2:].replace('\\', '/')
                output_path = f'/mnt/{drive}{rest}'
            out_dir = Path(output_path)
        else:
            out_dir = input_p.parent if input_p.is_file() else input_p

        log_lines = []

        if not input_p.exists():
            self._send_json({'error': f'路径不存在: {input_path}'})
            return

        if mode == 'zip':
            if not input_p.is_file():
                self._send_json({'error': '需要 ZIP 文件路径'})
                return
            title = input_p.stem
            out = out_dir / f"{title}.epub"
            pages = build_epub_from_zip(input_p, out, title, author, direction)
            log_lines.append(f'[OK] {out.name} ({pages} pages)')
            self._send_json({
                'message': f'已生成 {out.name} ({pages} pages)',
                'log': log_lines,
            })

        elif mode == 'single':
            if not input_p.is_dir():
                self._send_json({'error': '需要文件夹路径'})
                return
            title = input_p.name
            safe = re.sub(r'[<>:"/\\|?*]', '_', title)
            out = out_dir / f"{safe}.epub"
            pages = build_epub_from_folder(input_p, out, title, author, direction)
            if pages == 0:
                self._send_json({'error': f'文件夹中没有图片: {input_p.name}'})
                return
            log_lines.append(f'[OK] {out.name} ({pages} pages)')
            print(f"  [OK] {out.name} ({pages} pages)")
            self._send_json({
                'message': f'已生成 {out.name} ({pages} pages)',
                'log': log_lines,
            })

        elif mode == 'batch':
            if not input_p.is_dir():
                self._send_json({'error': '需要文件夹路径'})
                return
            folders = sorted(
                [d for d in input_p.iterdir() if d.is_dir()],
                key=lambda p: natural_sort_key(p.name)
            )
            if not folders:
                self._send_json({'error': '没有子文件夹'})
                return

            total_books = 0
            for folder in folders:
                safe = re.sub(r'[<>:"/\\|?*]', '_', folder.name)
                out = out_dir / f"{safe}.epub"
                pages = build_epub_from_folder(folder, out, folder.name, author, direction)
                if pages > 0:
                    total_books += 1
                    log_lines.append(f'[OK] {safe}.epub ({pages} pages)')
                    print(f"  [OK] {safe}.epub ({pages} pages)")
                else:
                    log_lines.append(f'[SKIP] {folder.name} (无图片)')

            self._send_json({
                'message': f'已生成 {total_books} 个 EPUB',
                'log': log_lines,
            })

    def _send_file(self, path: Path):
        self.send_response(200)
        self.send_header('Content-Type', 'application/epub+zip')
        self.send_header('Content-Disposition', f'attachment; filename="{path.name}"')
        self.send_header('Content-Length', str(path.stat().st_size))
        self.end_headers()
        with open(path, 'rb') as f:
            shutil.copyfileobj(f, self.wfile)

    def _send_json(self, data):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


# ── Main ────────────────────────────────────────────────────
def main():
    # CLI mode
    if len(sys.argv) > 1 and sys.argv[1] == '--cli':
        cli_main()
        return

    print('=' * 50)
    print('  📖 TranEPUB Desktop v1.0')
    print('  图片/压缩包 → 固定布局 EPUB 电子书')
    print('=' * 50)
    print(f'  服务地址: http://{HOST}:{PORT}')
    print(f'  临时目录: {UPLOAD_DIR}')
    print('  Ctrl+C 退出')
    print('=' * 50)

    server = http.server.HTTPServer((HOST, PORT), TranEPUBHandler)

    # Open browser after a short delay
    def open_browser():
        time.sleep(0.5)
        webbrowser.open(f'http://{HOST}:{PORT}')
    threading.Thread(target=open_browser, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止。')
        shutil.rmtree(UPLOAD_DIR, ignore_errors=True)


def cli_main():
    """Pure CLI mode: python app.py --cli <path> [--output <dir>] [--author <name>] [--dir rtl|ltr] [--batch]"""
    import argparse
    parser = argparse.ArgumentParser(description='TranEPUB CLI — 图片→EPUB')
    parser.add_argument('input', help='图片文件夹 或 ZIP 文件路径')
    parser.add_argument('--output', '-o', help='输出目录（默认同目录）', default='')
    parser.add_argument('--author', '-a', help='作者', default='')
    parser.add_argument('--dir', '-d', help='翻页方向: rtl / ltr', default='rtl', choices=['rtl', 'ltr'])
    parser.add_argument('--batch', '-b', action='store_true', help='批量模式：每个子文件夹 → 一个 EPUB')
    args = parser.parse_args(sys.argv[2:])

    input_p = Path(args.input)
    if not input_p.exists():
        print(f'❌ 路径不存在: {args.input}')
        sys.exit(1)

    out_dir = Path(args.output) if args.output else (input_p.parent if input_p.is_file() else input_p)

    def progress(current, total, title):
        print(f'\r  [{current}/{total}] {title}', end='', flush=True)

    if input_p.is_file() and input_p.suffix.lower() == '.zip':
        title = input_p.stem
        out = out_dir / f"{title}.epub"
        pages = build_epub_from_zip(input_p, out, title, args.author, args.dir, progress)
        print(f'\n✅ {out.name} ({pages} pages)')

    elif input_p.is_dir() and args.batch:
        folders = sorted(
            [d for d in input_p.iterdir() if d.is_dir()],
            key=lambda p: natural_sort_key(p.name)
        )
        print(f'📚 批量模式：{len(folders)} 个文件夹\n')
        for folder in folders:
            safe = re.sub(r'[<>:"/\\|?*]', '_', folder.name)
            out = out_dir / f"{safe}.epub"
            pages = build_epub_from_folder(folder, out, folder.name, args.author, args.dir, progress)
            if pages > 0:
                print(f'\n✅ {safe}.epub ({pages} pages)')
            else:
                print(f'\n⏭️  {folder.name} (无图片，跳过)')

    elif input_p.is_dir():
        title = input_p.name
        safe = re.sub(r'[<>:"/\\|?*]', '_', title)
        out = out_dir / f"{safe}.epub"
        pages = build_epub_from_folder(input_p, out, title, args.author, args.dir, progress)
        print(f'\n✅ {out.name} ({pages} pages)')

    else:
        print('❌ 不支持的输入类型')
        sys.exit(1)


if __name__ == '__main__':
    main()
