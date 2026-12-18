/* Feedback form for the market-test pages.
   Answers are saved by market-tests/server.py when the page is opened on this
   computer, and by a Google Sheet (see config.js) when it is published. */
(function () {
  const form = document.getElementById('feedback-form');
  if (!form) return;
  const thanks = document.getElementById('feedback-thanks');
  const error = document.getElementById('feedback-error');
  const submit = form.querySelector('button[type="submit"]');
  const more = document.getElementById('feedback-more');
  const prompt = document.getElementById('feedback-prompt');
  const comment = document.getElementById('feedback-comment');
  // one answer per product page, so the two test pages don't affect each other
  const PAGE = form.dataset.page;
  const SENT_KEY = 'nollis-feedback-sent-' + PAGE;
  const ID_KEY = 'nollis-feedback-id-' + PAGE;
  const LOCAL = ['localhost', '127.0.0.1', '[::1]'].indexOf(location.hostname) !== -1;
  const ENDPOINT = LOCAL ? '/feedback' : (window.NOLLIS_SHEET_URL || '');
  const PROMPTS = {
    yes: ['What convinced you?', 'What did you like most?'],
    no: ['What would change your mind?', 'What held you back?']
  };

  function read(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }
  function write(key, value) {
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, value);
    } catch (e) {}
  }

  // The answer is saved as soon as it is picked; "Send feedback" only
  // adds the comment and marks the response as finished.
  let id = read(ID_KEY);
  let saved = { choice: '', comment: '' };
  let queue = Promise.resolve();

  function newId() {
    const bytes = new Uint8Array(8);
    (window.crypto || window.msCrypto).getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
  }

  function save(sent) {
    function run() {
      if (!ENDPOINT) return Promise.reject(new Error('no endpoint'));
      if (!id) {
        id = newId();
        write(ID_KEY, id);
      }
      const body = {
        id: id,
        page: PAGE,
        choice: form.elements.choice.value,
        comment: comment.value.trim(),
        sent: !!sent
      };
      // Google's script address cannot answer a cross-site request with the
      // headers fetch needs, so published pages send plain text and do not
      // read the reply; the page picks the id itself.
      const options = { method: 'POST', body: JSON.stringify(body) };
      if (LOCAL) {
        options.headers = { 'Content-Type': 'application/json' };
      } else {
        options.mode = 'no-cors';
        options.headers = { 'Content-Type': 'text/plain;charset=utf-8' };
      }
      return fetch(ENDPOINT, options).then(function (res) {
        if (LOCAL && !res.ok) throw new Error('bad status');
        saved = { choice: body.choice, comment: body.comment };
      });
    }
    // one request at a time, so the first save has an id before the next
    queue = queue.then(run, run);
    queue.catch(function () {});
    return queue;
  }

  function showThanks() {
    form.hidden = true;
    thanks.hidden = false;
  }
  if (read(SENT_KEY)) showThanks();

  function fail(msg) {
    error.textContent = msg;
    error.hidden = false;
  }

  form.addEventListener('change', function (ev) {
    if (ev.target.name !== 'choice') return;
    error.hidden = true;
    const p = PROMPTS[form.elements.choice.value];
    if (!p) return;
    prompt.textContent = p[0];
    comment.placeholder = p[1];
    more.hidden = false;
    save(false);
  });

  comment.addEventListener('blur', function () {
    if (form.elements.choice.value && comment.value.trim() !== saved.comment) save(false);
  });

  // keep a half-typed comment if the tab is closed
  function flush() {
    const choice = form.elements.choice.value;
    if (!choice || !id || !ENDPOINT || !navigator.sendBeacon) return;
    if (comment.value.trim() === saved.comment) return;
    const body = { id: id, page: PAGE, choice: choice, comment: comment.value.trim(), sent: false };
    navigator.sendBeacon(ENDPOINT, new Blob([JSON.stringify(body)], { type: LOCAL ? 'application/json' : 'text/plain;charset=utf-8' }));
    saved.comment = body.comment;
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') flush();
  });
  window.addEventListener('pagehide', flush);

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    error.hidden = true;
    if (!form.elements.choice.value) { fail('Please choose whether you would buy it.'); return; }
    submit.disabled = true;
    save(true).then(function () {
      write(SENT_KEY, '1');
      showThanks();
      thanks.focus();
    }).catch(function () {
      submit.disabled = false;
      fail('Sorry, that did not send. Please try again.');
    });
  });

  document.getElementById('feedback-again').addEventListener('click', function () {
    write(SENT_KEY, null);
    write(ID_KEY, null);
    id = null;
    saved = { choice: '', comment: '' };
    form.reset();
    more.hidden = true;
    error.hidden = true;
    submit.disabled = false;
    thanks.hidden = true;
    form.hidden = false;
    form.querySelector('input[name="choice"]').focus();
  });
})();
