document.querySelectorAll('[data-record-image] img').forEach((image) => {
  const frame = image.closest('[data-record-image]');

  function recoverImage() {
    if (!image.complete || image.naturalWidth !== 0) {
      return;
    }

    const fallback = image.dataset.imageFallback;
    if (fallback && image.getAttribute('src') !== fallback) {
      frame.dataset.reference = 'true';
      image.src = fallback;
      return;
    }

    image.hidden = true;
    frame.dataset.reference = 'false';
  }

  image.addEventListener('error', recoverImage);
  recoverImage();
});
