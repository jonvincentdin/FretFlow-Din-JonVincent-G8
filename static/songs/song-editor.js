(() => {
  const form = document.getElementById('song-form');
  const source = document.getElementById('id_content');
  const editor = document.getElementById('visual-song-editor');
  if (!form || !source || !editor) return;

  const canvas = document.getElementById('song-blocks');
  const picker = document.getElementById('chord-picker');
  const palette = document.getElementById('chord-palette');
  const customChord = document.getElementById('custom-chord');
  const insertMenu = document.getElementById('sheet-insert-menu');
  const feedback = document.getElementById('chord-feedback');
  const error = document.getElementById('editor-error');
  const count = document.getElementById('editor-count');
  const asciiCount = document.getElementById('ascii-editor-count');
  const asciiError = document.getElementById('ascii-editor-error');
  const methodChooser = document.getElementById('sheet-input-methods');
  const modeInput = document.getElementById('sheet-input-mode');
  const pasteLyrics = document.getElementById('paste-lyrics');
  const methodButtons = [...methodChooser.querySelectorAll('[data-sheet-mode]')];
  const undoButton = document.getElementById('undo-song-edit');
  const chordName = /^[A-G](?:#|b)?(?:maj7|sus2|sus4|add9|dim|aug|m7|m|7)?(?:\/[A-G](?:#|b)?)?$/;
  const marker = /\[([^\]\n]+)\]/g;
  const tabNames = ['e', 'B', 'G', 'D', 'A', 'E'];
  const tabLine = /^\s*([eEADGB])\s*\|(.*)$/i;
  const sectionName = /^(?:verse|chorus|bridge|intro|outro|pre-chorus|instrumental|solo)(?:\s+\d+)?\s*:?$/i;
  let nextId = 1;
  let blocks = [];
  let selected = null;
  let pendingTarget = null;
  let dragging = null;
  let insertAfter = null;
  const history = [];
  const knownChords = new Set([...source.value.matchAll(marker)].map(match => match[1]).filter(name => chordName.test(name)));
  const id = () => nextId++;

  function lyric(text = '', chords = []) { return {id: id(), kind: 'lyric', text, chords}; }
  function tab(rows = tabNames.map(name => ({prefix: `${name}|`, value: '----------------|'}))) { return {id: id(), kind: 'tab', rows}; }
  function parseLyric(raw) {
    let text = '';
    let cursor = 0;
    const chords = [];
    for (const match of raw.matchAll(marker)) {
      if (!chordName.test(match[1])) continue;
      text += raw.slice(cursor, match.index);
      chords.push({id: id(), name: match[1], offset: text.length});
      cursor = match.index + match[0].length;
    }
    return lyric(text + raw.slice(cursor), chords);
  }
  function parse(raw) {
    if (!raw) return [lyric()];
    const lines = raw.replace(/\r\n?/g, '\n').split('\n');
    const parsed = [];
    for (let index = 0; index < lines.length; index++) {
      const six = lines.slice(index, index + 6).map(line => tabLine.exec(line));
      if (six.length === 6 && six.every((match, row) => match && match[1] === tabNames[row])) {
        parsed.push(tab(six.map((match, row) => ({prefix: lines[index + row].slice(0, lines[index + row].indexOf('|') + 1), value: match[2]}))));
        index += 5;
      } else parsed.push(parseLyric(lines[index]));
    }
    return parsed;
  }
  function serializeLyric(line) {
    const chords = [...line.chords].sort((a, b) => a.offset - b.offset || a.id - b.id);
    let raw = '', cursor = 0;
    for (const chord of chords) {
      const offset = Math.max(0, Math.min(line.text.length, chord.offset));
      raw += line.text.slice(cursor, offset) + `[${chord.name}]`;
      cursor = offset;
    }
    return raw + line.text.slice(cursor);
  }
  function serialize() {
    return blocks.map(block => block.kind === 'lyric'
      ? serializeLyric(block)
      : block.rows.map(row => row.prefix + row.value).join('\n')).join('\n');
  }
  function updateCount() {
    count.textContent = `${source.value.length.toLocaleString()} / 50,000`;
    count.classList.toggle('over-limit', source.value.length > 50000);
    asciiCount.textContent = count.textContent;
    asciiCount.classList.toggle('over-limit', source.value.length > 50000);
  }
  function sync() {
    source.value = serialize();
    updateCount();
    if (source.value.length <= 50000 && error.dataset.kind === 'length') error.textContent = '';
  }
  function selectMode(mode) {
    if (mode === form.dataset.inputMode) return;
    closePicker();
    insertMenu.hidden = true;
    if (form.dataset.inputMode === 'visual') sync();
    if (mode === 'visual') {
      [...source.value.matchAll(marker)].forEach(match => { if (chordName.test(match[1])) knownChords.add(match[1]); });
      blocks = parse(source.value);
      renderAll();
      sync();
    }
    form.dataset.inputMode = mode;
    modeInput.value = mode;
    methodButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.sheetMode === mode)));
    if (mode === 'ascii') source.focus();
  }
  function remember() {
    history.push(JSON.stringify(blocks));
    if (history.length > 30) history.shift();
    undoButton.disabled = false;
  }
  function undo() {
    if (!history.length) return;
    blocks = JSON.parse(history.pop());
    selected = pendingTarget = null;
    closePicker();
    renderAll(); sync();
    undoButton.disabled = !history.length;
    feedback.textContent = 'Last change undone.';
  }
  function findBlock(blockId) { return blocks.find(block => block.id === blockId); }
  function findChord(chordId) {
    for (const block of blocks) {
      if (block.kind !== 'lyric') continue;
      const chord = block.chords.find(item => item.id === chordId);
      if (chord) return {block, chord};
    }
    return null;
  }
  function closePicker() { picker.hidden = true; pendingTarget = null; }
  function charWidth(input) {
    const measure = document.createElement('canvas').getContext('2d');
    measure.font = getComputedStyle(input).font;
    return measure.measureText('0').width || 9;
  }
  function offsetAtX(input, x) {
    const position = Math.max(0, Math.round((x - input.getBoundingClientRect().left + input.scrollLeft) / charWidth(input)));
    return Math.min(input.value.length, position);
  }
  function place(blockId, offset, choice) {
    const target = findBlock(blockId);
    if (!target || target.kind !== 'lyric') return;
    const existing = target.chords.find(chord => chord.offset === offset);
    if (choice.type === 'placed') {
      const found = findChord(choice.id);
      if (!found || (found.block.id === blockId && found.chord.offset === offset)) return;
      remember();
      if (existing && existing.id !== found.chord.id) target.chords = target.chords.filter(chord => chord.id !== existing.id);
      found.block.chords = found.block.chords.filter(chord => chord.id !== found.chord.id);
      found.chord.offset = offset;
      target.chords.push(found.chord);
      feedback.textContent = `${found.chord.name} moved.`;
    } else if (choice.type === 'palette' && chordName.test(choice.name)) {
      remember();
      if (existing) existing.name = choice.name;
      else target.chords.push({id: id(), name: choice.name, offset});
      knownChords.add(choice.name);
      feedback.textContent = `${choice.name} placed.`;
    }
    selected = null;
    closePicker();
    renderAll(); sync();
  }
  function removeChord(chordId) {
    const found = findChord(chordId);
    if (!found) return;
    remember();
    found.block.chords = found.block.chords.filter(chord => chord.id !== chordId);
    selected = null;
    closePicker();
    renderAll(); sync();
    feedback.textContent = 'Chord removed.';
  }
  function showPicker(blockId, offset, anchor) {
    pendingTarget = {blockId, offset};
    const line = findBlock(blockId);
    const existing = line?.chords.find(chord => chord.offset === offset);
    picker.querySelector('strong').textContent = existing ? `Change ${existing.name}` : 'Add chord';
    const names = [...new Set([...line.chords.map(chord => chord.name), ...knownChords, 'C', 'G', 'D', 'Am', 'Em', 'F', 'A', 'E', 'Dm', 'Bm'])];
    palette.replaceChildren();
    names.forEach(name => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'palette-chord'; button.textContent = name;
      button.addEventListener('click', () => place(blockId, offset, {type: 'palette', name}));
      palette.append(button);
    });
    picker.hidden = false;
    const editorRect = editor.getBoundingClientRect();
    const rect = anchor.getBoundingClientRect();
    picker.style.top = `${rect.bottom - editorRect.top + 8}px`;
    picker.style.left = `${Math.max(0, Math.min(rect.left - editorRect.left, editor.clientWidth - 320))}px`;
  }
  function dragPayload(event, chordId) {
    dragging = {type: 'placed', id: chordId};
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('application/x-fretflow-chord', JSON.stringify(dragging));
  }
  function renderChords(line, layer, input) {
    layer.replaceChildren();
    const width = charWidth(input);
    [...line.chords].sort((a, b) => a.offset - b.offset).forEach(chord => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'sheet-chord'; button.textContent = chord.name;
      button.style.left = `${Math.max(0, chord.offset) * width}px`;
      button.draggable = true;
      button.setAttribute('aria-label', `${chord.name} chord. Click to change or move; drag to reposition.`);
      button.addEventListener('click', event => {
        event.stopPropagation();
        selected = {type: 'placed', id: chord.id};
        showPicker(line.id, chord.offset, button);
        feedback.textContent = `${chord.name} selected. Click the chord lane to move it, or choose a replacement.`;
      });
      button.addEventListener('dragstart', event => dragPayload(event, chord.id));
      layer.append(button);
    });
  }
  function adjustOffsets(line, nextText) {
    const old = line.text;
    let start = 0;
    while (start < old.length && start < nextText.length && old[start] === nextText[start]) start++;
    let oldEnd = old.length, newEnd = nextText.length;
    while (oldEnd > start && newEnd > start && old[oldEnd - 1] === nextText[newEnd - 1]) { oldEnd--; newEnd--; }
    const shift = newEnd - oldEnd;
    line.chords.forEach(chord => {
      if (chord.offset > start && chord.offset < oldEnd) chord.offset = start;
      else if (chord.offset >= oldEnd) chord.offset += shift;
      chord.offset = Math.max(0, Math.min(nextText.length, chord.offset));
    });
    line.text = nextText;
  }
  function focusLine(blockId, position = 0) {
    const input = canvas.querySelector(`.sheet-lyric[data-block-id="${blockId}"]`);
    if (input) { input.focus(); input.setSelectionRange(position, position); }
  }
  function insertBlock(afterId, block) {
    remember();
    const index = blocks.findIndex(item => item.id === afterId);
    blocks.splice(index + 1, 0, block);
    insertMenu.hidden = true;
    renderAll(); sync();
    if (block.kind === 'lyric') focusLine(block.id, block.text.length);
    else canvas.querySelector(`.tab-input[data-block-id="${block.id}"]`)?.focus();
  }
  function removeBlock(blockId) {
    remember();
    blocks = blocks.filter(block => block.id !== blockId);
    if (!blocks.length) blocks = [lyric()];
    closePicker();
    renderAll(); sync();
  }
  function splitLine(line, input) {
    const point = input.selectionStart;
    const tail = lyric(line.text.slice(point));
    line.chords.filter(chord => chord.offset >= point).forEach(chord => { chord.offset -= point; tail.chords.push(chord); });
    remember();
    line.chords = line.chords.filter(chord => chord.offset < point);
    line.text = line.text.slice(0, point);
    blocks.splice(blocks.indexOf(line) + 1, 0, tail);
    renderAll(); sync(); focusLine(tail.id);
  }
  function pasteLines(event, line, input) {
    const pasted = event.clipboardData?.getData('text/plain').replace(/\r\n?/g, '\n');
    if (!pasted?.includes('\n') && !pasted?.includes('[')) return;
    event.preventDefault();
    remember();
    if (!line.text && !line.chords.length && input.selectionStart === 0 && input.selectionEnd === 0) {
      blocks.splice(blocks.indexOf(line), 1, ...parse(pasted));
      renderAll(); sync();
      return;
    }
    const before = line.text.slice(0, input.selectionStart);
    const after = line.text.slice(input.selectionEnd);
    const parsed = parse(pasted);
    const first = parsed[0];
    const last = parsed[parsed.length - 1];
    const oldEnd = input.selectionEnd;
    const trailing = line.chords.filter(chord => chord.offset >= oldEnd);
    line.chords = line.chords.filter(chord => chord.offset < input.selectionStart);
    if (first.kind === 'lyric') {
      first.chords.forEach(chord => { chord.offset += before.length; line.chords.push(chord); });
      line.text = before + first.text;
      parsed.shift();
    } else line.text = before;
    if (last.kind === 'lyric' && last !== first) {
      last.text += after;
      trailing.forEach(chord => { chord.offset = last.text.length - after.length + chord.offset - oldEnd; last.chords.push(chord); });
    } else {
      const tail = lyric(after, trailing.map(chord => ({...chord, offset: chord.offset - oldEnd})));
      parsed.push(tail);
    }
    blocks.splice(blocks.indexOf(line) + 1, 0, ...parsed);
    renderAll(); sync();
  }
  function makeAction(label, onClick, className = 'sheet-line-action') {
    const button = document.createElement('button');
    button.type = 'button'; button.className = className; button.textContent = label;
    button.setAttribute('aria-label', label);
    button.addEventListener('click', onClick);
    return button;
  }
  function showInsertMenu(blockId, anchor) {
    closePicker();
    insertAfter = blockId;
    insertMenu.hidden = false;
    const editorRect = editor.getBoundingClientRect();
    const rect = anchor.getBoundingClientRect();
    insertMenu.style.top = `${rect.bottom - editorRect.top + 4}px`;
    insertMenu.style.left = `${Math.max(0, rect.left - editorRect.left)}px`;
  }
  function lineTools(block, index) {
    const tools = document.createElement('div');
    tools.className = 'sheet-line-tools';
    const add = makeAction('+', () => showInsertMenu(block.id, add));
    add.setAttribute('aria-label', `Insert after line ${index + 1}`);
    const remove = makeAction('×', () => removeBlock(block.id));
    remove.classList.add('sheet-remove');
    remove.setAttribute('aria-label', `Remove line ${index + 1}`);
    tools.append(add, remove);
    return tools;
  }
  function renderLyric(block, index) {
    const row = document.createElement('div');
    row.className = 'sheet-line';
    if (sectionName.test(block.text.trim()) && !block.chords.length) row.classList.add('sheet-section-line');
    const main = document.createElement('div');
    main.className = 'sheet-line-main';
    const layer = document.createElement('div');
    layer.className = 'sheet-chord-layer';
    layer.tabIndex = 0;
    layer.setAttribute('role', 'button');
    layer.setAttribute('aria-label', `Chord lane above lyric line ${index + 1}. Click to place a chord.`);
    const input = document.createElement('input');
    input.type = 'text'; input.className = 'sheet-lyric'; input.dataset.blockId = block.id;
    input.value = block.text; input.placeholder = index === 0 ? 'Type or paste lyrics here' : '';
    input.spellcheck = false;
    input.setAttribute('aria-label', `Song sheet line ${index + 1}`);
    input.style.width = `${Math.max(44, block.text.length + 4)}ch`;
    input.addEventListener('input', () => {
      remember(); adjustOffsets(block, input.value);
      input.style.width = `${Math.max(44, block.text.length + 4)}ch`;
      row.classList.toggle('sheet-section-line', sectionName.test(block.text.trim()) && !block.chords.length);
      renderChords(block, layer, input); closePicker(); sync();
    });
    layer.addEventListener('click', event => {
      if (event.target !== layer) return;
      const offset = offsetAtX(input, event.clientX);
      if (selected?.type === 'placed') place(block.id, offset, selected);
      else showPicker(block.id, offset, layer);
    });
    layer.addEventListener('keydown', event => {
      if (event.target !== layer || !['Enter', ' '].includes(event.key)) return;
      event.preventDefault();
      const offset = Math.min(block.text.length, input.selectionStart || 0);
      if (selected?.type === 'placed') place(block.id, offset, selected);
      else showPicker(block.id, offset, layer);
    });
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); splitLine(block, input); }
      else if (event.key === 'Escape') closePicker();
    });
    input.addEventListener('paste', event => pasteLines(event, block, input));
    main.addEventListener('dragover', event => {
      if (!event.dataTransfer.types.includes('application/x-fretflow-chord')) return;
      event.preventDefault(); row.classList.add('drag-over');
      event.dataTransfer.dropEffect = 'move';
      layer.style.setProperty('--drop-offset', `${offsetAtX(input, event.clientX) * charWidth(input)}px`);
    });
    main.addEventListener('dragleave', () => row.classList.remove('drag-over'));
    main.addEventListener('drop', event => {
      row.classList.remove('drag-over');
      const payload = event.dataTransfer.getData('application/x-fretflow-chord');
      if (!payload) return;
      event.preventDefault();
      try {
        const choice = JSON.parse(payload);
        if (choice.type === 'placed' && Number.isInteger(choice.id)) place(block.id, offsetAtX(input, event.clientX), choice);
      } catch (_) { /* Ignore unrelated drop data. */ }
    });
    main.append(layer, input);
    row.append(lineTools(block, index), main);
    renderChords(block, layer, input);
    return row;
  }
  function tabCells(value) { return value.endsWith('|') ? value.slice(0, -1) : value; }
  function tabWidth(block) { return Math.max(...block.rows.map(row => tabCells(row.value).length)); }
  function updateTabInputs(main, block, activeRow, caret) {
    const width = tabWidth(block);
    main.querySelectorAll('.tab-input').forEach((input, row) => {
      input.value = block.rows[row].value;
      input.style.width = `${Math.max(17, width + 1)}ch`;
    });
    const active = main.querySelectorAll('.tab-input')[activeRow];
    active.focus();
    active.setSelectionRange(caret, caret);
    sync();
  }
  function editTab(block, main, rowIndex, start, end, replacement, caret) {
    const width = Math.max(tabWidth(block), start + replacement.length);
    remember();
    block.rows.forEach(row => { row.value = tabCells(row.value).padEnd(width, '-') + '|'; });
    const cells = tabCells(block.rows[rowIndex].value).split('');
    for (let column = start; column < end; column++) cells[column] = '-';
    for (let column = 0; column < replacement.length; column++) cells[start + column] = replacement[column];
    block.rows[rowIndex].value = cells.join('') + '|';
    updateTabInputs(main, block, rowIndex, caret);
  }
  function renderTab(block, index) {
    const row = document.createElement('div');
    row.className = 'sheet-line sheet-tab-block';
    const main = document.createElement('div'); main.className = 'sheet-tab-rows';
    block.rows.forEach((tabRow, rowIndex) => {
      const label = document.createElement('label'); label.className = 'sheet-tab-row';
      const name = document.createElement('span'); name.textContent = `${tabNames[rowIndex]}|`;
      const input = document.createElement('input'); input.type = 'text'; input.className = 'tab-input';
      input.dataset.blockId = block.id; input.value = tabRow.value; input.spellcheck = false;
      input.style.width = `${Math.max(17, tabWidth(block) + 1)}ch`;
      input.setAttribute('aria-label', `${tabNames[rowIndex]} string tablature`);
      input.addEventListener('beforeinput', event => {
        const width = tabWidth(block);
        const start = Math.min(input.selectionStart ?? 0, width);
        const end = Math.min(input.selectionEnd ?? start, width);
        const type = event.inputType;
        event.preventDefault();
        if (['insertText', 'insertCompositionText', 'insertReplacementText'].includes(type) && /^[0-9xXhHpPbBrR~/\\().^*+\-]+$/.test(event.data || '')) {
          editTab(block, main, rowIndex, start, end, event.data, start + event.data.length);
        } else if (type.startsWith('delete')) {
          const backward = type.endsWith('Backward');
          const forward = type.endsWith('Forward');
          const from = start === end && backward ? Math.max(0, start - 1) : start;
          const to = start === end && forward ? Math.min(width, end + 1) : end;
          if (from < to) editTab(block, main, rowIndex, from, to, '', from);
        } else if (type.startsWith('insert')) {
          feedback.textContent = 'Use fret numbers or tab marks such as -, x, h, p, /, and ~.';
        }
      });
      input.addEventListener('paste', event => {
        event.preventDefault();
        const value = event.clipboardData?.getData('text/plain') || '';
        if (!/^[0-9xXhHpPbBrR~/\\().^*+\-]+$/.test(value)) {
          feedback.textContent = 'Paste one tab row at a time using fret numbers and tab marks.';
          return;
        }
        const width = tabWidth(block);
        const start = Math.min(input.selectionStart ?? 0, width);
        const end = Math.min(input.selectionEnd ?? start, width);
        editTab(block, main, rowIndex, start, end, value, start + value.length);
      });
      input.addEventListener('keydown', event => {
        if (event.key !== 'Enter') return;
        event.preventDefault();
        const next = main.querySelectorAll('.tab-input')[(rowIndex + 1) % tabNames.length];
        const column = Math.min(input.selectionStart ?? 0, tabWidth(block));
        next.focus(); next.setSelectionRange(column, column);
      });
      label.append(name, input); main.append(label);
    });
    row.append(lineTools(block, index), main);
    return row;
  }
  function renderAll() {
    canvas.replaceChildren();
    blocks.forEach((block, index) => canvas.append(block.kind === 'lyric' ? renderLyric(block, index) : renderTab(block, index)));
  }

  document.getElementById('add-lyric-line').addEventListener('click', () => insertBlock(blocks.at(-1).id, lyric()));
  document.getElementById('add-tab-block').addEventListener('click', () => insertBlock(blocks.at(-1).id, tab()));
  document.getElementById('add-section-line').addEventListener('click', () => insertBlock(blocks.at(-1).id, lyric('Verse 1')));
  insertMenu.querySelectorAll('[data-insert]').forEach(button => button.addEventListener('click', () => {
    const type = button.dataset.insert;
    insertBlock(insertAfter, type === 'tab' ? tab() : lyric(type === 'section' ? 'Verse 1' : ''));
  }));
  document.getElementById('close-chord-picker').addEventListener('click', closePicker);
  document.getElementById('use-custom-chord').addEventListener('click', () => {
    const name = customChord.value.trim();
    if (!chordName.test(name)) { feedback.textContent = 'Use a chord such as F#m7, Bb, or G/B.'; customChord.focus(); return; }
    if (pendingTarget) place(pendingTarget.blockId, pendingTarget.offset, {type: 'palette', name});
    customChord.value = '';
  });
  customChord.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); document.getElementById('use-custom-chord').click(); } });
  undoButton.addEventListener('click', undo);
  methodButtons.forEach(button => button.addEventListener('click', () => selectMode(button.dataset.sheetMode)));
  source.addEventListener('input', () => { updateCount(); asciiError.textContent = ''; });
  document.getElementById('use-pasted-lyrics').addEventListener('click', () => {
    const pasted = pasteLyrics.value.replace(/\r\n?/g, '\n').trim();
    if (!pasted) { error.textContent = 'Paste some lyrics first.'; pasteLyrics.focus(); return; }
    if (pasted.length > 50000) { error.textContent = 'The song sheet must be 50,000 characters or fewer.'; pasteLyrics.focus(); return; }
    if (source.value.trim() && !window.confirm('Replace the current song sheet with these lyrics? You can undo this before saving.')) return;
    const normalized = pasted.split('\n').map(line => line.replace(/^\[((?:verse|chorus|bridge|intro|outro|pre-chorus|instrumental|solo)(?:\s+\d+)?)\]$/i, '$1')).join('\n');
    remember();
    blocks = parse(normalized);
    closePicker();
    renderAll(); sync();
    pasteLyrics.value = '';
    pasteLyrics.closest('details').open = false;
    error.textContent = '';
    feedback.textContent = 'Lyrics placed on the sheet. Click a chord lane to add chords.';
    focusLine(blocks.find(block => block.kind === 'lyric')?.id);
  });
  document.addEventListener('dragend', () => { dragging = null; canvas.querySelectorAll('.drag-over').forEach(row => row.classList.remove('drag-over')); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape') { closePicker(); insertMenu.hidden = true; selected = null; } });
  document.addEventListener('click', event => {
    if (!picker.hidden && !picker.contains(event.target) && !event.target.closest('.sheet-chord-layer')) closePicker();
    if (!insertMenu.hidden && !insertMenu.contains(event.target) && !event.target.closest('.sheet-line-action')) insertMenu.hidden = true;
  });
  form.addEventListener('submit', event => {
    if (form.dataset.inputMode === 'visual') sync();
    if (!source.value.trim() || source.value.length > 50000) {
      event.preventDefault();
      const target = form.dataset.inputMode === 'ascii' ? asciiError : error;
      target.dataset.kind = source.value.length > 50000 ? 'length' : 'empty';
      target.textContent = source.value.length > 50000 ? 'The song sheet must be 50,000 characters or fewer.' : 'Add lyrics, chords, or tab before saving.';
      (form.dataset.inputMode === 'ascii' ? source : editor).scrollIntoView({behavior: 'smooth', block: 'start'});
    }
  });

  blocks = parse(source.value);
  source.required = false;
  form.classList.add('visual-editor-ready');
  form.dataset.inputMode = modeInput.value === 'ascii' ? 'ascii' : 'visual';
  methodButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.sheetMode === form.dataset.inputMode)));
  methodChooser.hidden = false;
  editor.hidden = false;
  renderAll();
  if (form.dataset.inputMode === 'visual') sync();
  else updateCount();
})();
