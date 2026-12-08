(() => {
  const form = document.getElementById('diagram-form');
  const source = document.getElementById('diagram-editor-data');
  if (!form || !source) return;

  const data = JSON.parse(source.textContent);
  const names = ['Low E', 'A', 'D', 'G', 'B', 'High e'];
  const shortNames = ['E', 'A', 'D', 'G', 'B', 'e'];
  const fields = {
    chord: form.querySelector('#id_chord'), name: form.querySelector('#id_name'),
    strings: form.querySelector('#id_strings'), fingers: form.querySelector('#id_fingers'),
    barreFret: form.querySelector('#id_barre_fret'),
    barreFrom: form.querySelector('#id_barre_from'), barreTo: form.querySelector('#id_barre_to'),
  };
  const grid = document.getElementById('fretboard-grid');
  const heads = document.getElementById('fretboard-strings');
  const labels = document.getElementById('fretboard-fret-labels');
  const position = document.getElementById('first-fret');
  const barreEnabled = document.getElementById('barre-enabled');
  const barreControls = document.getElementById('barre-controls');
  const barreRow = document.getElementById('barre-row');
  const barreStart = document.getElementById('barre-start');
  const barreEnd = document.getElementById('barre-end');
  const barreMessage = document.getElementById('barre-message');
  const activeFinger = () => Number(form.querySelector('input[name="active-finger"]:checked').value);
  let strings = [-1, -1, -1, -1, -1, -1];
  let fingers = [0, 0, 0, 0, 0, 0];

  const parseCsv = (text, fallback) => {
    const values = text.split(',').map(value => value.trim().toLowerCase() === 'x' ? -1 : Number(value.trim()));
    return values.length === 6 && values.every(Number.isInteger) ? values : fallback;
  };
  const setHidden = () => {
    fields.strings.value = strings.map(fret => fret < 0 ? 'x' : fret).join(',');
    fields.fingers.value = fingers.join(',');
    fields.barreFret.value = barreEnabled.checked ? Number(position.value) + Number(barreRow.value) - 1 : '';
    fields.barreFrom.value = barreEnabled.checked ? barreStart.value : '';
    fields.barreTo.value = barreEnabled.checked ? barreEnd.value : '';
  };
  const validateBarre = () => {
    const valid = !barreEnabled.checked || Number(barreStart.value) < Number(barreEnd.value);
    barreMessage.textContent = valid ? '' : 'The barre must span at least two strings.';
    return valid;
  };
  const draw = () => {
    heads.replaceChildren();
    grid.replaceChildren();
    labels.replaceChildren();
    names.forEach((name, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'string-marker';
      const symbol = strings[index] < 0 ? '×' : strings[index] === 0 ? '○' : '●';
      button.innerHTML = `<span class="string-name"></span><span class="string-symbol"></span>`;
      button.querySelector('.string-name').textContent = shortNames[index];
      button.querySelector('.string-symbol').textContent = symbol;
      button.setAttribute('aria-label', `${name} string: ${strings[index] < 0 ? 'muted' : strings[index] === 0 ? 'open' : `fret ${strings[index]}`}. Click to switch to ${strings[index] === 0 ? 'muted' : 'open'}.`);
      button.addEventListener('click', () => {
        strings[index] = strings[index] === 0 ? -1 : 0;
        fingers[index] = 0;
        draw();
      });
      heads.append(button);
    });
    for (let row = 1; row <= 5; row++) {
      const fret = Number(position.value) + row - 1;
      const label = document.createElement('span');
      label.textContent = fret;
      labels.append(label);
      names.forEach((name, index) => {
        const cell = document.createElement('button');
        cell.type = 'button';
        cell.className = 'fret-cell';
        const selected = strings[index] === fret;
        cell.setAttribute('aria-label', `${name} string, fret ${fret}${selected ? `, finger ${fingers[index]} selected` : ''}`);
        cell.setAttribute('aria-pressed', selected ? 'true' : 'false');
        if (selected) {
          const dot = document.createElement('span');
          dot.className = 'fret-dot';
          dot.textContent = fingers[index];
          cell.append(dot);
        }
        cell.addEventListener('click', () => {
          if (strings[index] === fret && fingers[index] === activeFinger()) { strings[index] = 0; fingers[index] = 0; }
          else { strings[index] = fret; fingers[index] = activeFinger(); }
          draw();
        });
        grid.append(cell);
      });
    }
    if (barreEnabled.checked && validateBarre()) {
      const stripe = document.createElement('span');
      stripe.className = 'fretboard-barre';
      stripe.style.setProperty('--barre-row', barreRow.value);
      stripe.style.setProperty('--barre-start', barreStart.value);
      stripe.style.setProperty('--barre-end', barreEnd.value);
      grid.append(stripe);
    }
    setHidden();
  };
  const load = (diagram) => {
    strings = [...diagram.strings];
    fingers = diagram.fingers ? [...diagram.fingers] : strings.map(fret => fret > 0 ? 1 : 0);
    fields.chord.value = diagram.chord;
    fields.name.value = '';
    const fretted = strings.filter(fret => fret > 0);
    const base = fretted.length && !strings.includes(0) ? Math.max(1, Math.min(11, Math.min(...fretted))) : 1;
    position.value = base;
    barreEnabled.checked = Boolean(diagram.barre_fret);
    barreControls.hidden = !barreEnabled.checked;
    if (diagram.barre_fret) {
      barreRow.value = Math.min(5, Math.max(1, diagram.barre_fret - base + 1));
      barreStart.value = diagram.barre_from;
      barreEnd.value = diagram.barre_to;
    }
    draw();
    document.getElementById('voicing-editor').scrollIntoView({behavior: 'smooth', block: 'start'});
    fields.name.focus({preventScroll: true});
  };

  position.addEventListener('change', () => {
    const first = Number(position.value);
    strings = strings.map(fret => fret > 0 && (fret < first || fret > first + 4) ? -1 : fret);
    fingers = fingers.map((finger, index) => strings[index] > 0 ? finger : 0);
    draw();
  });
  document.getElementById('clear-voicing').addEventListener('click', () => {
    strings = [-1, -1, -1, -1, -1, -1];
    fingers = [0, 0, 0, 0, 0, 0];
    barreEnabled.checked = false;
    barreControls.hidden = true;
    draw();
  });
  barreEnabled.addEventListener('change', () => { barreControls.hidden = !barreEnabled.checked; draw(); });
  [barreRow, barreStart, barreEnd].forEach(select => select.addEventListener('change', draw));
  form.addEventListener('submit', event => { if (!validateBarre()) { event.preventDefault(); barreStart.focus(); } else setHidden(); });
  document.querySelectorAll('.diagram-preset').forEach(button => {
    button.addEventListener('click', () => load(data.presets[Number(button.dataset.presetIndex)]));
  });
  document.querySelectorAll('.load-saved').forEach(button => {
    button.addEventListener('click', () => load(data.saved[Number(button.dataset.savedIndex)]));
  });

  const svgNS = 'http://www.w3.org/2000/svg';
  const svgElement = (tag, attributes = {}) => {
    const node = document.createElementNS(svgNS, tag);
    Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  };
  const mini = (diagram) => {
    const svg = svgElement('svg', {viewBox: '0 0 160 180', role: 'img', 'aria-label': `${diagram.chord} chord shape`});
    const fretted = diagram.strings.filter(fret => fret > 0);
    const base = fretted.length && !diagram.strings.includes(0) ? Math.max(1, Math.min(...fretted)) : 1;
    for (let index = 0; index < 6; index++) svg.append(svgElement('line', {x1: 25 + index * 22, x2: 25 + index * 22, y1: 32, y2: 157, class: 'mini-string'}));
    for (let row = 0; row <= 5; row++) svg.append(svgElement('line', {x1: 25, x2: 135, y1: 32 + row * 25, y2: 32 + row * 25, class: row === 0 && base === 1 ? 'mini-nut' : 'mini-fret'}));
    if (base > 1) { const label = svgElement('text', {x: 1, y: 52, class: 'mini-label'}); label.textContent = `${base}fr`; svg.append(label); }
    diagram.strings.forEach((fret, index) => {
      const x = 25 + index * 22;
      if (fret <= 0) { const label = svgElement('text', {x, y: 22, 'text-anchor': 'middle', class: 'mini-label'}); label.textContent = fret < 0 ? '×' : '○'; svg.append(label); }
      else {
        const y = 32 + (fret - base + 0.5) * 25;
        if (y < 157) {
          svg.append(svgElement('circle', {cx: x, cy: y, r: 9, class: 'mini-dot'}));
          if (diagram.fingers?.[index]) { const label = svgElement('text', {x, y: y + 3.5, 'text-anchor': 'middle', class: 'mini-finger'}); label.textContent = diagram.fingers[index]; svg.append(label); }
        }
      }
    });
    if (diagram.barre_fret && diagram.barre_from < diagram.barre_to) {
      const y = 32 + (diagram.barre_fret - base + 0.5) * 25;
      if (y > 32 && y < 157) svg.append(svgElement('line', {x1: 25 + (diagram.barre_from - 1) * 22, x2: 25 + (diagram.barre_to - 1) * 22, y1: y, y2: y, class: 'mini-barre'}));
    }
    return svg;
  };
  document.querySelectorAll('.diagram-preset').forEach(button => {
    button.querySelector('.diagram-card-art').append(mini(data.presets[Number(button.dataset.presetIndex)]));
  });
  document.querySelectorAll('.saved-diagram .diagram-card-art').forEach(art => art.append(mini(data.saved[Number(art.dataset.savedIndex)])));

  if (fields.strings.value && fields.fingers.value) {
    strings = parseCsv(fields.strings.value, strings);
    fingers = parseCsv(fields.fingers.value, fingers);
    const fretted = strings.filter(fret => fret > 0);
    if (fretted.length && !strings.includes(0)) position.value = Math.max(1, Math.min(11, Math.min(...fretted)));
    if (fields.barreFret.value && fields.barreFrom.value && fields.barreTo.value) {
      barreEnabled.checked = true;
      barreControls.hidden = false;
      barreRow.value = Math.min(5, Math.max(1, Number(fields.barreFret.value) - Number(position.value) + 1));
      barreStart.value = fields.barreFrom.value;
      barreEnd.value = fields.barreTo.value;
    }
  } else if (data.presets.length) {
    strings = [...data.presets[0].strings];
    fingers = [...data.presets[0].fingers];
    fields.chord.value = data.presets[0].chord;
  }
  draw();
})();
