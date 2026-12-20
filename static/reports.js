'use strict';

(() => {
  const base = location.protocol === 'file:' ? 'http://127.0.0.1:5000' : '';
  const byId = (id) => document.getElementById(id);
  const form = byId('reportForm');
  const period = byId('reportPeriod');
  const create = byId('reportCreate');
  const csv = byId('reportCsv');
  const print = byId('reportPrint');
  const exportContext = byId('reportExportContext');
  const status = byId('reportStatus');
  const history = byId('reportHistory');
  const more = byId('reportHistoryMore');
  let historyOffset = 0;
  let current = null;
  let busy = false;
  const selectedLocation = () => window.EnvironmentLocation.current;
  const scoped = (path) => window.EnvironmentLocation.query(path);
  const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
  const isCount = (value) => Number.isSafeInteger(value) && value >= 0;
  const isReportId = (value) => Number.isSafeInteger(value) && value > 0;
  const isPeriod = (value) => [1, 7, 30].includes(value);
  const hasNumbers = (row, fields) => fields.every((field) => row[field] == null || Number.isFinite(row[field]));

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  const number = (value, digits = 1) => value == null ? '—' : Number(value).toLocaleString('vi-VN', {maximumFractionDigits: digits});
  const date = (value, includeTime = true) => {
    const parsed = window.EnvironmentTime.parse(value, {dateOnly: !includeTime});
    if (!parsed) return '—';
    const zone = {timeZone: 'Asia/Ho_Chi_Minh'};
    return includeTime
      ? parsed.toLocaleString('vi-VN', {...zone, hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric'})
      : parsed.toLocaleDateString('vi-VN', zone);
  };
  const periodLabel = (days) => days === 1 ? '24 giờ' : `${days} ngày`;

  function updateReportSelection() {
    let label = 'Mở hoặc tạo báo cáo để xuất.';
    if (current) {
      label = `Xuất báo cáo #${current.MaBaoCao} · ${periodLabel(current.SoNgay)}`;
      if (!current.TongQuan.SoBanGhi) label += ' · Không có bản ghi để tải CSV.';
    }
    exportContext.textContent = label;
    history.querySelectorAll('[data-report-id]').forEach((button) => {
      const active = Number(button.dataset.reportId) === current?.MaBaoCao;
      button.setAttribute('aria-current', String(active));
      button.parentElement.querySelector('.report-history-current').hidden = !active;
    });
  }

  function setBusy(value) {
    busy = value;
    window.EnvironmentLocation.setBusy('reports', value);
    form.setAttribute('aria-busy', String(value));
    history.setAttribute('aria-busy', String(value));
    create.disabled = value;
    period.disabled = value;
    csv.disabled = value || !current || !current.TongQuan.SoBanGhi;
    print.disabled = value || !current;
    history.querySelectorAll('button').forEach((button) => { button.disabled = value; });
    byId('reportRetry').disabled = value;
    more.disabled = value;
    create.textContent = value ? 'Đang xử lý…' : 'Tạo & lưu báo cáo';
  }

  function showError(message) {
    byId('reportErrorText').textContent = message;
    byId('reportError').hidden = false;
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch(base + path, {...options, signal: controller.signal});
      const result = await response.json();
      if (!response.ok) throw new Error(result?.loi || 'Không đọc được báo cáo.');
      return result;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('Máy chủ chưa phản hồi. Tải lại lịch sử để kiểm tra báo cáo đã được lưu hay chưa.');
      if (error instanceof TypeError) throw new Error('Không kết nối được máy chủ để đọc hoặc lưu báo cáo.');
      if (error instanceof SyntaxError) throw new Error('Máy chủ trả về báo cáo không đúng định dạng. Hãy tải lại lịch sử.');
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  function renderAdvice(id, items) {
    const box = byId(id);
    box.replaceChildren();
    items.forEach((item) => {
      const entry = node('div', undefined, 'report-advice');
      entry.append(node('strong', item.TieuDe), node('p', item.NoiDung), node('small', item.CanCu));
      if (item.MucDo === 'Cao') entry.classList.add('high');
      box.append(entry);
    });
  }

  function validateReport(report, expectedId) {
    const arrays = ['ChiSo', 'QuyHoach', 'XuLySuCo', 'XuHuong', 'CanhBaoTheoLoai', 'CanhBao', 'Nguon', 'DuLieu'];
    if (!isObject(report) || !isObject(report.DiaDiem) || !isObject(report.TongQuan)
        || !isReportId(report.MaBaoCao) || !isPeriod(report.SoNgay)
        || !['SoBanGhi', 'SoCanhBao', 'SoCanhBaoCao', 'SoNguon'].every((key) => isCount(report.TongQuan[key]))
        || !arrays.every((key) => Array.isArray(report[key]) && report[key].every(isObject))
        || !Array.isArray(report.GhiChu) || !report.GhiChu.every((item) => typeof item === 'string')) {
      throw new Error('Báo cáo thiếu nội dung hoặc không đúng định dạng. Hãy chọn bản khác hoặc tải lại lịch sử.');
    }
    if (report.DiaDiem.MaDiaDiem !== selectedLocation().MaDiaDiem) {
      throw new Error('Báo cáo không thuộc địa điểm đang chọn. Hãy tải lại lịch sử.');
    }
    if (expectedId !== undefined && report.MaBaoCao !== expectedId) {
      throw new Error('Mã báo cáo trả về không khớp với báo cáo đã chọn. Hãy tải lại lịch sử.');
    }
    if (!hasNumbers(report.TongQuan, ['TyLeBanGhiCoCanhBao'])
        || !report.ChiSo.every((metric) => isCount(metric.SoBanGhi) && isCount(metric.VuotNguongLuuY)
          && hasNumbers(metric, ['TrungBinh', 'ThapNhat', 'CaoNhat', 'GanNhat', 'ThayDoi', 'TyLeNguongLuuY']))
        || !report.XuHuong.every((bucket) => isCount(bucket.SoBanGhi) && isCount(bucket.SoBanGhiPM25)
          && hasNumbers(bucket, ['TrungBinhPM25', 'CaoNhatPM25']))
        || !report.CanhBaoTheoLoai.every((item) => isCount(item.SoCanhBao) && isCount(item.SoCanhBaoCao))
        || !report.Nguon.every((source) => isCount(source.SoBanGhi))
        || !report.DuLieu.every((row) => hasNumbers(row, ['PM25', 'PM10', 'NhietDo', 'DoAm', 'TiengOn']))) {
      throw new Error('Báo cáo có số liệu không đúng định dạng. Hãy chọn bản khác hoặc tải lại lịch sử.');
    }
  }

  function render(report, expectedId) {
    // Validate before changing either the visible report or the export source.
    validateReport(report, expectedId);
    period.value = String(report.SoNgay);
    byId('reportOutput').hidden = false;
    byId('reportTitle').textContent = `${report.DiaDiem.Ten} · Báo cáo #${report.MaBaoCao} · ${periodLabel(report.SoNgay)}`;
    byId('reportMeta').textContent = `${date(report.TuNgay)} → ${date(report.DenNgay)} · Tạo lúc ${date(report.ThoiGianTao)}`;
    const overview = report.TongQuan;
    byId('reportPriority').textContent = `Ưu tiên trong kỳ: ${overview.MucUuTien}`;
    byId('reportPriority').classList.toggle('high', overview.SoCanhBaoCao > 0);
    byId('reportSummary').textContent = overview.TomTat;
    byId('reportCoverage').textContent = overview.SoBanGhi
      ? `Bản ghi thực tế từ ${date(overview.ThoiGianDau)} đến ${date(overview.ThoiGianCuoi)} · ${overview.SoNguon} nguồn. Khoảng này có thể ngắn hơn kỳ đã chọn.`
      : 'Không có bản ghi môi trường trong kỳ đã chọn.';
    const stats = byId('reportStats');
    stats.replaceChildren();
    [
      ['Bản ghi môi trường', overview.SoBanGhi],
      ['Cảnh báo đã lưu', overview.SoCanhBao],
      ['Cảnh báo mức cao', overview.SoCanhBaoCao],
      ['Bản ghi có cảnh báo', overview.TyLeBanGhiCoCanhBao == null ? '—' : `${number(overview.TyLeBanGhiCoCanhBao)}%`],
    ].forEach(([label, value]) => {
      const card = node('div', undefined, 'report-stat');
      card.append(node('span', label), node('strong', String(value)));
      stats.append(card);
    });

    const metrics = byId('reportMetrics');
    metrics.replaceChildren();
    report.ChiSo.forEach((metric) => {
      const row = node('tr');
      const label = node('th', metric.Ten);
      label.scope = 'row';
      label.append(node('small', metric.DonVi));
      row.append(label);
      let change = 'Chưa đủ dữ liệu';
      if (metric.LoaiDuLieu === 'tong_hop_khu_vuc') change = 'Tổng hợp khu vực';
      else if (metric.ThayDoi != null) change = `${metric.ThayDoi > 0 ? '+' : ''}${number(metric.ThayDoi)}`;
      [
        `${metric.SoBanGhi}/${overview.SoBanGhi}`,
        metric.LoaiDuLieu === 'tong_hop_khu_vuc' ? 'Không tính TB' : number(metric.TrungBinh),
        number(metric.ThapNhat), number(metric.CaoNhat), number(metric.GanNhat), change,
        metric.TyLeNguongLuuY == null ? '—' : `${metric.VuotNguongLuuY}/${metric.SoBanGhi} (${number(metric.TyLeNguongLuuY)}%)`,
      ].forEach((value) => row.append(node('td', value)));
      metrics.append(row);
    });
    renderAdvice('reportPlanning', report.QuyHoach);
    renderAdvice('reportResponse', report.XuLySuCo);

    byId('reportTrendDescription').textContent = report.SoNgay === 1
      ? 'Nhóm theo giờ có bản ghi; không nội suy các khoảng thiếu dữ liệu.'
      : 'Nhóm theo ngày có bản ghi; không nội suy các ngày thiếu dữ liệu.';
    const trend = byId('reportTrend');
    trend.replaceChildren();
    report.XuHuong.forEach((bucket) => {
      const row = node('tr');
      const label = date(bucket.ThoiGian, report.SoNgay === 1);
      [label, `${bucket.SoBanGhiPM25}/${bucket.SoBanGhi}`, number(bucket.TrungBinhPM25), number(bucket.CaoNhatPM25)]
        .forEach((value) => row.append(node('td', value)));
      trend.append(row);
    });
    if (!report.XuHuong.length) {
      const row = node('tr');
      const cell = node('td', 'Chưa có bản ghi trong kỳ.');
      cell.colSpan = 4;
      row.append(cell);
      trend.append(row);
    }

    const summary = byId('reportAlertSummary');
    summary.replaceChildren();
    report.CanhBaoTheoLoai.forEach((item) => {
      const type = item.LoaiCanhBao ?? '—';
      summary.append(node('span', `${type}: ${item.SoCanhBao} cảnh báo · ${item.SoCanhBaoCao} mức cao`));
    });
    if (!report.CanhBaoTheoLoai.length) summary.append(node('p', overview.SoBanGhi ? 'Không có cảnh báo đã lưu gắn với các bản ghi trong kỳ.' : 'Chưa có dữ liệu để đánh giá cảnh báo.'));
    const alerts = byId('reportAlerts');
    alerts.replaceChildren();
    report.CanhBao.slice(0, 10).forEach((alert) => {
      const entry = node('li');
      entry.append(node('strong', `${alert.LoaiCanhBao ?? '—'} · ${alert.MucDo ?? '—'}`),
        node('p', alert.NoiDung), node('small', date(alert.ThoiGian)));
      alerts.append(entry);
    });
    if (report.CanhBao.length > 10) alerts.append(node('li', `Hiển thị 10/${report.CanhBao.length} cảnh báo gần nhất; số liệu tổng hợp tính toàn bộ kỳ.`));
    const notes = byId('reportNotes');
    notes.replaceChildren(...report.GhiChu.map((text) => node('li', text)));
    notes.append(node('li', `Nguồn có trong kỳ: ${report.Nguon.map((source) => `${source.TenNguon} (${source.SoBanGhi} bản ghi)`).join('; ') || 'chưa có'}.`));
    current = report;
    updateReportSelection();
    status.textContent = `Đã lưu báo cáo #${report.MaBaoCao}. Dữ liệu được giữ nguyên theo thời điểm tạo.`;
  }

  async function loadHistory(append = false) {
    const offset = append ? historyOffset : 0;
    const reports = await request(scoped(`/api/baocao?limit=10&offset=${offset}`));
    if (!Array.isArray(reports) || !reports.every((report) => isObject(report)
        && isReportId(report.MaBaoCao) && isPeriod(report.SoNgay)
        && isCount(report.SoBanGhi) && isCount(report.SoCanhBao))
        || new Set(reports.map((report) => report.MaBaoCao)).size !== reports.length) {
      throw new Error('Danh sách báo cáo không đúng định dạng. Các báo cáo đã tải vẫn được giữ.');
    }
    const loaded = new Set(append ? [...history.querySelectorAll('[data-report-id]')]
      .map((button) => Number(button.dataset.reportId)) : []);
    if (!append) history.replaceChildren();
    reports.filter((report) => !loaded.has(report.MaBaoCao)).forEach((report) => {
      const entry = node('div', undefined, 'report-history-item');
      const copy = node('div');
      const marker = node('span', 'Đang xem', 'report-history-current');
      marker.setAttribute('aria-hidden', 'true');
      copy.append(node('strong', `Báo cáo #${report.MaBaoCao} · ${periodLabel(report.SoNgay)}`),
        marker,
        node('p', `${date(report.ThoiGianTao)} · ${report.SoBanGhi} bản ghi · ${report.SoCanhBao} cảnh báo`));
      const open = node('button', 'Mở');
      open.type = 'button';
      open.dataset.reportId = String(report.MaBaoCao);
      open.setAttribute('aria-label', `Mở báo cáo số ${report.MaBaoCao}`);
      open.addEventListener('click', () => openReport(report.MaBaoCao, open));
      entry.append(copy, open);
      history.append(entry);
    });
    if (!reports.length && !append) history.append(node('p', `Chưa có báo cáo đã lưu cho ${selectedLocation().Ten}. Chọn kỳ và bấm Tạo & lưu báo cáo.`, 'report-description'));
    updateReportSelection();
    historyOffset = offset + reports.length;
    more.hidden = reports.length < 10;
    return reports;
  }

  async function openReport(id, button) {
    if (busy) return;
    const trigger = document.activeElement === button ? button : null;
    let focusTarget = byId('reportRetry');
    setBusy(true);
    byId('reportError').hidden = true;
    status.textContent = 'Đang mở báo cáo đã lưu…';
    try {
      render(await request(scoped(`/api/baocao/${id}`)), id);
      focusTarget = byId('reportTitle');
    } catch (error) {
      showError(error.message);
      status.textContent = `Chưa mở được báo cáo #${id}.`
        + (current ? ` Đang hiển thị báo cáo #${current.MaBaoCao}.` : '');
    } finally {
      setBusy(false);
      restoreFocus(focusTarget, trigger);
    }
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const trigger = form.contains(document.activeElement) ? document.activeElement : null;
    await window.EnvironmentLocation.ready;
    if (busy) return;
    const days = Number(period.value);
    let focusTarget = byId('reportRetry');
    setBusy(true);
    byId('reportError').hidden = true;
    status.textContent = 'Đang tổng hợp dữ liệu và lưu báo cáo…';
    try {
      render(await request('/api/baocao', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({days, location: selectedLocation().MaDiaDiem})}));
      focusTarget = byId('reportTitle');
      try { await loadHistory(); }
      catch (error) { showError(`Báo cáo đã lưu, nhưng chưa tải lại được lịch sử: ${error.message}`); }
    } catch (error) {
      showError(error.message);
      status.textContent = current ? `Đang hiển thị báo cáo #${current.MaBaoCao}; chưa xác nhận lưu báo cáo mới.` : 'Chưa tạo được báo cáo.';
    } finally {
      setBusy(false);
      restoreFocus(focusTarget, trigger);
    }
  });

  function csvCell(value) {
    let text = value == null ? '' : String(value);
    // Text source names may come from outside the app; do not execute as formulas.
    if (typeof value === 'string' && /^[=+@\-\t\r]/.test(text)) text = `'${text}`;
    return `"${text.replace(/"/g, '""')}"`;
  }

  csv.addEventListener('click', () => {
    if (!current || busy || !current.TongQuan.SoBanGhi) return;
    const counts = new Map();
    current.CanhBao.forEach((alert) => {
      const count = counts.get(alert.Manguon) || {all: 0, high: 0};
      count.all += 1;
      if (alert.MucDo === 'Cao') count.high += 1;
      counts.set(alert.Manguon, count);
    });
    const rows = [[
      'Mã báo cáo', 'Mã địa điểm', 'Địa điểm', 'Vĩ độ tham chiếu', 'Kinh độ tham chiếu',
      'Kỳ bắt đầu', 'Kỳ kết thúc', 'Mã bản ghi', 'Nguồn', 'Thời gian',
      'PM2.5 (µg/m³)', 'PM10 (µg/m³)', 'Nhiệt độ (°C)', 'Độ ẩm (%)', 'Tiếng ồn tổng hợp (dBA)', 'Số cảnh báo', 'Cảnh báo mức cao',
    ]];
    current.DuLieu.forEach((row) => rows.push([
      current.MaBaoCao, current.DiaDiem.MaDiaDiem, current.DiaDiem.Ten, current.DiaDiem.ViDo, current.DiaDiem.KinhDo,
      current.TuNgay, current.DenNgay, row.Manguon, row.TenNguon, row.ThoiGian,
      row.PM25, row.PM10, row.NhietDo, row.DoAm, row.TiengOn, counts.get(row.Manguon)?.all || 0, counts.get(row.Manguon)?.high || 0,
    ]));
    const blob = new Blob(['\uFEFF' + rows.map((row) => row.map(csvCell).join(',')).join('\r\n')], {type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const link = node('a');
    link.href = url;
    link.download = `bao-cao-${current.DiaDiem.MaDiaDiem}-${current.MaBaoCao}.csv`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  print.addEventListener('click', () => {
    if (current && !busy) window.print();
  });

  function restoreFocus(target, trigger) {
    if (trigger && !byId('reports').hidden
        && (document.activeElement === trigger || document.activeElement === document.body)) {
      target?.focus({preventScroll: true});
      // Let the pending focus scroll and layout update finish before positioning.
      requestAnimationFrame(() => {
        if (document.activeElement === target && !byId('reports').hidden) {
          target.scrollIntoView({block: 'center', behavior: 'instant'});
        }
      });
    }
  }

  async function initialize(changed = false, focusFrom = null) {
    await window.EnvironmentLocation.ready;
    if (busy) return;
    const trigger = document.activeElement === focusFrom ? focusFrom : null;
    let focusTarget = byId('reportRetry');
    if (changed) {
      current = null;
      historyOffset = 0;
      history.replaceChildren();
      more.hidden = true;
      byId('reportOutput').hidden = true;
      updateReportSelection();
    }
    setBusy(true);
    byId('reportError').hidden = true;
    try {
      const reports = await loadHistory();
      if (!current && reports.length) {
        const id = reports[0].MaBaoCao;
        try {
          render(await request(scoped(`/api/baocao/${id}`)), id);
        } catch (error) {
          showError(error.message);
          status.textContent = `Đã tải lịch sử báo cáo. Chưa mở được báo cáo #${id}.`
            + (reports.length > 1 ? ' Hãy chọn một bản khác trong danh sách.' : '');
          return;
        }
      } else if (!current) status.textContent = `${selectedLocation().Ten}: chọn kỳ để tạo và lưu báo cáo đầu tiên.`;
      else status.textContent = `Đã tải ${reports.length} báo cáo đã lưu. Đang hiển thị báo cáo #${current.MaBaoCao}.`;
      focusTarget = history.querySelector('[data-report-id]') || period;
    } catch (error) {
      showError(error.message);
      status.textContent = 'Chưa tải được lịch sử báo cáo.';
    } finally {
      setBusy(false);
      restoreFocus(focusTarget, trigger);
    }
  }
  byId('reportRetry').addEventListener('click', () => initialize(false, byId('reportRetry')));
  document.addEventListener('locationchange', () => initialize(true));
  more.addEventListener('click', async () => {
    if (busy) return;
    const trigger = document.activeElement === more ? more : null;
    const previousCount = history.querySelectorAll('[data-report-id]').length;
    let focusTarget = byId('reportRetry');
    setBusy(true);
    byId('reportError').hidden = true;
    status.textContent = 'Đang tải thêm báo cáo đã lưu…';
    try {
      const reports = await loadHistory(true);
      const buttons = history.querySelectorAll('[data-report-id]');
      focusTarget = buttons[previousCount] || buttons[buttons.length - 1];
      const added = buttons.length - previousCount;
      status.textContent = added
        ? `Đã tải thêm ${added} báo cáo. Đang hiển thị ${buttons.length} báo cáo đã lưu.`
        : reports.length && !more.hidden
          ? `Trang này không có báo cáo mới. Đang hiển thị ${buttons.length} báo cáo đã lưu.`
          : `Đã tải hết ${buttons.length} báo cáo đã lưu.`;
    } catch (error) {
      showError(error.message);
      status.textContent = 'Chưa tải được trang tiếp theo. Các báo cáo đã tải vẫn được giữ.';
    } finally {
      setBusy(false);
      restoreFocus(focusTarget, trigger);
    }
  });
  initialize();
})();
