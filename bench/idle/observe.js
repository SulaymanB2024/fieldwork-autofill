// Runs before page scripts. Keep the shared guard intact. A passive listener
// records context only if the guard subsequently confirms the same event.
(() => {
  const events = [];
  let pending, loaded = null;
  function collect() {
    if (events.length === window.testBlockedSubmissions) return;
    const kinds = window.testGuardInitial;
    for (let i = events.length; i < kinds.length; i++) {
      const kind = kinds[i];
      const meta = pending && pending.index === i && pending.kind === kind ? pending.meta : null;
      events.push(meta || {
        kind, ms: Math.round(performance.now()), source: 'guardOnly',
        visibility: 'unknown', form: 'unknown'
      });
    }
    pending = null;
  }
  function capture(event) {
    collect();
    const kind = event.type;
    const meta = {
      kind, ms: Math.round(performance.now()), source: 'dom',
      visibility: 'unknown', form: 'unknown'
    };
    pending = {index: events.length, kind, meta};
    const form = kind === 'submit' ? event.target :
      event.target?.closest?.('button,input[type=submit],[role=button]')?.form;
    if (!(form instanceof HTMLFormElement)) return;
    meta.visibility = form.getClientRects().length && getComputedStyle(form).visibility === 'visible'
      ? 'visible' : 'hidden';
    if (form.matches('#application-form,#application_form,#job_application_form') ||
        (form.querySelector('input[type=file]') && form.querySelector('input[type=email]'))) {
      meta.form = 'application';
    } else if (form.matches('[role=search]') || form.querySelector('input[type=search]')) {
      meta.form = 'other';
    }
  }
  for (const kind of ['submit', 'click']) window.addEventListener(kind, capture, {capture:true, passive:true});

  /* SHARED_GUARD */

  // Guarded form.submit() and requestSubmit() calls produce no DOM event.
  // Record the first poll that sees them, never infer a target or exact time.
  const timer = setInterval(collect, 25);
  Object.defineProperty(window, 'idleObservation', {value: finish => {
    collect();
    const ms = Math.round(performance.now());
    if (!finish) loaded = ms;
    else clearInterval(timer);
    return {count: window.testBlockedSubmissions, loaded, ms, events: events.slice()};
  }});
})();
