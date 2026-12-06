(() => {
  const form = document.getElementById('song-form');
  const source = document.getElementById('id_content');
  const editor = document.getElementById('visual-song-editor');
  if (!form || !source || !editor) return;

  const blockList = document.getElementById('song-blocks');
  const palette = document.getElementById('chord-palette');
  const customChord = document.getElementById('custom-chord');
  const feedback = document.getElementById('chord-feedback');
  const error = document.getElementById('editor-error');
  const count = document.getElementById('editor-count');
  const chordName = /^[A-G](?:#|b)?(?:maj7|sus2|sus4|add9|dim|aug|m7|m|7)?(?:\/[A-G](?:#|b)?)?$/;
  const marker = /\[([^\]\n]+)\]/g;
  const tabNames = ['e', 'B', 'G', 'D', 'A', 'E'];
  const tabLine = /^\s*([eEADGB])\s*\|(.*)$/i;
  let nextId = 1;
  const id = () => nextId++;
  let blocks = [];
  let selected = null;
  let pendingTarget = null;
  let draggingChoice = null;

  function lyric(text = '', chords = []) { return {id: id(), kind: 'lyric', text, chords}; }
  function tab(rows = tabNames.map(name => ({prefix: `${name}|`, value: '----------------|'}))) {
    return {id: id(), kind: 'tab', rows};
  }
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
    const lines = raw.replace(/\r\n?/g, '\n').split('\n');
    const parsed = [];
    for (let index = 0; index < lines.length; index++) {
      const six = lines.slice(index, index + 6).map(line => tabLine.exec(line));
      if (six.length === 6 && six.every((match, row) => match && match[1] === tabNames[row])) {
        parsed.push(tab(six.map((match, row) => ({prefix: lines[index + row].slice(0, lines[index + row].indexOf('|') + 1), value: match[2]}))));
        index += 5;
      } else parsed.push(parseLyric(lines[index]));
    }
    return parsed.length ? parsed : [lyric()];
  }
  function serializeLyric(line) {
    const sorted = [...line.chords].sort((a, b) => a.offset - b.offset || a.id - b.id);
    let raw = '';
    let cursor = 0;
    for (const chord of sorted) {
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
  function sync() {
    source.value = serialize();
    count.textContent = `${source.value.length.toLocaleString()} / 50,000 characters`;
    count.classList.toggle('over-limit', source.value.length > 50000);
    if (source.value.length <= 50000 && error.dataset.kind === 'length') {
      error.textContent = '';
      error.dataset.kind = '';
    }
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
  function updateSelection() {
    document.querySelectorAll('.palette-chord').forEach(button => {
      button.classList.toggle('is-selected', selected?.type === 'palette' && selected.name === button.dataset.chord);
      button.setAttribute('aria-pressed', selected?.type === 'palette' && selected.name === button.dataset.chord ? 'true' : 'false');
    });
    document.querySelectorAll('.placed-chord').forEach(button => {
      button.classList.toggle('is-selected', selected?.type === 'placed' && selected.id === Number(button.dataset.chordId));
      button.setAttribute('aria-pressed', selected?.type === 'placed' && selected.id === Number(button.dataset.chordId) ? 'true' : 'false');
    });
    document.querySelectorAll('.word-slot').forEach(slot => {
      slot.classList.toggle('is-target', pendingTarget?.blockId === Number(slot.dataset.blockId) && pendingTarget?.offset === Number(slot.dataset.offset));
    });
  }
  function place(blockId, offset, choice) {
    const target = findBlock(blockId);
    if (!target || target.kind !== 'lyric') return;
    const existing = target.chords.find(chord => chord.offset === offset);
    if (choice.type === 'placed') {
      const found = findChord(choice.id);
      if (!found) return;
      if (found.block.id === blockId && found.chord.offset === offset) return;
      const oldOffset = found.chord.offset;
      const oldBlock = found.block;
      if (existing && existing.id !== found.chord.id) {
        existing.offset = oldOffset;
        if (oldBlock !== target) {
          target.chords = target.chords.filter(chord => chord.id !== existing.id);
          oldBlock.chords.push(existing);
        }
      }
      if (oldBlock !== target) {
        oldBlock.chords = oldBlock.chords.filter(chord => chord.id !== found.chord.id);
        target.chords.push(found.chord);
      }
      found.chord.offset = offset;
      feedback.textContent = `Moved ${found.chord.name} to the new position.`;
    } else {
      if (existing) target.chords = target.chords.filter(chord => chord.id !== existing.id);
      target.chords.push({id: id(), name: choice.name, offset});
      feedback.textContent = `${choice.name} placed above the lyric.`;
    }
    selected = null;
    pendingTarget = null;
    renderAll();
    sync();
  }
  function chooseTarget(blockId, offset) {
    if (selected) place(blockId, offset, selected);
    else {
      pendingTarget = {blockId, offset};
      feedback.textContent = 'Position selected. Choose a chord above to place it here.';
      updateSelection();
    }
  }
  function dragPayload(event, choice) {
    draggingChoice = choice;
    event.dataTransfer.effectAllowed = choice.type === 'placed' ? 'move' : 'copy';
    const json = JSON.stringify(choice);
    event.dataTransfer.setData('application/x-fretflow-chord', json);
    event.dataTransfer.setData('text/plain', json);
  }
  function wordSlot(line, offset, label, attached) {
    const slot = document.createElement('div');
    slot.className = 'word-slot';
    slot.dataset.blockId = line.id;
    slot.dataset.offset = offset;
    const chordLane = document.createElement('div');
    chordLane.className = 'word-chords';
    attached.forEach(chord => {
      const wrap = document.createElement('span');
      wrap.className = 'placed-chord-wrap';
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'placed-chord';
      chip.draggable = true;
      chip.dataset.chordId = chord.id;
      chip.textContent = chord.name;
      chip.setAttribute('aria-label', `Move ${chord.name} chord`);
      chip.addEventListener('click', () => {
        if (pendingTarget) place(pendingTarget.blockId, pendingTarget.offset, {type: 'placed', id: chord.id});
        else {
          selected = {type: 'placed', id: chord.id};
          feedback.textContent = `${chord.name} selected. Tap another word to move it.`;
          updateSelection();
        }
      });
      chip.addEventListener('dragstart', event => dragPayload(event, {type: 'placed', id: chord.id}));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'remove-placed-chord';
      remove.textContent = '×';
      remove.setAttribute('aria-label', `Remove ${chord.name} chord`);
      remove.addEventListener('click', () => {
        line.chords = line.chords.filter(item => item.id !== chord.id);
        selected = null;
        pendingTarget = null;
        renderAll();
        sync();
      });
      wrap.append(chip, remove);
      chordLane.append(wrap);
    });
    const target = document.createElement('button');
    target.type = 'button';
    target.className = 'word-target';
    target.textContent = label;
    target.setAttribute('aria-label', `Place chord before ${label === 'End' ? 'end of line' : label}`);
    target.addEventListener('click', () => chooseTarget(line.id, offset));
    slot.addEventListener('dragover', event => { event.preventDefault(); slot.classList.add('drag-over'); event.dataTransfer.dropEffect = draggingChoice?.type === 'placed' ? 'move' : 'copy'; });
    slot.addEventListener('dragleave', event => { if (!slot.contains(event.relatedTarget)) slot.classList.remove('drag-over'); });
    slot.addEventListener('drop', event => {
      event.preventDefault();
      slot.classList.remove('drag-over');
      draggingChoice = null;
      try {
        const choice = JSON.parse(event.dataTransfer.getData('application/x-fretflow-chord') || event.dataTransfer.getData('text/plain'));
        if ((choice.type === 'palette' && chordName.test(choice.name)) || (choice.type === 'placed' && Number.isInteger(choice.id))) place(line.id, offset, choice);
      } catch (_) { /* Ignore unrelated drag data. */ }
    });
    slot.append(chordLane, target);
    return slot;
  }
  function renderTargets(line, lane) {
    lane.replaceChildren();
    const words = [...line.text.matchAll(/\S+/g)].map(match => ({text: match[0], offset: match.index}));
    if (!words.length) {
      lane.append(wordSlot(line, 0, 'Start of line', line.chords));
      updateSelection();
      return;
    }
    const buckets = words.map(() => []);
    const trailing = [];
    for (const chord of line.chords) {
      const index = words.findIndex(word => word.offset >= chord.offset);
      if (index < 0) trailing.push(chord);
      else buckets[index].push(chord);
    }
    words.forEach((word, index) => lane.append(wordSlot(line, word.offset, word.text, buckets[index])));
    lane.append(wordSlot(line, line.text.length, 'End', trailing));
    updateSelection();
  }
  function adjustOffsets(line, nextText) {
    const old = line.text;
    let start = 0;
    while (start < old.length && start < nextText.length && old[start] === nextText[start]) start++;
    let oldEnd = old.length;
    let newEnd = nextText.length;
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
    const input = blockList.querySelector(`.lyric-input[data-block-id="${blockId}"]`);
    if (input) { input.focus(); input.setSelectionRange(position, position); }
  }
  function insertBlock(afterId, block) {
    const index = blocks.findIndex(item => item.id === afterId);
    blocks.splice(index + 1, 0, block);
    renderAll();
    sync();
    if (block.kind === 'lyric') focusLine(block.id);
    else blockList.querySelector(`.tab-input[data-block-id="${block.id}"]`)?.focus();
  }
  function pasteLines(event, line, input) {
    const pasted = event.clipboardData?.getData('text/plain').replace(/\r\n?/g, '\n');
    if (!pasted?.includes('\n')) return;
    event.preventDefault();
    const before = line.text.slice(0, input.selectionStart);
    const after = line.text.slice(input.selectionEnd);
    const parts = pasted.split('\n');
    const oldEnd = input.selectionEnd;
    const oldChords = line.chords;
    line.text = before + parts[0];
    line.chords = oldChords.filter(chord => chord.offset < input.selectionStart);
    const additions = parts.slice(1).map(text => lyric(text));
    const last = additions[additions.length - 1];
    last.text += after;
    oldChords.filter(chord => chord.offset >= oldEnd).forEach(chord => {
      chord.offset = parts[parts.length - 1].length + chord.offset - oldEnd;
      last.chords.push(chord);
    });
    const index = blocks.indexOf(line);
    blocks.splice(index + 1, 0, ...additions);
    renderAll();
    sync();
    focusLine(last.id, parts[parts.length - 1].length);
  }
  function splitLine(line, input) {
    const point = input.selectionStart;
    const tail = lyric(line.text.slice(point), []);
    line.chords.filter(chord => chord.offset >= point).forEach(chord => { chord.offset -= point; tail.chords.push(chord); });
    line.chords = line.chords.filter(chord => chord.offset < point);
    line.text = line.text.slice(0, point);
    insertBlock(line.id, tail);
  }
  function removeBlock(blockId) {
    blocks = blocks.filter(block => block.id !== blockId);
    if (!blocks.length) blocks = [lyric()];
    selected = null;
    pendingTarget = null;
    renderAll();
    sync();
  }
  function actionButton(text, onClick, className = 'text-button') {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = className;
    button.textContent = text;
    button.addEventListener('click', onClick);
    return button;
  }
  function renderLyric(block, index) {
    const card = document.createElement('section');
    card.className = 'song-block lyric-block';
    const header = document.createElement('div');
    header.className = 'song-block-header';
    const title = document.createElement('h3');
    title.textContent = `Lyric line ${index + 1}`;
    const actions = document.createElement('div');
    actions.className = 'song-block-actions';
    actions.append(
      actionButton('Add line below', () => insertBlock(block.id, lyric())),
      actionButton('Insert tab below', () => insertBlock(block.id, tab())),
      actionButton('Remove line', () => removeBlock(block.id), 'text-button danger-link'),
    );
    header.append(title, actions);
    const lane = document.createElement('div');
    lane.className = 'lyric-target-lane';
    lane.setAttribute('aria-label', `Chord positions for lyric line ${index + 1}`);
    const label = document.createElement('label');
    label.className = 'lyric-input-label';
    label.textContent = 'Lyrics';
    const input = document.createElement('input');
    input.type = 'text';
    input.className = 'lyric-input';
    input.dataset.blockId = block.id;
    input.value = block.text;
    input.placeholder = index === 0 ? 'Type or paste a lyric line' : 'Type lyrics here';
    input.setAttribute('aria-label', `Lyrics for line ${index + 1}`);
    input.addEventListener('input', () => { adjustOffsets(block, input.value); renderTargets(block, lane); sync(); });
    input.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); splitLine(block, input); } });
    input.addEventListener('paste', event => pasteLines(event, block, input));
    label.append(input);
    renderTargets(block, lane);
    card.append(header, lane, label);
    return card;
  }
  function renderTab(block, index) {
    const card = document.createElement('section');
    card.className = 'song-block tab-block';
    const header = document.createElement('div');
    header.className = 'song-block-header';
    const title = document.createElement('h3');
    title.textContent = `Guitar tab ${index + 1}`;
    const actions = document.createElement('div');
    actions.className = 'song-block-actions';
    actions.append(
      actionButton('Add line below', () => insertBlock(block.id, lyric())),
      actionButton('Insert tab below', () => insertBlock(block.id, tab())),
      actionButton('Remove tab', () => removeBlock(block.id), 'text-button danger-link'),
    );
    header.append(title, actions);
    const rows = document.createElement('div');
    rows.className = 'tab-rows';
    block.rows.forEach((row, rowIndex) => {
      const label = document.createElement('label');
      label.className = 'tab-row';
      const name = document.createElement('span');
      name.textContent = tabNames[rowIndex];
      const input = document.createElement('input');
      input.type = 'text';
      input.className = 'tab-input';
      input.dataset.blockId = block.id;
      input.value = row.value;
      input.spellcheck = false;
      input.setAttribute('aria-label', `${tabNames[rowIndex]} string tab notes`);
      input.addEventListener('input', () => { row.value = input.value; sync(); });
      label.append(name, input);
      rows.append(label);
    });
    card.append(header, rows);
    return card;
  }
  function renderAll() {
    blockList.replaceChildren();
    blocks.forEach((block, index) => blockList.append(block.kind === 'lyric' ? renderLyric(block, index) : renderTab(block, index)));
    updateSelection();
  }
  function bindPalette(button) {
    button.addEventListener('click', () => {
      const choice = {type: 'palette', name: button.dataset.chord};
      if (pendingTarget) place(pendingTarget.blockId, pendingTarget.offset, choice);
      else {
        selected = choice;
        feedback.textContent = `${choice.name} selected. Tap a lyric word or drag the chord onto it.`;
        updateSelection();
      }
    });
    button.addEventListener('dragstart', event => dragPayload(event, {type: 'palette', name: button.dataset.chord}));
  }

  palette.querySelectorAll('.palette-chord').forEach(bindPalette);
  document.addEventListener('dragend', () => { draggingChoice = null; document.querySelectorAll('.drag-over').forEach(slot => slot.classList.remove('drag-over')); });
  document.getElementById('use-custom-chord').addEventListener('click', () => {
    const name = customChord.value.trim();
    if (!chordName.test(name)) {
      feedback.textContent = 'Enter a chord such as F#m7, Bb, or G/B.';
      customChord.focus();
      return;
    }
    let button = [...palette.querySelectorAll('.palette-chord')].find(item => item.dataset.chord === name);
    if (!button) {
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'palette-chord';
      button.dataset.chord = name;
      button.draggable = true;
      button.textContent = name;
      bindPalette(button);
      palette.append(button);
    }
    button.click();
    customChord.value = '';
  });
  customChord.addEventListener('keydown', event => {
    if (event.key === 'Enter') { event.preventDefault(); document.getElementById('use-custom-chord').click(); }
  });
  document.getElementById('add-lyric-line').addEventListener('click', () => insertBlock(blocks[blocks.length - 1].id, lyric()));
  document.getElementById('add-tab-block').addEventListener('click', () => insertBlock(blocks[blocks.length - 1].id, tab()));
  form.addEventListener('submit', event => {
    sync();
    if (!source.value.trim() || source.value.length > 50000) {
      event.preventDefault();
      error.dataset.kind = source.value.length > 50000 ? 'length' : 'empty';
      error.textContent = source.value.length > 50000 ? 'The song sheet must be 50,000 characters or fewer.' : 'Add lyrics or tab before saving.';
      editor.scrollIntoView({behavior: 'smooth', block: 'start'});
    }
  });

  blocks = parse(source.value);
  source.required = false;
  form.classList.add('visual-editor-ready');
  editor.hidden = false;
  renderAll();
  sync();
})();
