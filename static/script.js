// JavaScript của Frontend: gọi API backend (app.py), đổ dữ liệu lên giao diện, vẽ biểu đồ Canvas.
'use strict';

// Mở bằng http://localhost:5000 thì gọi cùng địa chỉ; mở thẳng file index.html thì trỏ về backend.
const API_BASE = location.protocol === 'file:' ? 'http://127.0.0.1:5000' : '';
const REFRESH_MS = 10 * 60 * 1000 + 5000;  // backend chỉ gọi API mới sau 10 phút -> thêm 5 giây cho chắc
const SLOW_HINT_MS = 8000;                 // lần đầu backend phải tải dữ liệu tiếng ồn nên có thể chậm
const REQUEST_TIMEOUT_MS = 30000;

// Cấu hình từng thẻ chỉ số: field = tên trường trong DuLieu, alert = LoaiCanhBao backend dùng,
// max = giá trị ứng với thanh tiến trình đầy (chỉ để hiển thị, không phải ngưỡng cảnh báo).
const METRICS = {
  pm25:     { field: 'PM25',    alert: 'PM2.5',    digits: 1, max: 75 },
  pm10:     { field: 'PM10',    alert: 'PM10',     digits: 1, max: 200 },
  temp:     { field: 'NhietDo', alert: 'Nhiệt độ', digits: 1, max: 45 },
  humidity: { field: 'DoAm',    alert: 'Độ ẩm',    digits: 0, max: 100 },
  noise:    { field: 'TiengOn', alert: 'Tiếng ồn', digits: 1, max: 100 },
};

// KetQua (backend) -> mã màu của thẻ AQI
const AQI_LEVELS = {
  'Tốt': 'good', 'Trung bình': 'moderate', 'Kém': 'poor',
  'Xấu': 'bad', 'Rất xấu': 'very-bad', 'Nguy hại': 'hazard',
};

const $ = (selector, root = document) => root.querySelector(selector);
const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const isRowList = (value) => Array.isArray(value) && value.every(isObject);
const invalidData = () => new Error('Máy chủ trả về dữ liệu không đúng định dạng.');
const isReading = (value, field) => Number.isFinite(value)
  && (field === 'NhietDo' || value >= 0) && (field !== 'DoAm' || value <= 100);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// ---------------------------------------------------------------------------
// Gọi API
// ---------------------------------------------------------------------------
async function getJSON(path, signal) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) abort();
  else signal?.addEventListener('abort', abort, {once: true});
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(API_BASE + path, {signal: controller.signal});
    let body = null;
    try { body = await res.json(); }
    catch (err) {
      if (controller.signal.aborted) throw err;
      if (res.ok) throw invalidData();
      // Phản hồi lỗi có thể không phải JSON.
    }
    if (!res.ok) throw new Error((body && body.loi) || `Máy chủ trả về lỗi ${res.status}.`);
    return body;
  } catch (err) {
    if (timedOut) throw new Error('Máy chủ phản hồi quá lâu. Hãy thử cập nhật lại.');
    if (err instanceof TypeError) throw new Error('Không kết nối được máy chủ. Hãy kiểm tra app.py đang chạy tại http://localhost:5000.');
    throw err;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

// ---------------------------------------------------------------------------
// Định dạng
// ---------------------------------------------------------------------------
const vietnamDate = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});

function formatNumber(value, digits) {
  return value === null || value === undefined ? '—' : Number(value).toFixed(digits);
}

function parseDate(iso) {
  return window.EnvironmentTime.parse(iso);
}

function dateParts(iso) {
  const d = parseDate(iso);
  return d ? Object.fromEntries(vietnamDate.formatToParts(d).map(({type, value}) => [type, value])) : null;
}

function formatFull(iso) {          // 17:30, 27/09/2026
  const d = dateParts(iso);
  return d ? `${d.hour}:${d.minute}, ${d.day}/${d.month}/${d.year}` : '—';
}

function formatShort(iso) {         // 27/09 17:30
  const d = dateParts(iso);
  return d ? `${d.day}/${d.month} ${d.hour}:${d.minute}` : '—';
}

function formatClock(iso) {         // 17:30
  const d = dateParts(iso);
  return d ? `${d.hour}:${d.minute}` : '—';
}

