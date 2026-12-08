(() => {
  const chartControls = document.querySelector('.chart-controls');
  if (chartControls) {
    const capo = chartControls.querySelector('[name="capo"]');
    const shift = chartControls.querySelector('[name="shift"]');
    const shiftValue = chartControls.querySelector('.transpose-value');
    let shiftTimer;
    const updateChart = () => {
      clearTimeout(shiftTimer);
      if (chartControls.reportValidity()) chartControls.requestSubmit();
    };
    capo.addEventListener('change', updateChart);
    shift.addEventListener('input', () => {
      const value = Number(shift.value);
      shiftValue.textContent = value === 0 ? 'Original' : `${value > 0 ? '+' : ''}${value} semitone${Math.abs(value) === 1 ? '' : 's'}`;
      clearTimeout(shiftTimer);
      shiftTimer = setTimeout(updateChart, 450);
    });
    shift.addEventListener('change', updateChart);
  }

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
  const speedInput = controls.querySelector('.scroll-speed');
  const speedValue = controls.querySelector('.scroll-speed-value');
  const statusEl = controls.querySelector('.scroll-status');
  const baseBpm = Number(controls.dataset.baseBpm) || 100;
  const duration = Number(controls.dataset.duration) || 0;
  const hasNext = controls.dataset.hasNext === 'true';
  const autoplay = controls.dataset.autoplay === 'true';
  const nextForm = document.querySelector('.stage-next-form');
  const speed = () => Number(speedInput.value);
  speedInput.addEventListener('input', () => {
    speedValue.textContent = `${speed()} BPM`;
    speedInput.setAttribute('aria-valuetext', `${speed()} beats per minute`);
  });
  let frame = null, previous = null, target = 0, scrollPosition = 0, baseRate = null;
  let advanceTimer = null, countdownInterval = null;
  function cancelAdvance() {
    if (advanceTimer !== null) { clearTimeout(advanceTimer); advanceTimer = null; }
    if (countdownInterval !== null) { clearInterval(countdownInterval); countdownInterval = null; }
    if (statusEl) statusEl.textContent = '';
  }
  function scheduleNextSong() {
    if (!hasNext || !nextForm) return;
    cancelAdvance();
    let remaining = 3;
    button.textContent = 'Cancel next song';
    if (statusEl) statusEl.textContent = `Next song in ${remaining}s…`;
    countdownInterval = setInterval(() => {
      remaining -= 1;
      if (remaining > 0 && statusEl) statusEl.textContent = `Next song in ${remaining}s…`;
    }, 1000);
    advanceTimer = setTimeout(() => {
      cancelAdvance();
      const autoplayField = nextForm.querySelector('[name="autoplay"]');
      if (autoplayField) autoplayField.value = '1';
      if (typeof nextForm.requestSubmit === 'function') nextForm.requestSubmit();
      else nextForm.submit();
    }, 3000);
  }
  function pause(completed = false) {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    previous = null;
    if (completed) baseRate = null;
    if (statusEl) statusEl.textContent = '';
    button.textContent = completed ? 'Start auto-scroll' : 'Resume auto-scroll';
  }
  function tick(now) {
    if (previous !== null) {
      if (Math.abs(window.scrollY - scrollPosition) > 12) { pause(); return; }
      const elapsed = Math.min(100, now - previous);
      scrollPosition = Math.min(target, scrollPosition + elapsed * baseRate * speed() / baseBpm / 1000);
      window.scrollTo({top: scrollPosition, behavior: 'instant'});
    }
    previous = now;
    if (window.scrollY >= target - 1) {
      pause(true);
      if (hasNext && nextForm) scheduleNextSong();
      return;
    }
    frame = requestAnimationFrame(tick);
  }
  function startAutoScroll() {
    if (!Number.isFinite(duration) || duration < 30 || duration > 1800) return;
    if (!Number.isFinite(speed()) || speed() < 40 || speed() > 240) return;
    const chartEnd = chart.getBoundingClientRect().bottom + window.scrollY - window.innerHeight + 24;
    const pageEnd = document.documentElement.scrollHeight - window.innerHeight;
    target = Math.max(0, Math.min(chartEnd, pageEnd));
    if (target > 0 && window.scrollY >= target - 1) {
      window.scrollTo({top: 0, behavior: 'instant'});
      baseRate = null;
    }
    if (target <= window.scrollY) {
      if (hasNext && nextForm) scheduleNextSong();
      else button.textContent = 'Chart end reached';
      return;
    }
    if (baseRate === null) baseRate = (target - window.scrollY) / duration;
    scrollPosition = window.scrollY;
    button.textContent = 'Pause auto-scroll';
    if (statusEl) statusEl.textContent = 'Scrolling…';
    frame = requestAnimationFrame(tick);
  }
  button.addEventListener('click', () => {
    if (advanceTimer !== null) { cancelAdvance(); button.textContent = 'Start auto-scroll'; return; }
    if (frame !== null) { pause(); return; }
    startAutoScroll();
  });
  ['wheel', 'touchstart'].forEach(type => window.addEventListener(type, event => {
    if (!controls.contains(event.target)) {
      if (advanceTimer !== null) { cancelAdvance(); button.textContent = 'Start auto-scroll'; }
      if (frame !== null) pause();
    }
  }, {passive: true}));
  window.addEventListener('keydown', event => {
    if (event.target !== speedInput && ['ArrowDown', 'ArrowUp', 'PageDown', 'PageUp', 'Home', 'End', ' '].includes(event.key)) {
      if (advanceTimer !== null) { cancelAdvance(); button.textContent = 'Start auto-scroll'; }
      if (frame !== null) pause();
    }
  });
  if (autoplay && !button.disabled && Number.isFinite(duration) && duration >= 30 && duration <= 1800) {
    startAutoScroll();
  }
})();
