'use strict';

(() => {
  function parse(value, {dateOnly = false} = {}) {
    if (typeof value !== 'string') return null;
    const parts = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?)?$/i.exec(value.trim());
    if (!parts || (!dateOnly && parts[4] === undefined)) return null;
    const [, year, month, day, hour = '00', minute = '00', second = '00', fraction = '', offset = '+07:00'] = parts;
    const leap = +year % 4 === 0 && (+year % 100 !== 0 || +year % 400 === 0);
    const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    // Date normalizes impossible days and 24:00; reject them before conversion.
    if (+year < 1 || +month < 1 || +month > 12 || +day < 1 || +day > days[+month - 1]
        || +hour > 23 || +minute > 59 || +second > 59) return null;
    if (offset.toUpperCase() !== 'Z' && (+offset.slice(1, 3) > 23 || +offset.slice(4) > 59)) return null;
    // SQL dates without an offset belong to the monitoring system's Vietnam time.
    const parsed = new Date(`${year}-${month}-${day}T${hour}:${minute}:${second}${fraction}${offset.toUpperCase()}`);
    return Number.isFinite(parsed.getTime()) ? parsed : null;
  }

  if (typeof window !== 'undefined') window.EnvironmentTime = {parse};
  if (typeof module !== 'undefined') module.exports = {parse};
})();
