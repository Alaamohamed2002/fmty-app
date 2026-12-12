/* استراحة: a memory game and a numbers game, both fully offline.

   Nothing here talks to a server: two small games to rest her brain with.
*/
(function () {
  'use strict';

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  /* ---------- flip and match ---------- */

  var FACES = ['🌙', '⭐', '🕌', '📖', '🕋', '🌿', '💡', '🎁'];
  var memory = { open: [], matched: 0, moves: 0, locked: false };

  function shuffle(items) {
    var copy = items.slice();
    for (var i = copy.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var temp = copy[i];
      copy[i] = copy[j];
      copy[j] = temp;
    }
    return copy;
  }

  function memoryStart() {
    var deck = shuffle(FACES.concat(FACES));
    memory = { open: [], matched: 0, moves: 0, locked: false };
    var host = $('#memory-grid');
    if (!host) return;
    host.innerHTML = deck.map(function (face, index) {
      return '<button class="mcard" type="button" data-card="' + index + '" data-face="' + face + '" aria-label="' + T('كارت', 'Card') + '"><span>' + face + '</span></button>';
    }).join('');
    memoryUpdate();
  }

  function memoryUpdate() {
    var moves = $('#memory-moves');
    if (moves) moves.textContent = T(memory.moves + ' حركة · ' + memory.matched + ' من ٨ جوازات',
      memory.moves + ' moves · ' + memory.matched + ' of 8 pairs');
    var done = $('#memory-done');
    if (done) done.hidden = memory.matched < 8;
  }

  function memoryFlip(card) {
    if (memory.locked || card.classList.contains('open') || card.classList.contains('matched')) return;
    card.classList.add('open');
    memory.open.push(card);
    if (memory.open.length < 2) return;
    memory.moves += 1;
    var pair = memory.open;
    if (pair[0].dataset.face === pair[1].dataset.face) {
      pair.forEach(function (node) { node.classList.add('matched'); });
      memory.open = [];
      memory.matched += 1;
      memoryUpdate();
      return;
    }
    memory.locked = true;
    setTimeout(function () {
      pair.forEach(function (node) { node.classList.remove('open'); });
      memory.open = [];
      memory.locked = false;
      memoryUpdate();
    }, 700);
  }

  /* ---------- numbers (2048 in spirit) ---------- */

  var numbers = { grid: [], score: 0, over: false };

  function emptyGrid() {
    var grid = [];
    for (var i = 0; i < 16; i++) grid.push(0);
    return grid;
  }

  function addTile() {
    var free = [];
    numbers.grid.forEach(function (value, index) { if (!value) free.push(index); });
    if (!free.length) return;
    var spot = free[Math.floor(Math.random() * free.length)];
    numbers.grid[spot] = Math.random() < 0.9 ? 2 : 4;
  }

  function numbersStart() {
    numbers = { grid: emptyGrid(), score: 0, over: false };
    addTile();
    addTile();
    numbersDraw();
  }

  function numbersDraw() {
    var host = $('#numbers-grid');
    if (!host) return;
    host.innerHTML = numbers.grid.map(function (value) {
      var size = value >= 1024 ? 'xs' : (value >= 128 ? 'sm' : '');
      return '<div class="tile v' + (value || 0) + ' ' + size + '">' + (value ? value : '') + '</div>';
    }).join('');
    var score = $('#numbers-score');
    if (score) score.textContent = T('نقطتك: ' + numbers.score, 'Score: ' + numbers.score);
    var over = $('#numbers-over');
    if (over) over.hidden = !numbers.over;
  }

  function slide(line) {
    var values = line.filter(function (value) { return value; });
    var out = [];
    for (var i = 0; i < values.length; i++) {
      if (values[i] === values[i + 1]) {
        out.push(values[i] * 2);
        numbers.score += values[i] * 2;
        i += 1;
      } else {
        out.push(values[i]);
      }
    }
    while (out.length < 4) out.push(0);
    return out;
  }

  function numbersMove(direction) {
    if (numbers.over) return;
    var before = numbers.grid.join(',');
    var grid = numbers.grid;
    var rows = [];
    for (var r = 0; r < 4; r++) {
      var line = [];
      for (var c = 0; c < 4; c++) {
        line.push(direction === 'left' || direction === 'right' ? grid[r * 4 + c] : grid[c * 4 + r]);
      }
      if (direction === 'right' || direction === 'down') line.reverse();
      var slid = slide(line);
      if (direction === 'right' || direction === 'down') slid.reverse();
      rows.push(slid);
    }
    var next = emptyGrid();
    for (var i = 0; i < 4; i++) {
      for (var j = 0; j < 4; j++) {
        if (direction === 'left' || direction === 'right') next[i * 4 + j] = rows[i][j];
        else next[j * 4 + i] = rows[i][j];
      }
    }
    numbers.grid = next;
    if (numbers.grid.join(',') !== before) addTile();
    numbers.over = !numbersCanMove();
    numbersDraw();
  }

  function numbersCanMove() {
    if (numbers.grid.indexOf(0) !== -1) return true;
    for (var r = 0; r < 4; r++) {
      for (var c = 0; c < 4; c++) {
        var value = numbers.grid[r * 4 + c];
        if (c < 3 && value === numbers.grid[r * 4 + c + 1]) return true;
        if (r < 3 && value === numbers.grid[(r + 1) * 4 + c]) return true;
      }
    }
    return false;
  }

  /* ---------- tabs and wiring ---------- */

  function showTab(name) {
    document.querySelectorAll('[data-rest-tab]').forEach(function (tab) {
      tab.classList.toggle('on', tab.getAttribute('data-rest-tab') === name);
    });
    document.querySelectorAll('[data-rest-panel]').forEach(function (panel) {
      panel.hidden = panel.getAttribute('data-rest-panel') !== name;
    });
    if (name === 'memory' && !$('#memory-grid').children.length) memoryStart();
    if (name === 'numbers' && !$('#numbers-grid').children.length) numbersStart();
  }

  function boot() {
    var view = $('#view');
    if (view) {
      view.addEventListener('click', function (event) {
        var tab = event.target.closest('[data-rest-tab]');
        if (tab) { showTab(tab.getAttribute('data-rest-tab')); return; }
        var card = event.target.closest('[data-card]');
        if (card) { memoryFlip(card); return; }
        var move = event.target.closest('[data-move]');
        if (move) { numbersMove(move.getAttribute('data-move')); return; }
        if (event.target.closest('#memory-new')) { memoryStart(); return; }
        if (event.target.closest('#numbers-new')) { numbersStart(); }
      });
    }
    document.addEventListener('keydown', function (event) {
      var panel = document.querySelector('[data-rest-panel="numbers"]');
      if (!panel || panel.hidden) return;
      var map = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' };
      if (map[event.key]) {
        event.preventDefault();
        numbersMove(map[event.key]);
      }
    });
    document.addEventListener('fmty:lang', function () { memoryUpdate(); numbersDraw(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