// ---------------------------------------------------------------------------
// Trạng thái chung
// ---------------------------------------------------------------------------
function setStatus(state, text) {   // state: loading | ok | error
  const pill = $('#statusPill');
  pill.classList.remove('loading', 'ok', 'error');
  pill.classList.add(state);
  $('#statusText').textContent = text;
}

function showError(message) {
  $('#errorText').textContent = message;
  $('#errorBox').hidden = false;
}

function hideError() {
  $('#errorBox').hidden = true;
}

// ---------------------------------------------------------------------------
// Dữ liệu hiện tại (/api/capnhat)
// ---------------------------------------------------------------------------
function validateLocation(identifier) {
  if (identifier !== window.EnvironmentLocation.current.MaDiaDiem) {
    throw new Error('Số liệu trả về không thuộc địa điểm đang chọn. Hãy thử cập nhật lại.');
  }
}

function renderCurrent(result) {
  if (!isObject(result) || !isObject(result.DuLieu)
      || (result.CanhBao != null && !isRowList(result.CanhBao))
      || (result.PhanTich != null && !isObject(result.PhanTich))) throw invalidData();
  if (result.DiaDiem !== undefined) {
    if (!isObject(result.DiaDiem) || typeof result.DiaDiem.MaDiaDiem !== 'string') throw invalidData();
    validateLocation(result.DiaDiem.MaDiaDiem);
  }
  const data = result.DuLieu;
  // Reject broken readings before replacing any part of the previous snapshot.
  const fields = ['US_AQI', ...Object.values(METRICS).map((cfg) => cfg.field)];
  if (fields.some((field) => data[field] != null && !isReading(data[field], field))) throw invalidData();

  $('#lastUpdate').textContent = formatFull(result.ThoiGian);

  // Mức cảnh báo theo từng chỉ số, lấy từ danh sách CanhBao của backend
  const levels = {};
  (result.CanhBao || []).forEach((a) => {
    if (a.MucDo === 'Cao') levels[a.LoaiCanhBao] = 'danger';
    else if (levels[a.LoaiCanhBao] !== 'danger') levels[a.LoaiCanhBao] = 'warning';
  });

  Object.entries(METRICS).forEach(([key, cfg]) => {
    const card = $(`[data-metric="${key}"]`);
    if (!card) return;
    const value = data[cfg.field];
    const badge = $('[data-role="badge"]', card);
    const bar = $('[data-role="bar"]', card);

    $('[data-role="value"]', card).textContent = formatNumber(value, cfg.digits);
    bar.style.width = value === null || value === undefined
      ? '0%'
      : `${Math.min(Math.max((value / cfg.max) * 100, 0), 100)}%`;

    if (value === null || value === undefined) {
      badge.className = 'muted';
      badge.textContent = 'Chưa có dữ liệu';
    } else if (levels[cfg.alert] === 'danger') {
      badge.className = 'danger';
      badge.textContent = 'Nguy hiểm';
    } else if (levels[cfg.alert] === 'warning') {
      badge.className = 'warning';
      badge.textContent = 'Theo dõi';
    } else {
      badge.className = 'normal';
      badge.textContent = 'Bình thường';
    }
  });

  renderAnalysis(result.PhanTich, data.US_AQI);
  renderPrediction(result.DuDoanRF);
  const noise = data.TiengOn_ChiTiet;
  $('#noiseSourceNote').textContent = noise
    ? `Tổng hợp quanh ${noise.KhuVuc || result.DiaDiem?.Ten || 'khu vực'}; không đo trực tiếp.${noise.DoGanNhat ? ` Lượt đo gần nhất trong nguồn: ${formatFull(noise.DoGanNhat)}.` : ''}`
    : 'Chưa có dữ liệu NoiseCapture phù hợp tại địa điểm này.';
}

