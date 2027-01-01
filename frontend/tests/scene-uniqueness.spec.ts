import {test,expect} from './fixtures/api-stub-guard';
/**
 * No photograph shows on two pages.
 *
 * The guard asks the browser which scene files it actually requested on each route, so it does not
 * care how the scene got there: a prop, a list index, the home band, the note, or the fallback that
 * a page with no scene gets. A test that read the prop out of source would pass on a build where
 * two pages resolve to the same file.
 */
const ROUTES = ["/", "/search", "/stories", "/blog", "/muhurtham", "/porutham", "/pricing", "/safety", "/requests", "/shortlist", "/saved-searches", "/compare", "/register"];
const STUB = {json:{success:true,items:[],rows:[],profiles:[],total:0,stories:[],banners:[],ads:[],vendors:[],free_first:3,results:[]}};

test('every scene file belongs to exactly one route', async ({page}) => {
  const byFile = new Map<string, string[]>();
  const byRoute = new Map<string, string[]>();
  for (const route of ROUTES) {
    await page.unrouteAll({behavior:'ignoreErrors'}).catch(()=>{});
    await page.route('**/api/**', r => r.fulfill(STUB));
    const seen = new Set<string>();
    page.on('request', function collect(request) {
      const match = /\/editorial\/scenes\/([^/?]+\.webp)/.exec(request.url());
      if (match) seen.add(match[1]);
    });
    await page.goto(route, {waitUntil:'networkidle'});
    await page.waitForTimeout(400);
    const files = [...seen];
    byRoute.set(route, files);
    for (const file of files) byFile.set(file, [...(byFile.get(file) ?? []), route]);
    await page.removeAllListeners('request');
  }

  const repeated = [...byFile.entries()].filter(([, routes]) => routes.length > 1);
  expect(repeated, `a scene is used on more than one route: ${JSON.stringify(repeated)}`).toEqual([]);

  const missing = ROUTES.filter((route) => (byRoute.get(route) ?? []).length === 0);
  expect(missing, `routes that render no wedding scene at all: ${missing.join(", ")}`).toEqual([]);

  console.log(ROUTES.map((route) => `${route}: ${(byRoute.get(route) ?? []).join(", ")}`).join("\n"));
});
