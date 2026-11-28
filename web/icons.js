const shapes = {
  mic: '<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-3 0h6"/>',
  waves: '<path d="M3 10v4m4-7v10m5-14v18m5-14v10m4-7v4"/>',
  leaf: '<path d="M20 4c0 8-3 14-10 14a5 5 0 0 1-5-5C5 6 12 4 20 4ZM4 20l9-9"/>',
  chat: '<path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H4l1.6-4A7.5 7.5 0 1 1 20 11.5Z"/><path d="M9 11h.01m3.5 0h.01m3.5 0h.01"/>',
  home: '<path d="m3 10 9-7 9 7v10H3z"/><path d="M9 20v-7h6v7"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18Z"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  next: '<path d="m9 6 6 6-6 6"/>',
  camera: '<path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="3.5"/>',
  keyboard: '<rect x="2.5" y="5.5" width="19" height="13" rx="2"/><path d="M6 10h.1M10 10h.1M14 10h.1M18 10h.1M6 14h.1M10 14h8"/>',
  cloud: '<path d="M6 15a3.5 3.5 0 0 1 0-7 5.5 5.5 0 0 1 10.5 1H18a3 3 0 0 1 0 6m-9 2-1 3m5-3-1 3m5-3-1 3"/>',
  chart: '<path d="M4 4v16h16M8 15l4-4 3 2 5-6m-4 0h4v4"/>',
  book: '<path d="M5 19V5a2 2 0 0 1 2-2h12v16H7a2 2 0 0 0 0 4h12M9 8h6m-6 4h6"/>',
  history: '<path d="M3 12a9 9 0 1 1 2.7 6.4M3 7v5h5m4-5v5l3 2"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  volume: '<path d="m11 5-5 4H3v6h3l5 4zM15 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8" cy="9" r="1.5"/><path d="m3 17 5-4 4 3 4-6 5 5"/>',
  video: '<rect x="3" y="5" width="12" height="14" rx="2"/><path d="m15 10 6-4v12l-6-4"/>',
  send: '<path d="m3 3 18 9-18 9 3-9zm3 9h15"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2-3 4m.1 3h.01"/>',
};
export function icon(name, size = 20) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes[name] || ""}</svg>`;
}
