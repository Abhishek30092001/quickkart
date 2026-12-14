/** Where "Buy" goes: the seller's own search page for the product (we have no direct product links). */
const SEARCH = {
  blinkit: q => `https://blinkit.com/s/?q=${q}`,
  zepto: q => `https://www.zeptonow.com/search?query=${q}`,
  instamart: q => `https://www.swiggy.com/instamart/search?query=${q}`,
  bigbasket: q => `https://www.bigbasket.com/ps/?q=${q}`,
};
export const sellerUrl = (offer, name) => (SEARCH[offer.platform_slug]?.(encodeURIComponent(name)) || offer.url || null);
export const sellerName = offer => (['store', 'mandi'].includes(offer.platform_slug) ? (offer.title || offer.platform).split(',')[0] : offer.platform);
export const day = iso => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: '2-digit' });
/** Colour with readable text on top of it. */
export function inkOn(hex = '#888888') {
  const h = hex.replace('#', '');
  return parseInt(h.slice(0, 2), 16) * 0.299 + parseInt(h.slice(2, 4), 16) * 0.587 + parseInt(h.slice(4, 6), 16) * 0.114 > 150 ? '#111' : '#fff';
}
