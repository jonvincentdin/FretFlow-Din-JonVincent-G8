(() => {
  const data = document.getElementById('chord-diagram-data');
  const viewer = document.getElementById('diagram-viewer');
  if (data && viewer) {
    const diagrams = JSON.parse(data.textContent);
    const title = viewer.querySelector('.diagram-title');
    const art = viewer.querySelector('.diagram-art');
    const status = viewer.querySelector('.diagram-status');
    const svgNS = 'http://www.w3.org/2000/svg';
    let lastButton;
    const element = (tag, attrs = {}) => {
      const node = document.createElementNS(svgNS, tag);
      Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
      return node;
    };
    function draw(diagram) {
      art.replaceChildren();
      if (!diagram) { status.textContent = 'Diagram unavailable'; return; }
      status.textContent = diagram.name;
      const strings = diagram.strings;
      const fretted = strings.filter(n => n > 0);
      const base = fretted.length && !strings.includes(0) ? Math.max(1, Math.min(...fretted)) : 1;
      const svg = element('svg', {viewBox: '0 0 220 260', role: 'img', 'aria-label': `${diagram.name} chord fingering`});
      for (let i = 0; i < 6; i++) svg.append(element('line', {x1: 30 + i * 32, y1: 44, x2: 30 + i * 32, y2: 224, stroke: 'currentColor', 'stroke-width': 2}));
      for (let i = 0; i < 6; i++) svg.append(element('line', {x1: 30, y1: 44 + i * 36, x2: 190, y2: 44 + i * 36, stroke: 'currentColor', 'stroke-width': i === 0 && base === 1 ? 5 : 2}));
      if (base > 1) { const label = element('text', {x: 4, y: 72, fill: 'currentColor'}); label.textContent = `${base}fr`; svg.append(label); }
      strings.forEach((fret, index) => {
        const x = 30 + index * 32;
        if (fret < 1) {
          const label = element('text', {x, y: 30, 'text-anchor': 'middle', fill: 'currentColor'});
          label.textContent = fret < 0 ? '×' : '○'; svg.append(label);
        } else {
          const y = 44 + (fret - base + 0.5) * 36;
          if (y <= 224) {
            svg.append(element('circle', {cx: x, cy: y, r: 12, fill: '#f3a737'}));
            if (diagram.fingers && diagram.fingers[index]) { const finger = element('text', {x, y: y + 5, 'text-anchor': 'middle', fill: '#161616'}); finger.textContent = diagram.fingers[index]; svg.append(finger); }
          }
        }
      });
      if (diagram.barre_fret && diagram.barre_from && diagram.barre_to) {
        svg.append(element('line', {x1: 30 + (diagram.barre_from - 1) * 32, x2: 30 + (diagram.barre_to - 1) * 32, y1: 44 + (diagram.barre_fret - base + 0.5) * 36, y2: 44 + (diagram.barre_fret - base + 0.5) * 36, stroke: '#f3a737', 'stroke-width': 8, 'stroke-linecap': 'round'}));
      }
      art.append(svg);
    }
    function showDiagram(button, focusClose = false) {
      lastButton = button;
      const chord = button.dataset.chord;
      const choices = diagrams[chord] || [];
      title.textContent = `${chord} diagram`;
      draw(choices[0]);
      if (choices.length > 1) {
        const select = document.createElement('select');
        select.setAttribute('aria-label', 'Voicing');
        choices.forEach((choice, index) => { const option = document.createElement('option'); option.value = index; option.textContent = choice.name; select.append(option); });
        select.addEventListener('change', () => draw(choices[Number(select.value)]));
        art.prepend(select);
      }
      viewer.hidden = false;
      if (focusClose) viewer.querySelector('.diagram-close').focus();
    }
    document.querySelectorAll('.chord-button').forEach(button => {
      button.addEventListener('mouseenter', () => showDiagram(button));
      button.addEventListener('focus', () => showDiagram(button));
      button.addEventListener('click', () => showDiagram(button, true));
    });
    viewer.querySelector('.diagram-close').addEventListener('click', () => { viewer.hidden = true; lastButton?.focus(); });
    document.addEventListener('keydown', event => { if (event.key === 'Escape' && !viewer.hidden) { viewer.hidden = true; lastButton?.focus(); } });
  }

  const controls = document.querySelector('.scroll-controls');
  const chart = document.getElementById('chart-sheet');
  if (!controls || !chart) return;
  const button = controls.querySelector('.scroll-toggle');
  const bpm = controls.querySelector('.scroll-bpm');
  const duration = Number(controls.dataset.duration);
  const songBpm = Number(controls.dataset.songBpm) || Number(controls.dataset.bpm);
  let frame = null, previous = null, target = 0;
  function pause() { if (frame) cancelAnimationFrame(frame); frame = null; previous = null; button.textContent = 'Resume auto-scroll'; }
  function tick(now) {
    if (previous !== null) {
      const speed = Math.max(40, Math.min(240, Number(bpm.value) || songBpm)) / songBpm;
      const fullDistance = Math.max(0, target);
      window.scrollBy(0, (now - previous) * fullDistance / (duration * 1000) * speed);
    }
    previous = now;
    if (window.scrollY >= target - 1) { pause(); button.textContent = 'Start auto-scroll'; return; }
    frame = requestAnimationFrame(tick);
  }
  button.addEventListener('click', () => {
    if (frame) { pause(); return; }
    if (!duration || !Number.isInteger(Number(bpm.value)) || bpm.value < 40 || bpm.value > 240) return;
    target = Math.max(0, chart.getBoundingClientRect().bottom + window.scrollY - window.innerHeight + 24);
    if (target <= window.scrollY) { button.textContent = 'Chart end reached'; return; }
    button.textContent = 'Pause auto-scroll';
    frame = requestAnimationFrame(tick);
  });
  ['wheel', 'touchstart'].forEach(type => window.addEventListener(type, () => { if (frame) pause(); }, {passive: true}));
  window.addEventListener('keydown', event => { if (frame && ['ArrowDown', 'ArrowUp', 'PageDown', 'PageUp', 'Home', 'End', ' '].includes(event.key)) pause(); });
})();