function renderAnalysis(analysis, aqi) {
  const card = $('#aqiCard');
  const hasAqi = aqi !== null && aqi !== undefined;
  if (!hasAqi) analysis = null;
  const level = analysis ? AQI_LEVELS[analysis.KetQua] : null;

  if (level) card.dataset.level = level; else delete card.dataset.level;
  $('#aqiValue').textContent = hasAqi ? Math.round(aqi) : '—';
  $('#aqiBar').style.width = hasAqi ? `${Math.min((aqi / 300) * 100, 100)}%` : '0%';

  if (!analysis) {
    $('#aqiStatus').textContent = hasAqi ? 'Chưa có phân tích' : 'Chưa có dữ liệu';
    $('#aqiNote').textContent = hasAqi
      ? 'Nguồn chưa trả về phân tích cho số liệu này.' : 'Chưa có dữ liệu chất lượng không khí.';
    $('#aiTitle').textContent = 'Chưa có tư vấn';
    $('#aiSummary').textContent = hasAqi
      ? 'Nguồn chưa trả về phân tích cho số liệu này.' : 'Chưa có dữ liệu để đưa ra gợi ý.';
    $('#aiAdvice').textContent = '';
    $('#aiBox').classList.remove('filled');
    return;
  }

  $('#aqiStatus').textContent = analysis.KetQua;
  $('#aqiNote').textContent = analysis.NhanXet;
  $('#aiTitle').textContent = `Chất lượng không khí: ${analysis.KetQua}`;
  $('#aiSummary').textContent = analysis.NhanXet;
  $('#aiAdvice').textContent = analysis.KhuyenNghi;
  $('#aiBox').classList.add('filled');
}

function renderPrediction(prediction) {
  const air = $('#rfAir');
  const noise = $('#rfNoise');
  const status = $('#rfStatus');
  if (prediction && prediction.TrangThai === 'ok') {
    air.textContent = prediction.ChatLuongKhongKhi;
    noise.textContent = prediction.MucTiengOn;
    status.textContent = 'Phân loại từ 5 chỉ số môi trường hiện tại.';
    return;
  }
  air.textContent = '—';
  noise.textContent = '—';
  status.textContent = prediction && prediction.TrangThai === 'thieu_du_lieu'
    ? 'Chưa đủ 5 chỉ số (gồm tiếng ồn) để chạy mô hình.'
    : 'Chưa tải được mô hình dự đoán.';
}

function renderCurrentFailed() {
  $('#aqiStatus').textContent = 'Chưa có dữ liệu';
  $('#aqiNote').textContent = 'Chưa lấy được dữ liệu chất lượng không khí.';
  $('#aiTitle').textContent = 'Chưa có tư vấn';
  $('#aiSummary').textContent = 'Chưa lấy được dữ liệu để đưa ra gợi ý.';
  $('#aiAdvice').textContent = '';
  $('#aiBox').classList.remove('filled');
  renderPrediction(null);
}

// ---------------------------------------------------------------------------
// Biểu đồ xu hướng PM2.5 (/api/dulieu/lichsu)
// ---------------------------------------------------------------------------
const canvas = $('#trendCanvas');
let trendPoints = [];               // [{ v: giá trị PM2.5, t: thời gian }]

function trendTimestamp(value) {
  return typeof value === 'string' && value.trim() ? parseDate(value) : null;
}

function renderTrend(rows) {
  if (!isRowList(rows)) throw invalidData();
  rows.forEach((row) => {
    if (row.MaDiaDiem !== undefined) validateLocation(row.MaDiaDiem);
  });
  trendPoints = rows
    .filter((r) => isReading(r.PM25, 'PM25'))
    .map((r) => ({ v: r.PM25, t: r.ThoiGian }));

  const n = trendPoints.length;
  const last = n ? trendPoints[n - 1].v : null;

  $('#trendValue').textContent = formatNumber(last, 1);
  $('#trendLabel').textContent = describeTrend(trendPoints);
  const latest = trendPoints[n - 1];
  $('#trendTime').textContent = !latest ? 'Chưa có bản ghi PM2.5.'
    : trendTimestamp(latest.t) ? `Bản ghi gần nhất: ${formatFull(latest.t)}`
    : 'Bản ghi gần nhất chưa có thời gian hợp lệ.';

  // Nhãn thời gian: tối đa 5 mốc, lấy từ dữ liệu thật
  const labels = $('#chartLabels');
  labels.replaceChildren();
  if (n) {
    const count = Math.min(5, n);
    const indexes = new Set(Array.from({ length: count }, (_, i) => Math.round((i * (n - 1)) / Math.max(count - 1, 1))));
    [...indexes].forEach((idx) => {
      const stamp = trendPoints[idx].t;
      const date = dateParts(stamp);
      if (!date) {
        const unknown = el('span', '', '—');
        unknown.setAttribute('aria-label', 'Chưa rõ thời gian');
        unknown.dataset.pointIndex = idx;
        labels.append(unknown);
        return;
      }
      const marker = el('time');
      marker.dataset.pointIndex = idx;
      marker.dateTime = stamp;
      marker.title = formatFull(stamp);
      marker.setAttribute('aria-label', marker.title);
      marker.append(el('span', '', formatClock(stamp)),
        el('small', '', `${date.day}/${date.month}`));
      labels.append(marker);
    });
  }

  drawTrend();
}

