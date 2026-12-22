export const filters = new Map([
  ['grayscale', 'Grayscale'], ['blur', 'Blur'],
  ['sharpen', 'Sharpen'], ['sobel', 'Edge detection'],
]);

export function jobPayload(imageId, filter) {
  if (!Number.isSafeInteger(imageId) || imageId < 1 || !filters.has(filter)) {
    throw new Error('Choose an uploaded image and a filter.');
  }
  return { image_id: imageId, filter, threads: 4, tile_size: 64 };
}

export function fillFilterMenu(select, selected = '') {
  for (const [key, label] of filters) select.add(new Option(label, key));
  select.value = filters.has(selected) ? selected : '';
}

export function validUpload(image) {
  return !!image && Number.isSafeInteger(image.id) && image.id > 0
    && image.blob instanceof Blob && image.blob.size > 0
    && ['image/png', 'image/jpeg'].includes(image.blob.type);
}

export function showOriginal(frame, image) {
  if (!validUpload(image)) {
    frame.textContent = 'Choose an uploaded photo.';
    return () => {};
  }
  const url = URL.createObjectURL(image.blob);
  const original = new Image();
  original.alt = image.name || 'Selected original photo';
  original.src = url;
  frame.replaceChildren(original);
  return () => URL.revokeObjectURL(url);
}
