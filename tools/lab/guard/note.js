// The network rules do the blocking. This only tells the person watching.
if (window === top) {
  const n = document.createElement('div');
  n.textContent = 'Test browser: made-up applicant. Submitting is switched off.';
  n.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:2147483647;background:#163c33;color:#fff;font:13px/1.4 system-ui;padding:8px 12px;border-radius:6px;pointer-events:none';
  // These sites redraw the whole page after loading, which drops the note.
  const keep = () => n.isConnected || document.documentElement.append(n);
  keep();
  setInterval(keep, 1000);
}
