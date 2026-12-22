/* OpenEXA — the Access page's request form (access.html; loaded after site.js).
   No backend: the visitor's own mail app sends the email (CSP form-action 'none'), or a configured endpoint
   (form[data-endpoint]) receives it. The addressee is shown as "OpenEXA", never as the inbox address.
   The letter is on the page from the start and writes itself as the visitor types: each blank fills with their words, the
   part they are typing is marked (with a tick in the margin beside it), a part left empty is drawn dashed (it will be left
   out). When it is prepared it becomes the exact text of the draft (.is-final), and its frame is drawn shut (.is-closed).
   Without JavaScript it is the letter's form with its blanks.
   No browser bubble: the form says what is missing in its own words, under the field, marks the field's blank in the
   letter and focuses the first one. No kind of request is chosen for the visitor.
   22 Dec 2026: six kinds, each with an address of its own; two of them ask for documents (Proof and Trust lead there).
   A kind asks only what it needs: the assets are asked of those who would run a lifecycle or invest, and are in no other
   letter; the two document kinds say in their place who the documents are for. Every prepared letter can be opened in the
   mail app or copied, text and address. It is never cut: a mail link holds LINK characters, counted as they are encoded
   (a Japanese letter takes nine); the note before the button says so while the visitor types, and a longer letter is
   copied, into an email with the address and the subject filled in. One path at a time: following a link to another path
   opens the form again on it and takes the old email back. What has been entered outlives a reload and a way back, as it
   was last left (this visit's one request, kept for this tab alone). Where a browser will not copy, what was asked for is
   selected on the page (the address too: written out only then). */
