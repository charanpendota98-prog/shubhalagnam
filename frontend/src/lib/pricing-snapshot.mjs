/** Read only the public pricing sources and checkout-configuration state. No auth or user data. */
export async function loadPricingSnapshot(base, fetcher = fetch) {
  async function read(path) {
    try {
      const response = await fetcher(`${base}${path}`, { cache: 'no-store', signal: AbortSignal.timeout(5000) });
      return response.ok ? await response.json() : null;
    } catch { return null; }
  }
  /* /api/plans is the only read that can empty the page: without a free plan the
     plan cards do not render and the page shows its "unavailable" panel instead.
     Everything else degrades to an empty section, so a supplementary endpoint being
     slow must never take the prices with it. One retry, because this is a loopback
     call to a local process and a second attempt costs microseconds - and because on
     18 December one visitor in five got the panel while the same endpoint answered
     in 8ms from the box, which a retry turns into a slow page instead of an error. */
  async function readCatalogue() {
    // The duration is logged on success as well as on failure, at least for now: the
    // failure is only interpretable against a baseline, and without one "it took five
    // seconds" says nothing about whether that is normal for this call.
    const started = Date.now();
    const first = await read('/api/plans');
    const firstMs = Date.now() - started;
    if (Array.isArray(first?.plans) && first.plans.length > 0) {
      console.info(`[pricing-snapshot] /api/plans ${firstMs}ms, ${first.plans.length} plans`);
      return first;
    }
    const retryStarted = Date.now();
    const second = await read('/api/plans');
    console.warn(`[pricing-snapshot] /api/plans unusable after ${firstMs}ms (plans: ` +
      `${Array.isArray(first?.plans) ? first.plans.length : 'none'}); retry ${Date.now() - retryStarted}ms, ` +
      `${Array.isArray(second?.plans) ? second.plans.length : 'none'} plans`);
    return second;
  }
  const [catalogue, promotions, announcements, payment, spotlight] = await Promise.all([
    readCatalogue(), read('/api/offers/active'), read('/api/cms/banners?page=pricing'), read('/api/pay/config'),
    read('/api/spotlight/rates'),
  ]);
  const plansReady = Array.isArray(catalogue?.plans) && catalogue.plans.length > 0 && catalogue.plans.some(p => p.price === 0);
  const offersReady = promotions?.success === true && Array.isArray(promotions.offers);
  const bannersReady = announcements?.success === true && Array.isArray(announcements.banners);
  /* The spotlight card quotes its own price. It must come from the published
     tiers, never from a number typed into the page: a tier change would leave
     the card quoting a price the site will not honour. */
  const tierPrices = spotlight?.success === true && spotlight.tiers && typeof spotlight.tiers === 'object'
    ? Object.values(spotlight.tiers).map(tier => Number(tier?.price)).filter(price => Number.isFinite(price) && price > 0)
    : [];
  if (!offersReady || !bannersReady || payment?.success !== true || !tierPrices.length) {
    // Which supplementary read came back empty, so a degraded page is attributable
    // rather than merely visible.
    console.info('[pricing-snapshot] degraded: ' + JSON.stringify({
      offers: offersReady, banners: bannersReady, payment: payment?.success === true,
      spotlight: tierPrices.length > 0,
    }));
  }
  return {
    plans: plansReady ? [catalogue.plans[0], ...catalogue.plans.filter(p => p.price > 0)] : null,
    addons: plansReady && Array.isArray(catalogue.addons) ? catalogue.addons : [],
    offers: offersReady ? promotions.offers.slice(0, 3) : [],
    banners: bannersReady ? announcements.banners : [],
    paymentMode: payment?.success === true && ['unconfigured', 'manual_upi', 'razorpay'].includes(payment.mode) ? payment.mode : 'unknown',
    spotlightFromPrice: tierPrices.length ? Math.min(...tierPrices) : null,
    noticesUnavailable: !offersReady || !bannersReady,
  };
}
