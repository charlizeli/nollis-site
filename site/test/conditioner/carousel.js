/* Hero photo carousel: swipe or scroll sideways, arrows, thumbnails and arrow keys. */
(function () {
  const root = document.querySelector('.hero-carousel');
  if (!root) return;
  const track = root.querySelector('.hero-track');
  const slides = Array.prototype.slice.call(track.children);
  const dots = Array.prototype.slice.call(root.querySelectorAll('.hero-dot'));
  const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let current = 0;

  function go(i) {
    current = (i + slides.length) % slides.length;
    track.scrollTo({ left: current * track.clientWidth, behavior: calm ? 'auto' : 'smooth' });
  }
  function sync() {
    current = Math.round(track.scrollLeft / track.clientWidth) || 0;
    dots.forEach(function (d, n) { d.setAttribute('aria-current', n === current ? 'true' : 'false'); });
    slides.forEach(function (s, n) { s.setAttribute('aria-hidden', n === current ? 'false' : 'true'); });
    // keep the active thumbnail in view when the row scrolls sideways (phones)
    var d = dots[current], row = d && d.parentNode;
    if (row && row.scrollWidth > row.clientWidth) {
      var left = d.offsetLeft - row.offsetLeft;
      if (left < row.scrollLeft || left + d.offsetWidth > row.scrollLeft + row.clientWidth) {
        row.scrollTo({ left: left - (row.clientWidth - d.offsetWidth) / 2, behavior: calm ? 'auto' : 'smooth' });
      }
    }
  }

  track.addEventListener('scroll', sync, { passive: true });
  root.querySelector('.hero-prev').addEventListener('click', function () { go(current - 1); });
  root.querySelector('.hero-next').addEventListener('click', function () { go(current + 1); });
  dots.forEach(function (d, n) { d.addEventListener('click', function () { go(n); }); });
  root.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(current - 1); }
    if (e.key === 'ArrowRight') { e.preventDefault(); go(current + 1); }
  });
  window.addEventListener('resize', function () {
    track.scrollTo({ left: current * track.clientWidth, behavior: 'auto' });
  });
  sync();
})();