function describeTrend(points) {
  if (points.length < 2) return 'Chưa đủ dữ liệu';
  const first = points[0].v;
  const last = points[points.length - 1].v;
  const threshold = Math.max(3, first * 0.15);
  if (last - first > threshold) return 'Đang tăng';
  if (first - last > threshold) return 'Đang giảm';
  return 'Dao động nhẹ';
}

function drawTrend() {
  if (!canvas || !canvas.getClientRects().length) return;
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(rect.width, 1);
  const height = Math.max(rect.height, 1);

  canvas.width = width * dpr;
  canvas.height = height * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  const values = trendPoints.map((point) => point.v);
  const upper = Math.max(10, Math.max(0, ...values) * 1.08);
  const rawStep = Math.max(10, upper / 6);
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const ratio = rawStep / magnitude;
  const step = (ratio <= 1 ? 1 : ratio <= 2 ? 2 : ratio <= 5 ? 5 : 10) * magnitude;
  const max = Math.ceil(upper / step) * step;
  ctx.font = '10px Inter, Arial, sans-serif';
  const pad = { top: 24, right: 12, bottom: 14,
    left: Math.max(36, Math.ceil(ctx.measureText(max.toLocaleString('vi-VN')).width) + 14) };
  const chartW = width - pad.left - pad.right;
  const chartH = height - pad.top - pad.bottom;
  const pointX = (index) => pad.left + chartW * (values.length === 1 ? .5 : index / (values.length - 1));
  for (const label of $('#chartLabels').children) {
    label.style.left = `${pointX(Number(label.dataset.pointIndex))}px`;
  }
  const description = trendPoints.length
    ? `Biểu đồ xu hướng PM2.5 gồm ${trendPoints.length} bản ghi, gần nhất là ${formatNumber(values[values.length - 1], 1)} µg/m³. ${$('#trendTime').textContent}`
    : 'Biểu đồ xu hướng PM2.5, chưa có dữ liệu';
  canvas.setAttribute('aria-label', `${description}. Trục dọc từ 0 đến ${max} µg/m³, mỗi mốc ${step} µg/m³.`);

  // Các đường lưới và nhãn dùng chung thang đo bắt đầu từ 0.
  ctx.fillStyle = '#8a96a3';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText('µg/m³', 0, 8);
  ctx.textAlign = 'right';
  ctx.lineWidth = 1;
  for (let tick = 0; tick <= max; tick += step) {
    const y = pad.top + chartH - (tick / max) * chartH;
    ctx.fillText(tick.toLocaleString('vi-VN'), pad.left - 9, y);
    ctx.strokeStyle = tick === 0 ? '#dce4e1' : '#edf1ef';
    ctx.beginPath();
    ctx.moveTo(pad.left - 3, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
  }
  ctx.strokeStyle = '#dce4e1';
  ctx.beginPath();
  ctx.moveTo(pad.left, pad.top);
  ctx.lineTo(pad.left, pad.top + chartH);
  ctx.stroke();

  if (!trendPoints.length) {
    ctx.fillStyle = '#8a96a3';
    ctx.font = '13px Inter, Arial, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('Chưa có dữ liệu lịch sử', pad.left + chartW / 2, pad.top + chartH / 2);
    return;
  }

  const points = values.map((value, i) => ({
    x: pointX(i),
    y: pad.top + chartH - (value / max) * chartH,
  }));

  // Gradient vùng dưới biểu đồ
  const gradient = ctx.createLinearGradient(0, pad.top, 0, height);
  gradient.addColorStop(0, 'rgba(23,107,72,.22)');
  gradient.addColorStop(1, 'rgba(23,107,72,0)');

  ctx.beginPath();
  ctx.moveTo(points[0].x, height - pad.bottom);
  points.forEach((p) => ctx.lineTo(p.x, p.y));
  ctx.lineTo(points[points.length - 1].x, height - pad.bottom);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();

  // Đường biểu diễn
  ctx.beginPath();
  points.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.strokeStyle = '#176b48';
  ctx.lineWidth = 3;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.stroke();

  // Nút tròn trên biểu đồ
  points.forEach((p, i) => {
    ctx.beginPath();
    ctx.arc(p.x, p.y, i === points.length - 1 ? 5 : 3.5, 0, Math.PI * 2);
    ctx.fillStyle = '#fff';
    ctx.fill();
    ctx.strokeStyle = '#176b48';
    ctx.lineWidth = 2;
    ctx.stroke();
  });
}

function renderTrendFailed() {
  trendPoints = [];
  $('#trendValue').textContent = '—';
  $('#trendLabel').textContent = 'Không tải được lịch sử';
  $('#trendTime').textContent = 'Chưa tải được lịch sử PM2.5.';
  $('#chartLabels').replaceChildren();
  drawTrend();
}

// ---------------------------------------------------------------------------
// Lịch sử cảnh báo (/api/canhbao)
// ---------------------------------------------------------------------------
function historyItem(kind, icon, title, text, time) {
  const item = el('div', 'history-item');
  const body = el('div');
  body.append(el('strong', '', title), el('p', '', text));
  item.append(el('div', `history-icon ${kind}`, icon), body);
  if (time) {
    const t = el('time', '', time);
    item.append(t);
  }
  return item;
}

function updateAlertState(status, count = 0) {
  const box = $('#warningHistory');
  box.dataset.alertStatus = status;
  box.dataset.alertCount = String(count);
  document.dispatchEvent(new CustomEvent('alertschanged', {detail: {status, count}}));
}

function renderAlertsLoading() {
  const box = $('#warningHistory');
  if (box.contains(document.activeElement) && document.activeElement !== box) {
    box.focus({preventScroll: true});
  }
  updateAlertState('loading');
  box.replaceChildren(el('p', 'notification-empty', 'Đang tải lịch sử cảnh báo…'));
}

function renderAlerts(list) {
  if (!isRowList(list)) throw invalidData();
  const box = $('#warningHistory');
  box.replaceChildren();

  if (!list.length) {
    box.append(historyItem('normal', '✓', 'Chưa có cảnh báo đã lưu', 'Chưa ghi nhận cảnh báo cho địa điểm đang chọn.'));
  } else {
    list.forEach((a) => {
      const high = a.MucDo === 'Cao';
      box.append(historyItem(
        high ? 'danger' : 'warning',
        '!',
        `${a.LoaiCanhBao} ${high ? 'ở mức nguy hiểm' : 'cần theo dõi'}`,
        a.NoiDung,
        formatShort(a.ThoiGian),
      ));
    });
  }
  updateAlertState('ready', list.length);
}

function renderAlertsFailed(message) {
  const item = historyItem('warning', '!', 'Không tải được lịch sử cảnh báo', message);
  const retry = el('button', 'map-button notification-retry', 'Thử lại');
  retry.type = 'button';
  retry.setAttribute('aria-label', 'Thử lại tải lịch sử cảnh báo');
  retry.addEventListener('click', retryAlertHistory);
  item.append(retry);
  $('#warningHistory').replaceChildren(item);
  updateAlertState('error');
}

function getAlertHistory(identifier, signal) {
  return getJSON(window.EnvironmentLocation.query('/api/canhbao?limit=8', identifier), signal);
}

async function retryAlertHistory() {
  if (loading || activeAlertRetry) return;
  const identifier = window.EnvironmentLocation.current.MaDiaDiem;
  const controller = new AbortController();
  activeAlertRetry = controller;
  const isCurrent = () => !controller.signal.aborted && identifier === window.EnvironmentLocation.current.MaDiaDiem;

  renderAlertsLoading();
  try {
    const list = await getAlertHistory(identifier, controller.signal);
    if (isCurrent()) renderAlerts(list);
  } catch (error) {
    if (isCurrent()) renderAlertsFailed(error.message);
  } finally {
    if (activeAlertRetry === controller) activeAlertRetry = null;
  }
  if (isCurrent()) renderRefreshStatus();
}

// ---------------------------------------------------------------------------
// Luồng chính
// ---------------------------------------------------------------------------
let loading = false;
let hasCurrentData = false;         // đã từng lấy được dữ liệu hiện tại chưa (để giữ số cũ nếu lần sau lỗi)
let refreshVersion = 0;
let activeRefresh = null;
let activeAlertRetry = null;
let lastRefreshChecks;

function renderRefreshStatus() {
  if (!lastRefreshChecks.currentOk) {
    setStatus('error', 'Chưa lấy được dữ liệu mới');
    return;
  }
  const failedSections = [];
  if (!lastRefreshChecks.trendOk) failedSections.push('lịch sử PM2.5');
  if ($('#warningHistory').dataset.alertStatus === 'error') failedSections.push('lịch sử cảnh báo');
  if (failedSections.length) {
    setStatus('error', 'Chưa tải đủ dữ liệu');
    showError(`Đã tải chỉ số hiện tại, nhưng chưa tải được ${failedSections.join(' và ')}. Hãy thử cập nhật lại.`);
  } else {
    setStatus('ok', 'Hệ thống hoạt động');
    hideError();
  }
}

async function loadAll(changed = false) {
  await window.EnvironmentLocation.ready;
  if (loading && !changed) return;
  activeAlertRetry?.abort();
  activeAlertRetry = null;
  if (changed) {
    activeRefresh?.abort();
    hasCurrentData = false;
    renderCurrent({DuLieu: {}});
    renderCurrentFailed();
    renderTrendFailed();
    hideError();
  }
  if (changed || $('#warningHistory').dataset.alertStatus === 'error') renderAlertsLoading();
  const version = ++refreshVersion;
  const identifier = window.EnvironmentLocation.current.MaDiaDiem;
  const controller = new AbortController();
  activeRefresh = controller;
  loading = true;
  $('#mainContent').setAttribute('aria-busy', 'true');
  setStatus('loading', 'Đang tải dữ liệu…');
  const slowTimer = setTimeout(
    () => { if (version === refreshVersion) setStatus('loading', 'Đang lấy dữ liệu cho địa điểm đã chọn…'); },
    SLOW_HINT_MS,
  );

  // 1) Gọi /api/capnhat trước để backend lưu bản ghi + cảnh báo mới vào DB
  let currentOk = true;
  try {
    const result = await getJSON(window.EnvironmentLocation.query('/api/capnhat', identifier), controller.signal);
    if (version !== refreshVersion) { clearTimeout(slowTimer); return; }
    renderCurrent(result);
    hasCurrentData = true;
    hideError();
  } catch (err) {
    if (version !== refreshVersion) { clearTimeout(slowTimer); return; }
    currentOk = false;
    if (!hasCurrentData) renderCurrentFailed();
    showError(err.message);
  }

  // 2) Sau đó đọc lịch sử và cảnh báo từ DB (hai phần độc lập, lỗi phần nào hiện phần đó)
  const [history, alerts] = await Promise.allSettled([
    getJSON(window.EnvironmentLocation.query('/api/dulieu/lichsu?limit=12', identifier), controller.signal),
    getAlertHistory(identifier, controller.signal),
  ]);
  if (version !== refreshVersion) { clearTimeout(slowTimer); return; }
  let trendOk = true;
  try {
    if (history.status === 'rejected') throw history.reason;
    renderTrend(history.value);
  } catch (error) {
    renderTrendFailed();
    trendOk = false;
  }
  try {
    if (alerts.status === 'rejected') throw alerts.reason;
    renderAlerts(alerts.value);
  } catch (error) {
    renderAlertsFailed(error.message);
  }

  clearTimeout(slowTimer);
  lastRefreshChecks = {currentOk, trendOk};
  renderRefreshStatus();
  $('#mainContent').setAttribute('aria-busy', 'false');
  loading = false;
}

$('#retryBtn').addEventListener('click', () => loadAll());
document.addEventListener('locationchange', () => loadAll(true));

// Xử lý resize màn hình
let resizeTimer;
window.addEventListener('resize', () => {
  cancelAnimationFrame(resizeTimer);
  resizeTimer = requestAnimationFrame(drawTrend);
});

loadAll();
setInterval(loadAll, REFRESH_MS);
