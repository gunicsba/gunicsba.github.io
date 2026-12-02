// ==UserScript==
// @name         e-kérelem shape-zip downloader
// @namespace    https://gunicsba.github.io/
// @version      0.4
// @description  Elkapja az egységes kérelem (e-kerelem.mvh.allamkincstar.gov.hu) térképnézetének tábláit, és EOV shape-zip fájlba menti őket.
// @match        https://e-kerelem.mvh.allamkincstar.gov.hu/enter/webform/mekir/sajatadat/BizonylatElovalasztoMekirSajatAdat.xhtml*
// @run-at       document-start
// @grant        none
// @license      WTFPL
// ==/UserScript==

(function () {
  'use strict';

  // The map dialog (PF('MekirVvMap')) gets its features from a JSF partial-response:
  //   PF('MekirVvMap').addFeatureToVectorLayer('tter','POLYGON ((y x, ...))','','1', '');
  //   PF('MekirVvMap').setLayerFeatureProperty('tter','1',{"head":{"Sorszám":"1"},"label":"1"});
  // Coordinates are EOV (easting northing), the same as https://gunicsba.github.io/ekerelem.html parses.
  const MARKER = 'addFeatureToVectorLayer';
  const CONVERTER_URL = 'https://gunicsba.github.io/shape_kml.html';

  const PRJ_EOV = 'PROJCS["HD72_EOV",GEOGCS["GCS_HD72",DATUM["D_Hungarian_1972",SPHEROID["GRS_1967",6378160,298.247167427]],PRIMEM["Greenwich",0],UNIT["Degree",0.017453292519943295]],PROJECTION["Hotine_Oblique_Mercator_Azimuth_Center"],PARAMETER["latitude_of_center",47.14439372222222],PARAMETER["longitude_of_center",19.04857177777778],PARAMETER["azimuth",90],PARAMETER["scale_factor",0.99993],PARAMETER["false_easting",650000],PARAMETER["false_northing",200000],UNIT["Meter",1]]';

  // Vector layers of the map widget. 'tter' holds the claimed fields (táblák).
  const LAYER_NAMES = {
    tter: 'tablak'
  };

  // Collected parcels, keyed by layer + geometry, so repeated views don't duplicate.
  const collected = new Map();

  let statusEl;
  let countEl;
  let keepInput;
  let onlyFieldsInput;
  let yearInput;
  let downloadButton;
  let host;

  function createEl(tag, props = {}, style = {}) {
    const el = document.createElement(tag);
    Object.assign(el, props);
    Object.assign(el.style, style);
    return el;
  }

  function setStatus(msg, isError = false) {
    if (!statusEl) return;

    statusEl.textContent = msg;
    statusEl.style.color = isError ? '#fca5a5' : '#86efac';
  }

  // ----------------------------------------------------
  // Response parsing
  // ----------------------------------------------------

  const NUM = '-?\\d+(?:\\.\\d+)?(?:[eE][-+]?\\d+)?';
  const POINT_RE = new RegExp(`(${NUM})\\s+(${NUM})(?:\\s+${NUM})*`, 'g');

  // WKT POLYGON / MULTIPOLYGON -> array of polygons (each an array of rings).
  function parseWkt(wkt) {
    const m = /^\s*(MULTIPOLYGON|POLYGON)\s*(?:ZM|Z|M)?\s*(\(.*\))\s*$/is.exec(wkt);

    if (!m) return [];

    const json = m[2]
      .replace(POINT_RE, '[$1,$2]')
      .replace(/\(/g, '[')
      .replace(/\)/g, ']');

    let coords;
    try {
      coords = JSON.parse(json);
    } catch {
      return [];
    }

    const polygons = m[1].toUpperCase() === 'POLYGON' ? [coords] : coords;

    return polygons.filter(p => Array.isArray(p) && p.length && p[0].length >= 3);
  }

  function parseProperties(text) {
    const props = new Map();
    const re = /setLayerFeatureProperty\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*(\{.*?\})\s*\)\s*;/gs;
    let m;

    while ((m = re.exec(text)) !== null) {
      try {
        props.set(`${m[1]}#${m[2]}`, JSON.parse(m[3]));
      } catch {}
    }

    return props;
  }

  function parseFeatures(text) {
    const props = parseProperties(text);
    const parcels = [];
    let skipped = 0;

    const re = /addFeatureToVectorLayer\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'([^']*)'/g;
    let m;

    while ((m = re.exec(text)) !== null) {
      const [, layer, wkt, , id] = m;
      const polygons = parseWkt(wkt);

      // Points (e.g. electricity poles) and lines are left out, as in ekerelem.html.
      if (!polygons.length) {
        skipped++;
        continue;
      }

      const prop = props.get(`${layer}#${id}`) || {};
      const head = prop.head && typeof prop.head === 'object' ? prop.head : {};

      parcels.push({
        key: `${layer}#${wkt}`,
        layer,
        id,
        label: String(prop.label ?? ''),
        sorszam: String(head['Sorszám'] ?? head.Sorszam ?? id),
        adatok: Object.keys(head).length ? JSON.stringify(head) : '',
        polygons
      });
    }

    return { parcels, skipped };
  }

  function handleText(text) {
    if (typeof text !== 'string' || !text.includes(MARKER)) return;

    const { parcels, skipped } = parseFeatures(text);

    if (!parcels.length) return;

    if (!keepInput || !keepInput.checked) {
      collected.clear();
    }

    for (const parcel of parcels) {
      collected.set(parcel.key, parcel);
    }

    const perLayer = {};
    for (const p of parcels) perLayer[p.layer] = (perLayer[p.layer] || 0) + 1;
    const summary = Object.entries(perLayer).map(([l, n]) => `${l}: ${n}`).join(', ');

    ensurePanel();
    updateCount();
    setStatus(
      `${parcels.length} poligon elkapva (${summary})` +
      (skipped ? ` – ${skipped} pont/vonal kihagyva` : '')
    );
  }

  // ----------------------------------------------------
  // Network hooks (read-only, the site does the requests)
  // ----------------------------------------------------

  function xhrText(xhr) {
    try {
      if (xhr.responseType === '' || xhr.responseType === 'text') return xhr.responseText;
      if (xhr.responseType === 'document' && xhr.responseXML) {
        return new XMLSerializer().serializeToString(xhr.responseXML);
      }
      if (typeof xhr.response === 'string') return xhr.response;
    } catch {}

    return '';
  }

  function hookFetch() {
    const originalFetch = window.fetch;

    if (!originalFetch) return;

    window.fetch = function (...args) {
      const promise = originalFetch.apply(this, args);

      promise
        .then(res => res.clone().text())
        .then(handleText)
        .catch(() => {});

      return promise;
    };
  }

  function hookXhr() {
    const originalSend = XMLHttpRequest.prototype.send;

    XMLHttpRequest.prototype.send = function (...args) {
      try {
        this.addEventListener('load', () => {
          try {
            handleText(xhrText(this));
          } catch {}
        });
      } catch {}

      return originalSend.apply(this, args);
    };
  }

  // A full page load may carry the features in an inline script instead of an AJAX answer.
  function scanInlineScripts() {
    for (const script of document.scripts) {
      if (!script.src) handleText(script.textContent);
    }
  }

  // ----------------------------------------------------
  // Geometry helpers
  // ----------------------------------------------------

  function signedArea(ring) {
    let sum = 0;

    for (let i = 0; i < ring.length - 1; i++) {
      sum += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
    }

    return sum / 2;
  }

  function closeRing(ring) {
    const first = ring[0];
    const last = ring[ring.length - 1];

    if (first[0] === last[0] && first[1] === last[1]) return ring;

    return [...ring, first];
  }

  // Shapefile wants outer rings clockwise, holes counter-clockwise.
  function orientRing(ring, outer) {
    const closed = closeRing(ring);
    const clockwise = signedArea(closed) < 0;

    return clockwise === outer ? closed : closed.slice().reverse();
  }

  function parcelRings(parcel) {
    const rings = [];

    for (const polygon of parcel.polygons) {
      polygon.forEach((ring, i) => {
        if (ring.length >= 3) rings.push(orientRing(ring, i === 0));
      });
    }

    return rings;
  }

  function parcelArea(parcel) {
    let area = 0;

    for (const polygon of parcel.polygons) {
      polygon.forEach((ring, i) => {
        const a = Math.abs(signedArea(closeRing(ring)));
        area += i === 0 ? a : -a;
      });
    }

    return area;
  }

  function ringsBbox(rings) {
    const box = [Infinity, Infinity, -Infinity, -Infinity];

    for (const ring of rings) {
      for (const [x, y] of ring) {
        box[0] = Math.min(box[0], x);
        box[1] = Math.min(box[1], y);
        box[2] = Math.max(box[2], x);
        box[3] = Math.max(box[3], y);
      }
    }

    return box;
  }

  // ----------------------------------------------------
  // Shapefile writer (Polygon, type 5)
  // ----------------------------------------------------

  function buildShpShx(parcels) {
    const records = parcels.map(parcelRings);

    const contentBytes = records.map(rings => {
      const points = rings.reduce((n, r) => n + r.length, 0);
      return 44 + 4 * rings.length + 16 * points;
    });

    const shpLength = 100 + contentBytes.reduce((n, b) => n + 8 + b, 0);
    const shxLength = 100 + 8 * records.length;

    const shp = new DataView(new ArrayBuffer(shpLength));
    const shx = new DataView(new ArrayBuffer(shxLength));

    const allBox = ringsBbox(records.flat());

    for (const [view, length] of [[shp, shpLength], [shx, shxLength]]) {
      view.setInt32(0, 9994, false);
      view.setInt32(24, length / 2, false);
      view.setInt32(28, 1000, true);
      view.setInt32(32, 5, true);
      allBox.forEach((v, i) => view.setFloat64(36 + i * 8, v, true));
    }

    let offset = 100;

    records.forEach((rings, i) => {
      const box = ringsBbox(rings);
      const points = rings.reduce((n, r) => n + r.length, 0);

      shx.setInt32(100 + i * 8, offset / 2, false);
      shx.setInt32(104 + i * 8, contentBytes[i] / 2, false);

      shp.setInt32(offset, i + 1, false);
      shp.setInt32(offset + 4, contentBytes[i] / 2, false);
      offset += 8;

      shp.setInt32(offset, 5, true);
      box.forEach((v, j) => shp.setFloat64(offset + 4 + j * 8, v, true));
      shp.setInt32(offset + 36, rings.length, true);
      shp.setInt32(offset + 40, points, true);
      offset += 44;

      let start = 0;
      for (const ring of rings) {
        shp.setInt32(offset, start, true);
        offset += 4;
        start += ring.length;
      }

      for (const ring of rings) {
        for (const [x, y] of ring) {
          shp.setFloat64(offset, x, true);
          shp.setFloat64(offset + 8, y, true);
          offset += 16;
        }
      }
    });

    return {
      shp: new Uint8Array(shp.buffer),
      shx: new Uint8Array(shx.buffer)
    };
  }

  // ----------------------------------------------------
  // DBF writer (dBase III, UTF-8 text + .cpg)
  // ----------------------------------------------------

  // telepules + hrsz are the fields shape_kml.html shows (and names the KML placemarks after):
  // "e-kérelem 2026 - 1_2026_3.54ha".
  const DBF_FIELDS = [
    { name: 'telepules', type: 'C', length: 30, value: () => `e-kérelem ${currentYear()}` },
    { name: 'hrsz', type: 'C', length: 60, value: parcelName },
    { name: 'sorszam', type: 'C', length: 20, value: p => p.sorszam },
    { name: 'nev', type: 'C', length: 60, value: parcelName },
    { name: 'ev', type: 'C', length: 4, value: () => currentYear() },
    { name: 'terulet_m2', type: 'N', length: 14, decimals: 1, value: p => parcelArea(p) },
    { name: 'terulet_ha', type: 'N', length: 12, decimals: 4, value: p => parcelArea(p) / 10000 },
    { name: 'reteg', type: 'C', length: 20, value: p => p.layer },
    { name: 'feature_id', type: 'C', length: 40, value: p => p.id },
    { name: 'adatok', type: 'C', length: 254, value: p => p.adatok }
  ];

  const encoder = new TextEncoder();

  function currentYear() {
    const year = String(yearInput?.value ?? '').trim();

    return /^\d{4}$/.test(year) ? year : String(new Date().getFullYear());
  }

  // Name: sorszám_év_méret (e.g. 1_2026_3.54ha). The map answer carries no block id.
  function parcelName(parcel) {
    const ha = (parcelArea(parcel) / 10000).toFixed(2);

    return `${parcel.sorszam}_${currentYear()}_${ha}ha`;
  }

  // Truncate to a byte length without cutting a UTF-8 sequence in half.
  function utf8Fit(text, maxBytes) {
    let bytes = encoder.encode(text);

    if (bytes.length <= maxBytes) return bytes;

    let end = maxBytes;
    while (end > 0 && (bytes[end] & 0xc0) === 0x80) end--;

    return bytes.slice(0, end);
  }

  function buildDbf(parcels) {
    const headerSize = 32 + 32 * DBF_FIELDS.length + 1;
    const recordSize = 1 + DBF_FIELDS.reduce((n, f) => n + f.length, 0);
    const out = new Uint8Array(headerSize + recordSize * parcels.length + 1);
    const view = new DataView(out.buffer);
    const now = new Date();

    out[0] = 0x03;
    out[1] = now.getFullYear() - 1900;
    out[2] = now.getMonth() + 1;
    out[3] = now.getDate();
    view.setUint32(4, parcels.length, true);
    view.setUint16(8, headerSize, true);
    view.setUint16(10, recordSize, true);

    DBF_FIELDS.forEach((field, i) => {
      const base = 32 + i * 32;
      out.set(encoder.encode(field.name), base);
      out[base + 11] = field.type.charCodeAt(0);
      out[base + 16] = field.length;
      out[base + 17] = field.decimals || 0;
    });

    out[headerSize - 1] = 0x0d;

    let offset = headerSize;

    for (const parcel of parcels) {
      out.fill(0x20, offset, offset + recordSize);
      offset += 1;

      for (const field of DBF_FIELDS) {
        const raw = field.value(parcel);
        let bytes;

        if (field.type === 'N') {
          const num = Number(raw);
          const text = Number.isFinite(num) ? num.toFixed(field.decimals || 0) : '';
          bytes = encoder.encode(text.padStart(field.length).slice(-field.length));
        } else {
          bytes = utf8Fit(String(raw ?? ''), field.length);
        }

        out.set(bytes, offset);
        offset += field.length;
      }
    }

    out[offset] = 0x1a;

    return out;
  }

  // ----------------------------------------------------
  // Minimal ZIP writer (stored, no compression)
  // ----------------------------------------------------

  const CRC_TABLE = (() => {
    const table = new Uint32Array(256);

    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
      table[n] = c >>> 0;
    }

    return table;
  })();

  function crc32(bytes) {
    let crc = 0xffffffff;

    for (let i = 0; i < bytes.length; i++) {
      crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    }

    return (crc ^ 0xffffffff) >>> 0;
  }

  function buildZip(files) {
    const now = new Date();
    const dosTime = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
    const dosDate = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();

    const chunks = [];
    const central = [];
    let offset = 0;

    for (const file of files) {
      const name = encoder.encode(file.name);
      const data = file.data;
      const crc = crc32(data);

      const local = new DataView(new ArrayBuffer(30));
      local.setUint32(0, 0x04034b50, true);
      local.setUint16(4, 20, true);
      local.setUint16(10, dosTime, true);
      local.setUint16(12, dosDate, true);
      local.setUint32(14, crc, true);
      local.setUint32(18, data.length, true);
      local.setUint32(22, data.length, true);
      local.setUint16(26, name.length, true);

      const entry = new DataView(new ArrayBuffer(46));
      entry.setUint32(0, 0x02014b50, true);
      entry.setUint16(4, 20, true);
      entry.setUint16(6, 20, true);
      entry.setUint16(12, dosTime, true);
      entry.setUint16(14, dosDate, true);
      entry.setUint32(16, crc, true);
      entry.setUint32(20, data.length, true);
      entry.setUint32(24, data.length, true);
      entry.setUint16(28, name.length, true);
      entry.setUint32(42, offset, true);

      chunks.push(new Uint8Array(local.buffer), name, data);
      central.push(new Uint8Array(entry.buffer), name);

      offset += 30 + name.length + data.length;
    }

    const centralSize = central.reduce((n, c) => n + c.length, 0);

    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, centralSize, true);
    end.setUint32(16, offset, true);

    return new Blob(
      [...chunks, ...central, new Uint8Array(end.buffer)],
      { type: 'application/zip' }
    );
  }


  // ----------------------------------------------------
  // Shape download
  // ----------------------------------------------------

  function timestamp() {
    const d = new Date();
    const pad = n => String(n).padStart(2, '0');

    return (
      `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-` +
      `${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
    );
  }

  function selectedParcels() {
    const all = [...collected.values()];

    if (onlyFieldsInput && onlyFieldsInput.checked) {
      return all.filter(p => p.layer === 'tter');
    }

    return all;
  }

  function downloadShape() {
    try {
      const parcels = selectedParcels();

      if (!parcels.length) {
        setStatus('Még nincs tábla. Nyisd meg a kérelem térképnézetét.', true);
        return;
      }

      const byLayer = new Map();

      for (const parcel of parcels) {
        if (!byLayer.has(parcel.layer)) byLayer.set(parcel.layer, []);
        byLayer.get(parcel.layer).push(parcel);
      }

      const files = [];

      for (const [layer, list] of byLayer) {
        const base = LAYER_NAMES[layer] || `reteg_${layer.replace(/[^A-Za-z0-9_]+/g, '_') || 'x'}`;
        const { shp, shx } = buildShpShx(list);

        files.push(
          { name: `${base}.shp`, data: shp },
          { name: `${base}.shx`, data: shx },
          { name: `${base}.dbf`, data: buildDbf(list) },
          { name: `${base}.prj`, data: encoder.encode(PRJ_EOV) },
          { name: `${base}.cpg`, data: encoder.encode('UTF-8') }
        );
      }

      const fileName = `ekerelem_${timestamp()}.zip`;

      const url = URL.createObjectURL(buildZip(files));
      const a = createEl('a', { href: url, download: fileName });
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);

      setStatus(`${parcels.length} poligon mentve: ${fileName}`);

    } catch (err) {
      setStatus(err.message || String(err), true);
    }
  }

  // ----------------------------------------------------
  // UI
  // ----------------------------------------------------

  function updateCount() {
    if (!countEl) return;

    const fields = [...collected.values()].filter(p => p.layer === 'tter').length;
    const selected = selectedParcels().length;

    countEl.textContent = `Összegyűjtve: ${fields} tábla, ${collected.size} poligon összesen`;
    downloadButton.textContent = `Shape-zip letöltése (${selected})`;
  }

  function button(text, background, onClick) {
    const el = createEl(
      'button',
      { textContent: text, type: 'button' },
      {
        width: '100%',
        background,
        color: '#fff',
        border: 'none',
        borderRadius: '9px',
        padding: '10px',
        cursor: 'pointer',
        fontWeight: '700',
        marginBottom: '8px'
      }
    );

    el.addEventListener('click', onClick);

    return el;
  }

  function checkbox(text, checked, onChange) {
    const label = createEl(
      'label',
      {},
      {
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        fontSize: '12px',
        color: '#9ca3af',
        marginBottom: '6px',
        cursor: 'pointer'
      }
    );

    const input = createEl('input', { type: 'checkbox', checked });
    if (onChange) input.addEventListener('change', onChange);
    label.append(input, text);

    return { label, input };
  }

  function addPanel() {
    host = createEl('div', {}, {
      position: 'fixed',
      right: '12px',
      bottom: '12px',
      zIndex: '999999',
      width: '270px',
      background: '#111827',
      color: '#e5e7eb',
      border: '1px solid #374151',
      borderRadius: '12px',
      boxShadow: '0 10px 24px rgba(0,0,0,0.35)',
      padding: '12px',
      fontFamily: 'system-ui, sans-serif',
      fontSize: '14px'
    });

    const title = createEl(
      'div',
      { textContent: 'e-kérelem shape-zip' },
      { fontWeight: '700', marginBottom: '8px' }
    );

    countEl = createEl(
      'div',
      {},
      { fontSize: '12px', color: '#9ca3af', marginBottom: '8px' }
    );

    const keep = checkbox('Gyűjtés több térképnézeten át', true);
    keepInput = keep.input;

    const onlyFields = checkbox('Csak a táblák (tter réteg)', true, updateCount);
    onlyFieldsInput = onlyFields.input;

    const yearLabel = createEl(
      'label',
      {},
      {
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        fontSize: '12px',
        color: '#9ca3af',
        marginBottom: '10px'
      }
    );

    yearInput = createEl(
      'input',
      { type: 'number', min: 2000, max: 2100, value: new Date().getFullYear() },
      {
        width: '70px',
        background: '#1f2937',
        color: '#e5e7eb',
        border: '1px solid #374151',
        borderRadius: '6px',
        padding: '3px 6px'
      }
    );
    yearLabel.append('Év a névben:', yearInput);

    downloadButton = button('Shape-zip letöltése', '#7c3aed', downloadShape);

    const clearButton = button('Törlés', '#475569', () => {
      collected.clear();
      updateCount();
      setStatus('Lista törölve.');
    });

    const converterButton = button('EOV konverter megnyitása', '#334155', () => {
      window.open(CONVERTER_URL, '_blank', 'noopener');
    });
    converterButton.style.marginBottom = '0';

    statusEl = createEl(
      'div',
      { textContent: 'Nyisd meg a kérelem térképnézetét.' },
      { marginTop: '9px', fontSize: '11px', color: '#86efac' }
    );

    host.append(
      title,
      countEl,
      keep.label,
      onlyFields.label,
      yearLabel,
      downloadButton,
      clearButton,
      converterButton,
      statusEl
    );

    document.body.appendChild(host);
    updateCount();
  }

  // In an iframe the panel only shows up once features are caught.
  function ensurePanel() {
    if (host || !document.body) return;

    addPanel();
  }

  // ----------------------------------------------------
  // Startup
  // ----------------------------------------------------

  hookFetch();
  hookXhr();

  function init() {
    if (window.top === window.self || collected.size) {
      ensurePanel();
    }

    scanInlineScripts();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
