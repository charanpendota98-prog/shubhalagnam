import { test, expect } from './fixtures/api-stub-guard';
import { legalFooterLines } from '../src/lib/footer-legal';

/* The legal block is config-driven, so "it exists" is not the property worth
   asserting - with no configuration it renders one line and a test that only
   checks for the block passes on a block that is empty. The property is both
   directions: every value present renders its own line, and nothing present
   renders none of them without error. */

test('every configured legal value renders its own line', () => {
  const lines = legalFooterLines({
    legalName: 'Example Matrimony Private Limited',
    location: 'Road No 12, Banjara Hills, Hyderabad 500034',
    grievanceOfficer: 'A Example, Grievance Officer',
    contactNumber: '+91 90000 00000',
  });
  expect(lines.map((l) => l.key)).toEqual(['legalName', 'location', 'grievanceOfficer', 'contactNumber']);
  for (const line of lines) {
    expect(line.value.length).toBeGreaterThan(3);
    expect(line.en.length).toBeGreaterThan(0);
    expect(line.te.length).toBeGreaterThan(0);
  }
});

test('nothing configured renders no lines, and does not throw', () => {
  expect(legalFooterLines({})).toEqual([]);
  expect(legalFooterLines({ legalName: '   ', location: '', grievanceOfficer: ' ', contactNumber: '' })).toEqual([]);
});

test('a partly configured block renders only what is set', () => {
  const lines = legalFooterLines({ location: 'Hyderabad', contactNumber: '+91 90000 00000' });
  expect(lines.map((l) => l.key)).toEqual(['location', 'contactNumber']);
});

/* The complaints route is the Help centre, not a mailbox. manavivaha@gmail.com
   hard-bounced on 20 December 2026 (delivery status failure, recipient does not
   accept mail), and a mailto to an address that bounces looks like a route while
   silently swallowing the complaint. The legal requirement is a route for
   complaints, not specifically an email, so this asserts the route that reaches a
   human: the Help centre, which opens a real ticket. policy-facts.ts refuses to
   publish an address until one is verified (VERIFIED_SUPPORT_ADDRESSES), so the
   footer renders the mailbox only once that exists - and this spec does not need
   to change when it does. */
test('the block is on the page with a route for complaints', async ({ page }) => {
  await page.route('**/api/**', (r) => r.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [] } }));
  await page.goto('/en', { waitUntil: 'domcontentloaded' });
  const footer = page.locator('footer');
  await expect(footer).toContainText('Who runs this, and where to complain');
  const complaints = footer.locator('a[href$="/help"]').first();
  await expect(complaints).toBeVisible();
  await expect(complaints).toContainText(/Help centre|సహాయ కేంద్రం/);
  /* With no configuration in this build, none of the four optional lines may
     appear - an invented value is worse than a missing one. */
  await expect(footer).not.toContainText('Grievance officer:');
  await expect(footer).not.toContainText('Legal name:');
});
