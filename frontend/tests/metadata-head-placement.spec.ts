import {test,expect} from './fixtures/api-stub-guard';

/**
 * Where the description is delivered, not just how many there are.
 *
 * The vendor detail layout awaits backend data in generateMetadata, and Next flushed the
 * shell before that resolved: on the raw response the head closed at 1,739 and the
 * description appeared at 85,472 for Chrome and Googlebot, while Twitterbot received it
 * inside the head because metadata is blocking for that user agent. A crawler can read a
 * page whose head carries no description at all, so the count assertions elsewhere would
 * all pass while the page is still broken for search.
 *
 * This reads the raw response and requires the description to start before </head>.
 *
 * The probe is a listing the fixture answers as present, not an unknown id. The route now
 * decides existence through the backend, so an unknown id answers 404 - correctly - and a
 * probe on one would pin that status instead of the property here, which is where the
 * description lands. A 404 has a head too, so "200 or 404" would let this assertion stop
 * covering the page it was written for.
 */
const BASE = process.env.VISUAL_BASE_URL || 'http://localhost:3100';

for (const route of ['/vendors/PRESENT-0001', '/en/vendors/PRESENT-0001']) {
  test(`description is delivered inside the head ${route}`, async ({request}) => {
    const res = await request.get(`${BASE}${route}`);
    expect(res.status(), `${route} must answer`).toBe(200);
    const html = await res.text();
    const description = html.indexOf('name="description"');
    const headClose = html.indexOf('</head>');
    expect(description, 'a description meta must exist in the response').toBeGreaterThan(-1);
    expect(headClose, 'the response must contain a closing head tag').toBeGreaterThan(-1);
    expect(description, 'the description must be inside head, before </head>').toBeLessThan(headClose);
  });
}
