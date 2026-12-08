/* 极轻的交互：滚动淡入、顶栏加线、图片点击放大。无依赖。 */
(function () {
  // 顶栏在滚动后加一条细线
  var bar = document.querySelector('.topbar');
  if (bar) {
    var onScroll = function () {
      bar.classList.toggle('is-stuck', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  // 滚动进入视口时淡入
  var items = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && items.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add('in');
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.06 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add('in'); });
  }

  // 兜底：某些环境（无头截图、旧浏览器、IO 不触发）也要显示，2 秒后强制全部可见
  setTimeout(function () {
    items.forEach(function (el) { el.classList.add('in'); });
  }, 2000);

  // 详情页大图点击看原图
  document.querySelectorAll('.zoomable img').forEach(function (img) {
    img.style.cursor = 'zoom-in';
    img.addEventListener('click', function () {
      var dv = document.createElement('div');
      dv.style.cssText = 'position:fixed;inset:0;z-index:999;background:rgba(20,22,26,.92);'
        + 'display:flex;align-items:center;justify-content:center;padding:24px;cursor:zoom-out';
      var big = document.createElement('img');
      big.src = img.src;
      big.style.cssText = 'max-width:96vw;max-height:92vh;box-shadow:0 10px 60px rgba(0,0,0,.5)';
      dv.appendChild(big);
      dv.addEventListener('click', function () { dv.remove(); });
      document.body.appendChild(dv);
    });
  });
})();