(function () {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const CONTACT = document.body.dataset.contact || 'access@openexa.com'; // the inbox: data-contact on <body>
  // what each kind asks for, in the letter's words (the three documents are named as Proof names them)
  const ASK = {
    'Bring a lifecycle': 'bring a lifecycle to OpenEXA and scope it against the six traits.',
    'Manager platform': 'talk about deploying our own agents on OpenEXA’s eight layers.',
    'Platform partnership': 'talk about connecting a rail, a feed or a channel to a lifecycle.',
    'Qualified investor': 'talk about the qualified-investor path for Lifecycle 01.',
    'Confirmations and ledger': 'request the broker’s confirmations, the reconciliation reports and the agents’ own record for the ten sessions.',
    'Compliance review': 'review OpenEXA with our compliance team, and request material for that review.',
  };
  // the kinds that ask for documents, and what their message field suggests
  const DOCS = { 'Confirmations and ledger': 'Which sessions, or all ten…', 'Compliance review': 'What your team needs to see…' };
  const about = kind => (DOCS[kind] ? 'OpenEXA documents' : 'OpenEXA introduction');
  // Chrome and Edge on Windows do not open a link over 2,048 characters, Outlook stops a little sooner; phones and Macs take more
  const LINK = 1900;
  const enc = s => encodeURIComponent(s.toWellFormed ? s.toWellFormed() : s); // half an emoji, cut by the field's own limit, would throw
  // a2: the subject as the letter shows it: the dot ends a line, never starts one (the mailto's subject has a plain space);
  // the ask's last word keeps the one before it (no lone "traits." at 768). Display only: the draft keeps plain spaces
  const subj = kind => about(kind) + (kind ? '\u00a0· ' + kind : '');
  const tail = s => s.replace(/ (\S+)$/, '\u00a0$1');
  // hc19: nor on a short word (display only)
  const tie = s => s.replace(/\b(a|an|and|at|for|in|of|on|or|the|to) /gi, '$1\u00a0');

  /* ---------------- forms (no backend: mailto handoff or configured endpoint) ---------------- */
  $$('form[data-access]').forEach(form => {
    const result = $('.form-ok', form.parentElement);
    const endpoint = form.dataset.endpoint;
    const submit = $('button[type="submit"]', form);
    const submitLabel = $('[data-submit-label]', form);
    const errorBox = $('[data-form-error]', form);
    const note = $('[data-form-note]', form);
    const name = $('input[name="name"]', form);
    const tick = $('input[name="accredited"]', form);
    const seg = $('.seg', form);
    const letter = $('[data-letter]');
    const letterBody = letter && $('[data-letter-body]', letter);
    if (!result || !submit || !errorBox) {
      console.error('OpenEXA introduction form is missing its result, submit or error element.');
      return;
    }
    if (endpoint) {
      if (submitLabel) submitLabel.textContent = 'Send introduction';
      if (note) note.textContent = 'Your introduction will be submitted to OpenEXA when you send it.';
      const col = letter && letter.closest('.access-letter');
      if (col) col.hidden = true; // the letter is the mailto's body; an endpoint receives the fields instead
    }

    // the request of this visit, as it was last left. A reload gives nothing back by itself (Chrome, Safari), and Back gives
    // what stood here when that entry of the history was left: maybe a message since rewritten, a tick since taken back. So
    // every change the visitor makes is saved as it is made (and nothing else is: a page that is only opened writes nothing),
    // in sessionStorage: this tab's own, and gone with it. Each visit has its own, under a mark that is on all its entries in
    // the history; a visit through a link has a new one, and starts empty
    const FIELDS = ['name', 'email', 'organization', 'role', 'assets', 'message'], entry = k => form.elements.namedItem(k), kinds = $$('[name="interest"]', form);
    const visit = (history.state || {}).request || Date.now().toString(36) + Math.random().toString(36).slice(2, 8), KEPT = 'oxa-request-' + visit;
    const stamp = () => { try { if ((history.state || {}).request !== visit) history.replaceState({ ...history.state, request: visit }, ''); } catch (err) { /* then nothing is kept */ } };
    const save = () => { try { sessionStorage.setItem(KEPT, JSON.stringify([location.hash, entry('interest').value, tick.checked, ...FIELDS.map(k => entry(k).value)])); } catch (err) { try { sessionStorage.removeItem(KEPT); } catch (e) { /* no storage at all */ } } }; // (what could not be saved leaves no older request behind)
    const restore = begun => {
      let kept = null; try { kept = JSON.parse(sessionStorage.getItem(KEPT)); } catch (err) { /* nor here */ }
      if (!kept) return;
      const [at, kind, ticked, ...rest] = kept;
      if (kind && at === location.hash && !(begun && entry('interest').value)) kinds.forEach(r => { r.checked = r.value === kind; }); // the kind chosen by hand; another address names its own
      if (!(begun && tick.checked)) tick.checked = ticked;
      FIELDS.forEach((k, i) => { if (!(begun && entry(k).value)) entry(k).value = rest[i]; });
    };
    // the page can be used before this script has come: what has been entered by then stands
    const begun = !!entry('interest').value || tick.checked || FIELDS.some(k => entry(k).value);
    stamp(); restore(begun); if (begun) save();

    /* the draft: a letter in a fixed order; an empty field leaves its part out; the attestation is the checkbox's own
       sentence, only when it is ticked. Whole, or not in the link at all */
    const attest = tick && tick.closest('label') ? tick.closest('label').textContent.replace(/\s+/g, ' ').trim() : '';
    const read = () => Object.fromEntries(Array.from(new FormData(form), ([key, value]) => [key, typeof value === 'string' ? value.trim() : value]));
    const head = data => `mailto:${CONTACT}?subject=${enc(about(data.interest) + ' · ' + data.interest)}`;
    const link = data => `${head(data)}&body=${enc(draft(data))}`;
    const draft = data => {
      const who = `I am ${data.name}${data.role ? ', ' + data.role : ''}${data.organization ? ' at ' + data.organization : ''}.`;
      const ask = ASK[data.interest] || `talk about ${data.interest}.`;
      const facts = [data.assets ? `Assets we are considering: ${data.assets}.` : '', data.accredited ? attest : ''].filter(Boolean).join('\r\n');
      return ['Hello OpenEXA,', `${who} I would like to ${ask}`, (data.message || '').replace(/\r?\n/g, '\r\n'), facts, `Please reply to ${data.email}.`, data.name]
        .filter(Boolean).join('\r\n\r\n');
    };

    /* the letter, live: the same order as the draft, with the visitor's words in place of each blank */
    const NOTE = note ? [...note.childNodes] : [];
    let focusKey = '', long = false;
    // what this kind of request needs asked. A part that is not asked is not in the letter either: a disabled field is not in the form's data
    const asked = $$('[data-only]', form), msg = $('[name="message"]', form), range = $('[name="assets"]', form), hint = msg.placeholder;
    const fit = () => {
      const kind = form.elements.namedItem('interest').value, only = DOCS[kind] ? 'documents' : kind === 'Platform partnership' ? '' : 'assets';
      asked.forEach(p => { p.hidden = p.dataset.only !== only; });
      range.disabled = only !== 'assets';
      msg.placeholder = DOCS[kind] || hint;
      msg.closest('.f').classList.toggle('is-wide', !only);
    };
    const live = () => {
      fit();
      if (!letter || !letterBody || endpoint || letter.classList.contains('is-final')) return;
      const d = read();
      const t = s => letterBody.appendChild(document.createTextNode(s));
      const slot = (key, text, blank, optional) => {
        const sp = document.createElement('span'), fld = key === 'ask' ? seg : form.elements.namedItem(key); // a2: a refused field's blank stays marked
        sp.className = 'slot' + (text ? ' is-filled' : optional ? ' is-opt' : '') + (key === focusKey ? ' is-here' : '')
          + (fld && fld.getAttribute && fld.getAttribute('aria-invalid') === 'true' ? ' is-missing' : '');
        sp.dataset.slot = key; sp.textContent = text || blank; letterBody.appendChild(sp);
      };
      letterBody.textContent = '';
      t('Hello OpenEXA,\n\nI am '); slot('name', d.name, 'your name');
      if (d.role) { t(', '); slot('role', d.role); } else slot('role', '', ', your\u00a0role', true);
      if (d.organization) { t(' at\u00a0'); slot('organization', d.organization); } else slot('organization', '', ' at\u00a0your\u00a0organization', true);
      t('. I\u00a0would like to\u00a0'); if (d.interest) slot('ask', tail(tie(ASK[d.interest] || `talk about ${d.interest}.`))); else { slot('ask', '', '… (choose\u00a0a\u00a0request)'); t('.'); } // display only: "I" keeps "would" (the draft keeps its plain space)
      t('\n\n'); slot('message', d.message, 'Your message, if you add one', true);
      t('\n\n');
      if (d.assets) { t('Assets we are considering: '); slot('assets', d.assets.replace('–', '\u2060–\u2060')); t('.'); /* display only: a range never breaks at its dash */ } else if (!range.disabled) slot('assets', '', 'Assets we are considering: a\u00a0range', true);
      if (!range.disabled) t('\n');
      slot('accredited', d.accredited ? attest : '', 'The attestation, if you tick it', true);
      t('\n\nPlease reply to '); slot('email', d.email, 'your work email'); t('.\n\n'); slot('name', d.name, 'your name');
      letterBody.lastElementChild.classList.add('is-sign');
      const subject = $('[data-letter-subject]', letter);
      if (subject) subject.textContent = subj(d.interest);
      const over = link(d).length > LINK; // said where the button is, before it is pressed (written only when it changes: it is read out)
      if (note && over !== long) { long = over; if (long) note.textContent = 'This email is too long for a link to your mail app. You will copy the whole text and paste it in. Nothing is sent until you send it.'; else note.replaceChildren(...NOTE); }
    };
    const KEYS = { interest: 'ask', name: 'name', email: 'email', organization: 'organization', role: 'role', assets: 'assets', message: 'message', accredited: 'accredited' };
    // r2 (mobile): beside the form the letter's body scrolls inside when the screen is short (company.css); keep the part
    // being typed in view there, without moving the page (one read and one write, in the next frame)
    let keepFrame = 0;
    const keep = () => {
      if (!letterBody || keepFrame) return;
      keepFrame = requestAnimationFrame(() => {
        keepFrame = 0;
        const sp = focusKey && $('.slot.is-here', letterBody);
        if (!sp || letterBody.scrollHeight <= letterBody.clientHeight + 1) return;
        const b = letterBody.getBoundingClientRect(), r = sp.getBoundingClientRect(), pad = 12;
        if (r.bottom - r.top <= b.bottom - b.top - 2 * pad && r.top < b.top + pad) letterBody.scrollTop += r.top - b.top - pad;
        else if (r.bottom > b.bottom - pad) letterBody.scrollTop += r.bottom - b.bottom + pad; // a long message: its newest line
      });
    };
    // a1: the margin tick beside the line being written (reads, then two writes, in the next frame). It ticks in when
    // the line changes (another field, the next line of a long entry, a blank filled); hidden when that line is
    // scrolled out of the letter's body, when nothing in the form has focus and once the draft is final
    const still = window.matchMedia('(prefers-reduced-motion: reduce)');
    const tickEl = letter && letterBody && !endpoint ? letter.appendChild(document.createElement('i')) : null;
    let tickAt = '', tickFrame = 0;
    const mark = () => {
      if (!tickEl || tickFrame) return;
      tickFrame = requestAnimationFrame(() => {
        tickFrame = 0;
        const sp = focusKey && !letter.classList.contains('is-final') ? $('.slot.is-here', letterBody) : null;
        const rs = sp ? sp.getClientRects() : [], r = rs[rs.length - 1];
        const L = letter.getBoundingClientRect(), B = letterBody.getBoundingClientRect();
        if (!r || r.bottom < B.top + 4 || r.top > B.bottom - 4) { letter.classList.remove('has-tick'); tickAt = ''; return; }
        const y = Math.round(r.top - L.top), at = focusKey + ' ' + y + ' ' + sp.classList.contains('is-filled'), shown = letter.classList.contains('has-tick');
        letter.style.setProperty('--tick-y', y + 'px'); letter.style.setProperty('--tick-h', Math.round(r.height) + 'px');
        tickEl.classList.toggle('is-no', sp.classList.contains('is-missing')); // a4: beside a refused blank, red
        if (at === tickAt && shown) return;
        tickAt = at;
        const tick = () => { letter.classList.add('has-tick'); if (!still.matches && tickEl.animate) tickEl.animate([{ transform: 'scaleY(0)' }, { transform: 'scaleY(1)' }], { duration: 180, easing: 'cubic-bezier(.2, .7, .2, 1)' }); };
        if (shown) tick(); else requestAnimationFrame(tick); // from hidden it appears in place (company.css moves it only while shown)
      });
    };
    if (tickEl) {
      tickEl.className = 'letter-tick'; tickEl.setAttribute('aria-hidden', 'true');
      letterBody.addEventListener('scroll', mark, { passive: true });
      window.addEventListener('resize', mark, { passive: true });
    }
    const here = key => {
      focusKey = key || '';
      if (letterBody) $$('.slot', letterBody).forEach(sp => sp.classList.toggle('is-here', !!key && sp.dataset.slot === key));
      const subject = letter && $('[data-letter-subject]', letter); // choosing a path rewrites the subject line too
      if (subject) subject.classList.toggle('is-here', key === 'ask');
      keep(); mark();
    };
    form.addEventListener('input', () => { save(); live(); keep(); mark(); });
    form.addEventListener('change', e => { if (e.isTrusted) save(); live(); mark(); }); // (not for the ones this script sends)
    window.addEventListener('pagehide', () => { history.scrollRestoration = 'auto'; });
    form.addEventListener('focusin', e => here(KEYS[e.target.name]));
    form.addEventListener('focusout', () => here(''));
    // a target that is not drawn hands the landing to its choice. Measured after 'load': WebKit runs deferred scripts
    // before the stylesheets apply, when every box still exists (qa-webkit, 31 Oct)
    const land = (choice, radio) => { if (!choice.getClientRects().length) (radio.closest('.opt') || radio).scrollIntoView({ block: 'center', behavior: 'instant' }); };
    // the form again, after a draft: the letter is written from the fields, and the prepared email is taken back
    const mail = $('[data-mailto]', result), say = $('[data-result-body]', result);
    const copy = $$('[data-take]', form.closest('section') || document); // two buttons: the letter's text, the address
    let taking = 0; // the copy under way: the answer to an earlier one, or one that comes when the form is open again, is not heard
    const reopen = () => {
      taking++;
      result.classList.remove('show');
      form.hidden = false;
      if (mail) mail.removeAttribute('href');
      copy.forEach(b => { b.hidden = true; });
      if (letter) { letter.hidden = false; letter.classList.remove('is-final', 'is-closed'); $('[data-letter-to]', letter).textContent = 'OpenEXA'; }
      live();
    };
    // what has just been focused is on screen once the page stands still (a link may glide there; Back puts the page where it
    // was left, which may be screens away)
    const reveal = (box, focused) => {
      const end = performance.now() + 1500; let y = NaN, n = 0;
      const look = () => {
        if (document.activeElement !== focused || performance.now() > end) return;
        n = scrollY === y ? n + 1 : 0; y = scrollY;
        if (n < 4) { requestAnimationFrame(look); return; }
        const r = box.getBoundingClientRect();
        if (r.top < (parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0) || r.bottom > innerHeight) box.scrollIntoView({ block: 'center', behavior: 'instant' });
      };
      requestAnimationFrame(look);
    };
    // the choice an address names: its own element (#lifecycles, #managers, #partners, #investors, #documents, #compliance), or
    // anything that names one via data-interest (Firefox warns on getElementById(''))
    const named = hash => {
      const at = hash.length > 1 && document.getElementById(hash.slice(1));
      const radio = !at ? null : form.contains(at) ? $('input[type="radio"]', at) : at.dataset.interest ? $(`input[type="radio"][value="${at.dataset.interest}"]`, form) : null;
      return radio && { at, radio, box: radio.closest('.opt') || radio };
    };
    const choosePath = follow => {
      const to = named(location.hash);
      if (!to) return;
      to.radio.checked = true;
      to.radio.dispatchEvent(new Event('change', { bubbles: true })); // the letter, the refused line and the room follow the choice
      if (follow) { const shut = form.hidden; if (shut) reopen(); to.radio.focus({ preventScroll: true }); if (shut) to.box.scrollIntoView({ block: 'center', behavior: 'instant' }); reveal(to.box, to.radio); save(); }
      if (document.readyState === 'complete') land(to.at, to.radio); else window.addEventListener('load', () => land(to.at, to.radio), { once: true });
    };
    live();
    let via = null; // the link that led from the plain page to a path, and the address it was followed at
    window.addEventListener('hashchange', () => {
      stamp(); // a new address is a new entry in the history
      if (named(location.hash)) { choosePath(true); return; }
      save(); // the kind that is chosen now stands at this address too
      // Back to the plain page: the browser goes to where the link was, and the focus to the link (a form opened again since is taller: then the page follows)
      if (via && via.from === location.hash && via.link.isConnected) { via.link.focus({ preventScroll: true }); reveal(via.link, via.link); }
    });
    // a link to the path the address already names changes no address: the choice may have been changed by hand since. And
    // Back from a path to the one before goes to its choice, not to where the link was (this entry's own setting; the next
    // one takes it over; another page's Back is as it was: see pagehide). Heard on the way down, before site.js follows the link
    document.addEventListener('click', e => {
      const a = e.target.closest && e.target.closest('a[href*="#"]');
      if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || (a.target && a.target !== '_self')) return; // opened in another tab or window
      if (a.pathname !== location.pathname || !named(a.hash)) return;
      if (a.hash === location.hash) { e.preventDefault(); choosePath(true); } // (the browser's own jump would take the focus off the choice)
      else if (named(location.hash)) history.scrollRestoration = 'manual';
      else via = { link: a, from: location.hash };
    }, true);
    // Back, or a reload: the browser puts entries back after this script has run, without an event. The newest stand
    window.addEventListener('pageshow', () => setTimeout(() => { restore(); form.dispatchEvent(new Event('change')); }, 0));
    // keyboard focus on the choices: WebKit stops matching :focus-visible after an arrow key moves the radio, so the
    // group marks keyboard use itself and company.css rings the focused choice (qa-webkit, 31 Oct)
    if (seg) { seg.addEventListener('keydown', () => seg.classList.add('is-kbd')); seg.addEventListener('pointerdown', () => seg.classList.remove('is-kbd')); }
    // award a2 (dev juror): the form checks itself, in the page's words. novalidate is set here, so without JavaScript
    // the browser's own check stays; with it, an empty submit no longer puts the browser's bubble over the page. A refused
    // field says why on a line under it that it is described by (aria-describedby), carries aria-invalid, its
    // "· required" turns red and its blank in the letter is marked; the first one takes focus. The line clears as soon as
    // the field is right and is rewritten when the visitor leaves it (not on every keystroke).
    form.noValidate = true;
    const WHY = {
      name: f => f.value.trim() ? '' : 'Add your name: it signs the letter.',
      email: f => !f.value.trim() ? 'Add a work email we can reply to.'
        : !f.validity.valid ? 'This address needs an @ and a domain.' : '',
      ask: () => form.elements.namedItem('interest').value ? '' : 'Choose what you are requesting.',
    };
    const key = f => (f === seg ? 'ask' : f.name); // the choices are checked as one field, and mark the letter's ask
    if (!form.elements.namedItem('interest').value) choosePath(); // an entry the browser has put back stands
    const checked = [seg].concat(['name', 'email'].map(k => $(`[name="${k}"]`, form))).filter(f => f && f.id);
    const flag = (f, text) => {
      let m = document.getElementById(f.id + '-err');
      if (!m && text) {
        m = document.createElement('p'); m.className = 'f-err'; m.id = f.id + '-err';
        f.insertAdjacentElement('afterend', m);
        f.setAttribute('aria-describedby', ((f.getAttribute('aria-describedby') || '') + ' ' + m.id).trim());
      }
      if (m) m.textContent = text;
      if (text) f.setAttribute('aria-invalid', 'true'); else f.removeAttribute('aria-invalid');
      const box = f.closest('.f'); if (box) box.classList.toggle('is-refused', !!text);
      if (letterBody) $$(`.slot[data-slot="${key(f)}"]`, letterBody).forEach(sp => sp.classList.toggle('is-missing', !!text));
    };
    const refused = f => f.getAttribute('aria-invalid') === 'true';
    checked.forEach(f => {
      f.addEventListener('input', () => { if (refused(f) && !WHY[key(f)](f)) flag(f, ''); });
      f.addEventListener('change', () => { if (refused(f)) flag(f, WHY[key(f)](f)); });
    });
    const showError = message => {
      errorBox.textContent = message;
      errorBox.hidden = false;
    };
    const showResult = sent => {
      const heading = $('[data-result-title]', result);
      const whole = !sent && long;
      if (heading) heading.textContent = sent ? 'Introduction submitted.' : whole ? 'Your draft is ready to copy.' : 'Your draft is ready.';
      if (say) say.style.minHeight = '';
      if (say) say.textContent = sent
        ? 'Your introduction was accepted. You can return to the platform or edit your details to prepare another request.'
        : whole ? 'It is too long for a link to your mail app, so it is all here. Copy it, open the email and paste it in. The address and the subject are filled in.'
        : 'Open it in your mail app, read it once more and press send. No mail app here? Copy the text and the address.';
      if (mail) { mail.hidden = sent; mail.classList.toggle('btn--ghost', whole); }
      copy.forEach(b => { b.hidden = sent; if (mail && b.dataset.take === 'letter') { b.classList.toggle('btn--ghost', !whole); mail[whole ? 'before' : 'after'](b); } }); // what to press first stands first
      if (letter && sent) letter.hidden = true;
      form.hidden = true;
      result.classList.add('show');
      // focus without the browser's own scroll, then the first screen's top: the title, the two buttons and the letter
      // are together there, at every width
      result.focus({ preventScroll: true });
      (form.closest('section') || result).scrollIntoView({ block: 'start', behavior: 'instant' });
    };
    copy.forEach(b => b.addEventListener('click', async () => {
      const to = b.dataset.take === 'address', mine = ++taking;
      say.style.minHeight = say.offsetHeight + 'px'; // the buttons under it stay where they are
      try {
        await navigator.clipboard.writeText(to ? CONTACT : letterBody.textContent);
        if (mine === taking) say.textContent = to ? 'The address is copied.' : long ? 'Copied. Now open the email and paste it in. The address and the subject are filled in.' : 'Copied. Paste it into a new email, then copy the address beside “To”.';
      } catch (err) { // no clipboard: what was asked for is selected, for the visitor's own copy command
        if (mine !== taking) return;
        const at = to ? $('[data-letter-to]', letter) : letterBody;
        if (to) at.textContent = CONTACT;
        getSelection().selectAllChildren(at);
        say.textContent = to ? 'The address is selected beside “To”. Copy it now.' : 'The whole text is selected. Copy it now, then ' + (long ? 'open the email and paste it in.' : 'paste it into a new email.');
      }
    }));
    const edit = $('[data-form-edit]', result);
    if (edit) edit.addEventListener('click', () => { reopen(); if (name) name.focus(); });
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (submit.disabled) return;
      // a2: every refused field says why; the first takes focus (it reads its label, "invalid" and the line under it)
      const wrong = checked.filter(f => { const why = WHY[key(f)](f); flag(f, why); return !!why; });
      if (wrong.length) { (wrong[0] === seg ? $('input', seg) : wrong[0]).focus(); return; }
      errorBox.hidden = true;
      const data = read();
      if (!endpoint) {
        if (!mail) {
          console.error('OpenEXA introduction form has no email-draft link.');
          showError('The email draft could not be prepared. Please reload and try again.');
          return;
        }
        const body = draft(data);
        live(); // the fields as they are now, whatever filled them in
        mail.href = long ? head(data) : link(data);
        if (letter) { // the letter becomes the draft, word for word
          const put = (sel, text) => { const el = $(sel, letter); if (el) el.textContent = text; };
          put('[data-letter-to]', 'OpenEXA');
          put('[data-letter-subject]', subj(data.interest));
          const text = body.replace(/\r\n/g, '\n'), k = text.lastIndexOf('\n\n'), lb = $('[data-letter-body]', letter);
          if (lb && k > 0 && text.slice(k + 2) === data.name) { // the signature keeps its line (the same text, word for word)
            const sign = document.createElement('span'); sign.className = 'is-sign'; sign.textContent = data.name;
            lb.textContent = text.slice(0, k + 2); lb.appendChild(sign);
          } else put('[data-letter-body]', text);
          letter.classList.add('is-final');
          letter.hidden = false;
          if (lb) lb.scrollTop = 0; // read from its first line
        }
        showResult(false);
        if (letter) { void getComputedStyle(letter).getPropertyValue('--lp'); letter.classList.add('is-closed'); } // a4: styled open first, so the frame draws
        return;
      }
      submit.disabled = true;
      form.setAttribute('aria-busy', 'true');
      if (submitLabel) submitLabel.textContent = 'Sending...';
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);
      let response;
      try {
        response = await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data), signal: controller.signal });
      } catch (error) {
        if (error instanceof TypeError || (error instanceof DOMException && error.name === 'AbortError')) {
          showError(controller.signal.aborted ? 'The request timed out. Your details are still here; please try again.' : 'The request could not reach OpenEXA. Check your connection and try again.');
          return;
        }
        throw error;
      } finally {
        clearTimeout(timeout);
        submit.disabled = false;
        form.removeAttribute('aria-busy');
        if (submitLabel) submitLabel.textContent = 'Send introduction';
      }
      if (!response.ok) {
        showError(`Your introduction was not accepted (HTTP ${response.status}). Your details are still here; please try again.`);
        return;
      }
      showResult(true);
    });
  });
})();
