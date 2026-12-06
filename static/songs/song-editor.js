(() => {
  const editor = document.getElementById('id_content');
  const preview = document.getElementById('draft-chart');
  if (!editor || !preview) return;
  const chordName = /^[A-G](?:#|b)?(?:maj7|sus2|sus4|add9|dim|aug|m7|m|7)?(?:\/[A-G](?:#|b)?)?$/;
  const marker = /\[([^\]\n]+)\]/g;
  const tabLine = /^\s*[eEADGB]\s*\|/i;

  function renderLine(line, parent) {
    if (!line) {
      const blank = document.createElement('div');
      blank.className = 'chart-blank';
      parent.append(blank);
      return;
    }
    if (tabLine.test(line)) {
      const tab = document.createElement('pre');
      tab.className = 'chart-tab';
      tab.textContent = line;
      parent.append(tab);
      return;
    }
    const matches = [...line.matchAll(marker)].filter(match => chordName.test(match[1]));
    if (!matches.length) {
      const text = document.createElement('div');
      text.className = 'chart-line chart-text';
      text.textContent = line;
      parent.append(text);
      return;
    }
    const row = document.createElement('div');
    row.className = 'chart-line chart-chords';
    let previous = 0;
    let chord = '';
    for (const match of matches) {
      const lyric = line.slice(previous, match.index);
      if (chord || lyric) row.append(part(chord, lyric));
      chord = match[1];
      previous = match.index + match[0].length;
    }
    row.append(part(chord, line.slice(previous)));
    parent.append(row);
  }
  function part(chord, lyric) {
    const wrapper = document.createElement('span');
    wrapper.className = 'chart-part';
    const label = document.createElement('span');
    label.className = 'chart-chord';
    label.textContent = chord;
    const words = document.createElement('span');
    words.className = 'chart-lyric';
    words.textContent = lyric;
    wrapper.append(label, words);
    return wrapper;
  }
  function render() {
    preview.replaceChildren();
    const content = editor.value.replace(/\r\n?/g, '\n');
    if (!content.trim()) {
      const label = document.createElement('p');
      label.className = 'muted draft-example-label';
      label.textContent = 'Example — your chart will appear here';
      preview.append(label);
      renderLine('[C]Morning light [G]is here', preview);
      renderLine('[Am]Take a breath [F]and play', preview);
      return;
    }
    const lines = content.split('\n');
    lines.slice(0, 50).forEach(line => renderLine(line, preview));
    if (lines.length > 50) {
      const note = document.createElement('p');
      note.className = 'muted';
      note.textContent = `Previewing the first 50 of ${lines.length} lines. The full sheet will be saved.`;
      preview.append(note);
    }
  }
  function insert(text) {
    const start = editor.selectionStart;
    const end = editor.selectionEnd;
    editor.setRangeText(text, start, end, 'end');
    editor.focus();
    render();
  }
  document.getElementById('insert-chord').addEventListener('click', () => insert('[C]'));
  document.getElementById('insert-tab').addEventListener('click', () => {
    const prefix = editor.value && !editor.value.endsWith('\n') ? '\n' : '';
    insert(`${prefix}e|----------------|\nB|----------------|\nG|----------------|\nD|----------------|\nA|----------------|\nE|----------------|\n`);
  });
  editor.addEventListener('input', render);
  render();
})();
