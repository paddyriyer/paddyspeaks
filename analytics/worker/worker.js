/**
 * PaddySpeaks Analytics — Cloudflare Worker v2
 *
 * Endpoints:
 *   POST /api/v             — Record page view or exit event
 *   GET  /api/stats         — Dashboard data (60s edge cache)
 *   GET  /api/realtime      — Visitors in last 5 minutes
 *
 * v2 additions: time-on-page, scroll depth, new vs returning,
 *               UTM campaigns, dark mode, timezone, visitor ID
 */

import { routeLeaderboard } from './leaderboard.js';
import { routeContact } from './contact.js';
import { routeTestimonials } from './testimonials.js';
import { routeScan } from './scan.js';
import { normalizeReferrer, sourceOf, botScore, contentGroup, isBotOrg, isDatacenterOrg, botOrgFromAggregate } from '../lib/classify.js';
import { median, percentile, retention, cohortWeeks } from '../lib/metrics.js';
import { generateInsights, classifyContent, classifySources } from '../lib/insights.js';
import { THRESHOLDS } from '../lib/config.js';
import { corsHeaders, isAdmin, gpcOptOut, isAdminRoute, adminGate } from './security.js';
import { rateLimit } from './forms-util.js';
import { runRetention } from './retention.js';

// CORS is an allowlist (security.js). It used to echo any Origin with
// credentials allowed, which let any website drive this API from a visitor's
// browser.
const cors = corsHeaders;

// A GIF that is returned whether or not the hit is recorded, so a page never
// shows a broken image and never learns whether it was counted.
function pixelResponse(ch) {
  return new Response(PIXEL, {
    headers: { 'Content-Type': 'image/gif', 'Cache-Control': 'no-store, no-cache, must-revalidate', 'Expires': '0', ...ch },
  });
}

export default {
  // Daily retention sweep (cron in wrangler.toml; see retention.js).
  async scheduled(event, env, ctx) {
    ctx.waitUntil(runRetention(env).then((r) => console.log('retention', JSON.stringify(r))));
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const ch = cors(request);

    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: ch });
    }

    if (url.pathname === '/robots.txt') {
      return new Response('User-agent: *\nDisallow: /\n', {
        status: 200,
        headers: { ...ch, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=86400' },
      });
    }

    // Global Privacy Control: the browser-side tracker already stops itself
    // when GPC is on; the server honours the same signal for the no-JS pixel
    // and for any collector hit that arrives anyway. Nothing is recorded.
    if (gpcOptOut(request)) {
      if (url.pathname === '/api/px.gif') return pixelResponse(ch);
      if (url.pathname === '/collect' || url.pathname === '/api/v' || url.pathname === '/api/e'
          || url.pathname === '/e/v' || url.pathname === '/e/i') {
        return new Response(null, { status: 204, headers: ch });
      }
    }

    // Wrong admin passwords are throttled per IP before any admin handler runs.
    if (isAdminRoute(url.pathname) && request.method !== 'OPTIONS') {
      const limited = await adminGate(request, env, ch, rateLimit);
      if (limited) return limited;
    }

    if (url.pathname.startsWith('/api/scan')) {
      const scanned = await routeScan(request, env, url, ch);
      if (scanned) return scanned;
    }

    // Server-side pixel: captures ALL traffic (incognito, ad-blocked, no-JS)
    if (url.pathname === '/api/px.gif' && request.method === 'GET') {
      return handlePixel(request, env, ctx, ch);
    }

    if ((url.pathname === '/collect' || url.pathname === '/api/v') && request.method === 'POST') {
      return handleCollect(request, env, ctx, ch);
    }

    if (url.pathname === '/api/e' && request.method === 'POST') {
      return handleEvent(request, env, ctx, ch);
    }

    // First-party collection paths (served from paddyspeaks.com/e/* via a
    // Cloudflare Route). Same origin as the site, so no CORS/preflight and —
    // crucially — ad/content blockers that block analytics *subdomains* do not
    // block the site's own domain. Identical handlers to /api/v and /api/e.
    if (url.pathname === '/e/v' && request.method === 'POST') {
      return handleCollect(request, env, ctx, ch);
    }

    if (url.pathname === '/e/i' && request.method === 'POST') {
      return handleEvent(request, env, ctx, ch);
    }

    if (url.pathname === '/api/stats' && request.method === 'GET') {
      return handleStats(request, env, url, ch);
    }

    if (url.pathname === '/api/realtime' && request.method === 'GET') {
      return handleRealtime(request, env, ch);
    }

    if (url.pathname === '/api/insights' && request.method === 'GET') {
      return handleInsights(request, env, url, ch);
    }

    if (url.pathname === '/api/journeys' && request.method === 'GET') {
      return handleJourneys(request, env, url, ch);
    }

    if (url.pathname === '/api/export' && request.method === 'GET') {
      return handleExport(request, env, url, ch);
    }

    if (url.pathname === '/api/exclude' && request.method === 'POST') {
      return handleExcludeAdd(request, env, ch);
    }

    if (url.pathname === '/api/exclude' && request.method === 'DELETE') {
      return handleExcludeRemove(request, env, ch);
    }

    if (url.pathname === '/api/exclude' && request.method === 'GET') {
      return handleExcludeList(request, env, ch);
    }

    const contact = await routeContact(request, env, url, ch);
    if (contact) return contact;

    const testimonials = await routeTestimonials(request, env, url, ch);
    if (testimonials) return testimonials;

    const lb = await routeLeaderboard(request, env, url, ch);
    if (lb) return lb;

    return new Response('Not found', { status: 404, headers: ch });
  },
};

/* ───────── Server-side pixel (unblockable) ───────── */

const PIXEL = new Uint8Array([
  0x47,0x49,0x46,0x38,0x39,0x61,0x01,0x00,0x01,0x00,
  0x80,0x00,0x00,0xFF,0xFF,0xFF,0x00,0x00,0x00,0x21,
  0xF9,0x04,0x01,0x00,0x00,0x00,0x00,0x2C,0x00,0x00,
  0x00,0x00,0x01,0x00,0x01,0x00,0x00,0x02,0x02,0x44,
  0x01,0x00,0x3B
]);

// The pixel lives on a different origin to the site, so browsers' default
// `strict-origin-when-cross-origin` policy strips the path from Referer and
// leaves only the origin — every hit would land on '/'. Pages therefore pass
// their own path as ?p=; Referer stays as the fallback for older cached HTML.
// `p` is attacker-controllable, so it is validated, not trusted.
export function pixelPage(url, referer) {
  const p = url.searchParams.get('p');
  if (p) {
    // Must be a site-relative path: '/' but not '//' (protocol-relative, which
    // parses as a host), no control characters, and bounded in length.
    const path = p.split(/[?#]/)[0];
    if (path.length <= 512 && path.startsWith('/') && !path.startsWith('//') &&
        !/[\x00-\x1F\x7F]/.test(path)) {
      return path;
    }
  }
  try { return new URL(referer).pathname; } catch (e) { return '/'; }
}

async function handlePixel(request, env, ctx, ch) {
  const cf = request.cf || {};
  const ua = request.headers.get('User-Agent') || '';
  const referer = request.headers.get('Referer') || '';

  if (/bot|crawl|spider|slurp|preview/i.test(ua)) {
    return new Response(PIXEL, { headers: { 'Content-Type': 'image/gif', 'Cache-Control': 'no-store' } });
  }

  const page = pixelPage(new URL(request.url), referer);

  ctx.waitUntil(
    env.DB.prepare(`
      INSERT INTO server_hits (page, country, city, as_org, browser, os, device_type)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `).bind(
      page,
      cf.country || 'Unknown',
      cf.city || 'Unknown',
      cf.asOrganization || '',
      parseBrowser(ua),
      parseOS(ua),
      parseDevice(ua)
    ).run().catch(e => console.error('Pixel write error:', e.message))
  );

  return new Response(PIXEL, {
    headers: {
      'Content-Type': 'image/gif',
      'Cache-Control': 'no-store, no-cache, must-revalidate',
      'Expires': '0',
      ...ch,
    },
  });
}

/* ───────── Collect (page view + exit events) ───────── */

async function handleCollect(request, env, ctx, ch) {
  try {
    const data = await request.json();
    const cf = request.cf || {};
    const ua = request.headers.get('User-Agent') || '';

    if (/bot|crawl|spider|slurp|facebook|twitter|whatsapp|telegram|preview/i.test(ua)) {
      return new Response('ok', { headers: ch });
    }

    if (data.t === 'exit') {
      ctx.waitUntil(
        env.DB.prepare(`
          UPDATE page_views SET duration = ?, scroll_depth = ?
          WHERE id = (
            SELECT id FROM page_views
            WHERE session_id = ? AND page = ?
            ORDER BY id DESC LIMIT 1
          )
        `).bind(
          Math.min(data.dur || 0, 3600),
          Math.min(data.scroll || 0, 100),
          sanitize(data.sid || ''),
          sanitize(data.p || '/')
        ).run().catch(e => console.error('Exit update error:', e.message))
      );
      return new Response('ok', { headers: ch });
    }

    ctx.waitUntil(
      env.DB.prepare(`
        INSERT INTO page_views (page, referrer, country, city, region, browser, os, device_type, screen, language, session_id, visitor_id, is_new, viewport, utm_source, utm_medium, utm_campaign, dark_mode, timezone, asn, as_org, page_num, search_query, is_404, load_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      `).bind(
        sanitize(data.p || '/'),
        sanitize(data.r || ''),
        cf.country || 'Unknown',
        cf.city || 'Unknown',
        cf.region || 'Unknown',
        parseBrowser(ua),
        parseOS(ua),
        parseDevice(ua),
        sanitize(data.s || ''),
        sanitize(data.l || ''),
        sanitize(data.sid || ''),
        sanitize(data.vid || ''),
        data.new ? 1 : 0,
        sanitize(data.v || ''),
        sanitize(data.ut_s || ''),
        sanitize(data.ut_m || ''),
        sanitize(data.ut_c || ''),
        data.dark ? 1 : 0,
        cf.timezone || '',
        cf.asn || 0,
        cf.asOrganization || '',
        data.pc || 1,
        sanitize(data.sq || ''),
        data.is404 ? 1 : 0,
        data.lt || 0
      ).run().catch(e => console.error('DB write error:', e.message))
    );

    return new Response('ok', { headers: ch });
  } catch (e) {
    return new Response('ok', { headers: ch });
  }
}

/* ───────── Versioned event ingest (schema v1) ───────── */
async function handleEvent(request, env, ctx, ch) {
  try {
    const d = await request.json();
    const cf = request.cf || {};
    const ua = request.headers.get('User-Agent') || '';
    if (!d || !d.event_name || !d.event_id) return new Response('ok', { headers: ch });

    const ref = normalizeReferrer(d.r || '');
    const props = d.props && typeof d.props === 'object' ? d.props : {};
    const bc = botScore({
      ua,
      asOrg: cf.asOrganization || '',
      interactions: props.interactions || 0,
      pageViews: props.page_num || 1,
      sessionSeconds: props.active_ms ? props.active_ms / 1000 : 0,
    });
    const internal = ref.domain && /paddyspeaks\.com$|(^|\.)interview\.app$/.test(ref.domain) ? 1 : 0;

    ctx.waitUntil((async () => {
      try {
        await env.DB.prepare(`
          INSERT OR IGNORE INTO events (
            event_id, event_name, schema_version, anonymous_visitor_id, session_id,
            client_ts, page_path, page_title, content_group, referrer_domain, referrer_path,
            utm_source, utm_medium, utm_campaign, utm_term, utm_content,
            device_category, browser, operating_system, locale, timezone, country, city,
            viewport, properties, collection_status, bot_class, internal
          ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        `).bind(
          sanitize(d.event_id), sanitize(d.event_name), d.schema_version || 1,
          sanitize(d.vid || ''), sanitize(d.sid || ''), sanitize(d.ts || ''),
          sanitize(d.p || '/'), sanitize(d.title || ''), contentGroup(d.p || '/'),
          ref.domain, ref.path,
          sanitize(d.ut_s || ''), sanitize(d.ut_m || ''), sanitize(d.ut_c || ''),
          sanitize(d.ut_t || ''), sanitize(d.ut_ct || ''),
          parseDevice(ua), parseBrowser(ua), parseOS(ua),
          sanitize(d.l || ''), cf.timezone || '', cf.country || 'Unknown', cf.city || 'Unknown',
          sanitize(d.v || ''), JSON.stringify(props).slice(0, 4000), 'full', bc.class, internal
        ).run();

        if (d.vid) {
          await env.DB.prepare(`
            INSERT INTO visitors (anonymous_visitor_id, first_seen, last_seen, sessions)
            VALUES (?, datetime('now'), datetime('now'), 1)
            ON CONFLICT(anonymous_visitor_id) DO UPDATE SET last_seen = datetime('now')
          `).bind(sanitize(d.vid)).run();
        }
      } catch (e) { /* migration not yet applied */ }
    })());

    return new Response('ok', { headers: ch });
  } catch (e) {
    return new Response('ok', { headers: ch });
  }
}

/* ───────── Dashboard Stats (cached) ───────── */

async function handleStats(request, env, url, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;

  const cacheKey = new Request(request.url, { headers: { 'Authorization': '' } });
  const cache = caches.default;
  let cached = await cache.match(cacheKey);
  if (cached) {
    const body = await cached.text();
    return new Response(body, {
      headers: { ...ch, 'Content-Type': 'application/json', 'X-Cache': 'HIT' },
    });
  }

  const period = url.searchParams.get('period') || '7d';
  const days = { '1d': 1, '7d': 7, '30d': 30, '90d': 90, 'all': 3650 }[period] || 7;
  const since = new Date(Date.now() - days * 86400000).toISOString();

  const filterCountry = url.searchParams.get('country') || '';
  const filterPage = url.searchParams.get('page') || '';
  const filterCity = url.searchParams.get('city') || '';
  const filterBrowser = url.searchParams.get('browser') || '';
  const filterOs = url.searchParams.get('os') || '';
  const filterDevice = url.searchParams.get('device') || '';
  const filterReferrer = url.searchParams.get('referrer') || '';
  const filterOrg = url.searchParams.get('as_org') || '';

  let filterSQL = '';
  const filterBinds = [since];
  if (filterCountry) { filterSQL += ' AND country = ?'; filterBinds.push(filterCountry); }
  if (filterPage) { filterSQL += ' AND page = ?'; filterBinds.push(filterPage); }
  if (filterCity) { filterSQL += ' AND city = ?'; filterBinds.push(filterCity); }
  if (filterBrowser) { filterSQL += ' AND browser = ?'; filterBinds.push(filterBrowser); }
  if (filterOs) { filterSQL += ' AND os = ?'; filterBinds.push(filterOs); }
  if (filterDevice) { filterSQL += ' AND device_type = ?'; filterBinds.push(filterDevice); }
  if (filterReferrer) { filterSQL += ' AND referrer = ?'; filterBinds.push(filterReferrer); }
  if (filterOrg) { filterSQL += ' AND as_org = ?'; filterBinds.push(filterOrg); }

  const excludeMe = url.searchParams.get('exclude_me') !== '0';
  if (excludeMe) {
    filterSQL += ' AND visitor_id NOT IN (SELECT visitor_id FROM excluded_visitors)';
  }

  // Base WHERE shows everything. Metric queries use `w`, which ALSO excludes
  // known bot orgs so the totals aren't skewed (the Collyer Quay / ACEVILLE
  // sweepers were ~hundreds of zero-dwell views). The Recent Activity feed and
  // the org table use `w0`, so bots still appear there — tagged — for
  // inspection. `?include_bots=1` turns the exclusion off and shows raw numbers.
  const w0 = 'WHERE created_at >= ?' + filterSQL;
  const b0 = filterBinds;

  const includeBots = url.searchParams.get('include_bots') === '1';
  const botOrgSet = new Set();
  try {
    // Pre-pass: detect bot orgs by behaviour BEFORE the metric queries so we can
    // exclude them. One extra GROUP BY scan, but handleStats is edge-cached so it
    // only runs on a cache miss.
    const orgPre = await env.DB.prepare(`SELECT as_org, COUNT(*) as views, COUNT(DISTINCT visitor_id) as people, SUM(is_new) AS new_hits, SUM(CASE WHEN COALESCE(duration,0)=0 AND COALESCE(scroll_depth,0)=0 THEN 1 ELSE 0 END) AS zero_dwell FROM page_views ${w0} AND as_org != '' GROUP BY as_org ORDER BY views DESC LIMIT 50`).bind(...b0).all();
    for (const o of (orgPre.results || [])) {
      if (isBotOrg(o.as_org, { views: o.views, distinctIds: o.people, newHits: o.new_hits || 0, zeroDwell: o.zero_dwell || 0 })) botOrgSet.add(o.as_org);
    }
  } catch (e) { /* detection is best-effort; on error fall back to no exclusion */ }

  const botList = [...botOrgSet];
  const botExcl = (!includeBots && botList.length) ? ` AND as_org NOT IN (${botList.map(() => '?').join(',')})` : '';
  const w = w0 + botExcl;                               // metrics: bots excluded
  const b = botExcl ? [...b0, ...botList] : b0;

  const batch = await env.DB.batch([
    env.DB.prepare(`SELECT COUNT(*) as total_views, COUNT(DISTINCT session_id) as unique_visitors, COUNT(DISTINCT visitor_id) as unique_people, ROUND(AVG(CASE WHEN duration > 0 THEN duration END)) as avg_duration, ROUND(AVG(CASE WHEN scroll_depth > 0 THEN scroll_depth END)) as avg_scroll, SUM(CASE WHEN is_new = 1 THEN 1 ELSE 0 END) as new_visitors, SUM(CASE WHEN is_new = 0 THEN 1 ELSE 0 END) as returning_visitors FROM page_views ${w}`).bind(...b),
    env.DB.prepare(`SELECT DATE(created_at) as date, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors FROM page_views ${w} GROUP BY DATE(created_at) ORDER BY date`).bind(...b),
    env.DB.prepare(`SELECT page, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors, ROUND(AVG(CASE WHEN duration > 0 THEN duration END)) as avg_time, ROUND(AVG(CASE WHEN scroll_depth > 0 THEN scroll_depth END)) as avg_scroll FROM page_views ${w} GROUP BY page ORDER BY views DESC LIMIT 25`).bind(...b),
    env.DB.prepare(`SELECT country, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors FROM page_views ${w} GROUP BY country ORDER BY views DESC LIMIT 30`).bind(...b),
    env.DB.prepare(`SELECT city, country, COUNT(*) as views FROM page_views ${w} GROUP BY city, country ORDER BY views DESC LIMIT 25`).bind(...b),
    env.DB.prepare(`SELECT browser, COUNT(*) as views FROM page_views ${w} GROUP BY browser ORDER BY views DESC`).bind(...b),
    env.DB.prepare(`SELECT os, COUNT(*) as views FROM page_views ${w} GROUP BY os ORDER BY views DESC`).bind(...b),
    env.DB.prepare(`SELECT device_type, COUNT(*) as views FROM page_views ${w} GROUP BY device_type ORDER BY views DESC`).bind(...b),
    env.DB.prepare(`SELECT referrer, COUNT(*) as views FROM page_views ${w} AND referrer != '' AND referrer NOT LIKE '%paddyspeaks%' GROUP BY referrer ORDER BY views DESC LIMIT 20`).bind(...b),
    env.DB.prepare(`SELECT screen, COUNT(*) as views FROM page_views ${w} GROUP BY screen ORDER BY views DESC LIMIT 15`).bind(...b),
    env.DB.prepare(`SELECT language, COUNT(*) as views FROM page_views ${w} GROUP BY language ORDER BY views DESC LIMIT 15`).bind(...b),
    env.DB.prepare(`SELECT utm_source, utm_medium, utm_campaign, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors FROM page_views ${w} AND utm_source != '' GROUP BY utm_source, utm_medium, utm_campaign ORDER BY views DESC LIMIT 20`).bind(...b),
    env.DB.prepare(`SELECT CAST(strftime('%H', created_at) AS INTEGER) as hour, COUNT(*) as views FROM page_views ${w} GROUP BY hour ORDER BY hour`).bind(...b),
    env.DB.prepare(`SELECT timezone, COUNT(*) as views FROM page_views WHERE created_at >= ? AND timezone != '' GROUP BY timezone ORDER BY views DESC LIMIT 15`).bind(since),
    env.DB.prepare(`SELECT CAST(strftime('%w', created_at) AS INTEGER) as dow, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors FROM page_views ${w} GROUP BY dow ORDER BY dow`).bind(...b),
    env.DB.prepare(`SELECT created_at, page, country, city, browser, os, device_type, referrer, duration, scroll_depth, is_new, utm_source, as_org FROM page_views ${w0} ORDER BY created_at DESC LIMIT 50`).bind(...b0),
    env.DB.prepare(`SELECT as_org, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors, COUNT(DISTINCT visitor_id) as people, SUM(is_new) AS new_hits, SUM(CASE WHEN COALESCE(duration,0)=0 AND COALESCE(scroll_depth,0)=0 THEN 1 ELSE 0 END) AS zero_dwell FROM page_views ${w0} AND as_org != '' GROUP BY as_org ORDER BY views DESC LIMIT 30`).bind(...b0),
    env.DB.prepare(`SELECT CASE WHEN page LIKE '/articles/%' AND page LIKE '%gita%' OR page LIKE '%shankara%' OR page LIKE '%govindam%' OR page LIKE '%vedant%' OR page LIKE '%lotus%' OR page LIKE '%skull%' OR page LIKE '%discipline%' OR page LIKE '%chamakam%' OR page LIKE '%ashtavakra%' OR page LIKE '%narayaneeyam%' OR page LIKE '%frankl%' OR page LIKE '%fear-greed%' OR page LIKE '%death-fear%' OR page LIKE '%frenemies%' OR page LIKE '%prana%' OR page LIKE '%breathing%' OR page LIKE '%dharmakshetre%' THEN 'Philosophy' WHEN page LIKE '/interview%' THEN 'Interview Prep' WHEN page LIKE '/bhagavad-gita/%' OR page LIKE '/vishnu-sahasranama/%' OR page LIKE '/lalitha-sahasranama/%' OR page LIKE '/hanumanchalisa/%' OR page LIKE '/rudramchamakam/%' OR page LIKE '/soundarya-Lahari/%' OR page LIKE '/narayaneeyam/%' OR page LIKE '/bhaja-govindam/%' OR page LIKE '/durga-suktam/%' OR page LIKE '/sri-suktam/%' OR page LIKE '/purusha-suktam/%' OR page LIKE '/medha-suktam/%' OR page LIKE '/aditya-hridayam/%' OR page LIKE '/bajrang-baan/%' OR page LIKE '/sandhyavandanam/%' OR page LIKE '/navagraha/%' OR page LIKE '/rakshoghna-suktam/%' OR page LIKE '/devi-mahatmyam/%' OR page LIKE '/upanishads/%' OR page LIKE '/abhirami-andhadhi/%' OR page LIKE '/subramanya-bhujangam/%' OR page LIKE '/rama-raksha-stotram/%' OR page LIKE '/ApaduddharakaStotram/%' OR page LIKE '/shashtikavacham/%' OR page LIKE '/mahAnyAsam/%' OR page LIKE '/amavasya-tharpanam/%' THEN 'Sacred Texts' WHEN page LIKE '/articles/%' THEN 'Technology' WHEN page = '/' OR page = '/index.html' THEN 'Homepage' ELSE 'Other' END as content_group, COUNT(*) as views, COUNT(DISTINCT session_id) as visitors, ROUND(AVG(CASE WHEN duration > 0 THEN duration END)) as avg_time FROM page_views ${w} GROUP BY content_group ORDER BY views DESC`).bind(...b),
    env.DB.prepare(`SELECT COUNT(*) as total_sessions, SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) as bounced_sessions FROM (SELECT session_id, COUNT(*) as cnt FROM page_views ${w} GROUP BY session_id)`).bind(...b),
    env.DB.prepare(`SELECT COUNT(*) as total_views, COUNT(DISTINCT session_id) as unique_visitors FROM page_views WHERE created_at >= ? AND created_at < ?` + (excludeMe ? ' AND visitor_id NOT IN (SELECT visitor_id FROM excluded_visitors)' : '') + botExcl).bind(new Date(Date.now() - days * 2 * 86400000).toISOString(), since, ...(botExcl ? botList : [])),
    env.DB.prepare(`SELECT page, COUNT(*) as entries FROM page_views ${w} AND page_num = 1 GROUP BY page ORDER BY entries DESC LIMIT 15`).bind(...b),
    env.DB.prepare(`SELECT page, COUNT(*) as exits FROM (SELECT session_id, page, ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY created_at DESC) as rn FROM page_views ${w}) WHERE rn = 1 GROUP BY page ORDER BY exits DESC LIMIT 15`).bind(...b),
    env.DB.prepare(`SELECT search_query, COUNT(*) as views FROM page_views ${w} AND search_query != '' GROUP BY search_query ORDER BY views DESC LIMIT 20`).bind(...b),
    env.DB.prepare(`SELECT page, COUNT(*) as hits, MAX(created_at) as last_hit FROM page_views ${w} AND is_404 = 1 GROUP BY page ORDER BY hits DESC LIMIT 15`).bind(...b),
    env.DB.prepare(`SELECT page, COUNT(*) as total, SUM(CASE WHEN scroll_depth >= 75 AND duration >= 60 THEN 1 ELSE 0 END) as completed, ROUND(100.0 * SUM(CASE WHEN scroll_depth >= 75 AND duration >= 60 THEN 1 ELSE 0 END) / COUNT(*)) as completion_rate FROM page_views ${w} AND page LIKE '/articles/%' GROUP BY page HAVING total >= 2 ORDER BY completion_rate DESC LIMIT 20`).bind(...b),
    env.DB.prepare(`SELECT ROUND(AVG(CASE WHEN load_time > 0 AND load_time < 30000 THEN load_time END)) as avg_load, ROUND(MAX(CASE WHEN load_time > 0 THEN load_time END)) as max_load FROM page_views ${w}`).bind(...b),
    env.DB.prepare(`SELECT page, COUNT(*) as sessions, SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) as bounced, ROUND(100.0 * SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) / COUNT(*)) as bounce_rate FROM (SELECT pv.session_id, pv.page, s.cnt FROM page_views pv INNER JOIN (SELECT session_id, COUNT(*) as cnt FROM page_views WHERE created_at >= ? GROUP BY session_id) s ON pv.session_id = s.session_id WHERE pv.page_num = 1 AND pv.created_at >= ?) GROUP BY page HAVING sessions >= 2 ORDER BY sessions DESC LIMIT 20`).bind(since, since),
    env.DB.prepare(`SELECT device_type, COUNT(*) as sessions, SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) as bounced, ROUND(100.0 * SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) / COUNT(*)) as bounce_rate FROM (SELECT pv.session_id, pv.device_type, s.cnt FROM page_views pv INNER JOIN (SELECT session_id, COUNT(*) as cnt FROM page_views WHERE created_at >= ? GROUP BY session_id) s ON pv.session_id = s.session_id WHERE pv.page_num = 1 AND pv.created_at >= ?) GROUP BY device_type ORDER BY sessions DESC`).bind(since, since),
    env.DB.prepare(`SELECT CASE WHEN referrer = '' THEN 'Direct' WHEN referrer LIKE '%google%' THEN 'Google Search' WHEN referrer LIKE '%linkedin%' THEN 'LinkedIn' WHEN referrer LIKE '%twitter%' OR referrer LIKE '%t.co%' THEN 'Twitter/X' WHEN referrer LIKE '%facebook%' THEN 'Facebook' WHEN referrer LIKE '%chatgpt%' THEN 'ChatGPT' WHEN referrer LIKE '%paddyspeaks%' THEN 'Internal' ELSE 'Other Referral' END as source, COUNT(*) as sessions, SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) as bounced, ROUND(100.0 * SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) / COUNT(*)) as bounce_rate FROM (SELECT pv.session_id, pv.referrer, s.cnt FROM page_views pv INNER JOIN (SELECT session_id, COUNT(*) as cnt FROM page_views WHERE created_at >= ? GROUP BY session_id) s ON pv.session_id = s.session_id WHERE pv.page_num = 1 AND pv.created_at >= ?) GROUP BY source HAVING sessions >= 2 ORDER BY sessions DESC`).bind(since, since),
    env.DB.prepare(`SELECT CASE WHEN is_new = 1 THEN 'New Visitor' ELSE 'Returning' END as visitor_type, COUNT(*) as sessions, SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) as bounced, ROUND(100.0 * SUM(CASE WHEN cnt = 1 THEN 1 ELSE 0 END) / COUNT(*)) as bounce_rate FROM (SELECT pv.session_id, pv.is_new, s.cnt FROM page_views pv INNER JOIN (SELECT session_id, COUNT(*) as cnt FROM page_views WHERE created_at >= ? GROUP BY session_id) s ON pv.session_id = s.session_id WHERE pv.page_num = 1 AND pv.created_at >= ?) GROUP BY visitor_type ORDER BY sessions DESC`).bind(since, since),
  ]);

  const filters = {};
  if (filterCountry) filters.country = filterCountry;
  if (filterPage) filters.page = filterPage;
  if (filterCity) filters.city = filterCity;
  if (filterBrowser) filters.browser = filterBrowser;
  if (filterOs) filters.os = filterOs;
  if (filterDevice) filters.device = filterDevice;
  if (filterReferrer) filters.referrer = filterReferrer;
  if (filterOrg) filters.as_org = filterOrg;

  const data = {
    period,
    filters,
    overview: batch[0].results[0] || { total_views: 0, unique_visitors: 0 },
    daily: batch[1].results,
    topPages: batch[2].results,
    countries: batch[3].results,
    cities: batch[4].results,
    browsers: batch[5].results,
    oses: batch[6].results,
    devices: batch[7].results,
    referrers: batch[8].results,
    screens: batch[9].results,
    languages: batch[10].results,
    campaigns: batch[11].results,
    hourly: batch[12].results,
    timezones: batch[13].results,
    dayOfWeek: batch[14].results,
    recentActivity: batch[15].results,
    organizations: batch[16].results,
    contentGroups: batch[17].results,
    bounce: batch[18].results[0] || { total_sessions: 0, bounced_sessions: 0 },
    previousPeriod: batch[19].results[0] || { total_views: 0, unique_visitors: 0 },
    entryPages: batch[20].results,
    exitPages: batch[21].results,
    searchKeywords: batch[22].results,
    notFoundPages: batch[23].results,
    readingCompletion: batch[24].results,
    performance: batch[25].results[0] || { avg_load: 0, max_load: 0 },
    bounceByPage: batch[26].results,
    bounceByDevice: batch[27].results,
    bounceBySource: batch[28].results,
    bounceByVisitorType: batch[29].results,
  };

  // Bot detection (read-path only — flags, never drops). An org is bot-like if it
  // is a compute cloud by name, or a cookieless sweeper by behaviour (a fresh id
  // every hit, "new" every time, zero dwell). We tag the org list and the Recent
  // Activity feed, and roll up how much traffic that accounts for, so the dashboard
  // can show humans-only without changing what is collected.
  // Tag the org table + Recent Activity for display. botOrgSet was computed in the
  // pre-pass and already excluded from the metric totals above; reuse it so the
  // "excluded from totals" set and the "BOT" tags are exactly the same.
  for (const o of data.organizations) {
    o.bot = botOrgSet.has(o.as_org);
    o.botReason = o.bot ? (isDatacenterOrg(o.as_org) ? 'datacenter' : 'cookieless_sweeper') : '';
  }
  let botViews = 0, botPeople = 0;
  for (const o of data.organizations) if (o.bot) { botViews += o.views; botPeople += o.people; }
  for (const r of data.recentActivity) r.bot = r.as_org ? botOrgSet.has(r.as_org) : false;
  data.bots = {
    orgs: [...botOrgSet],
    views: botViews,
    people: botPeople,
    excludedFromMetrics: botExcl !== '',
    note: 'Bots are excluded from the totals; collection is unchanged.',
  };

  // Server-side hit counts (separate table)
  try {
    const serverHits = await env.DB.prepare(
      `SELECT COUNT(*) as total_hits FROM server_hits WHERE created_at >= ?`
    ).bind(since).first();
    const serverByPage = await env.DB.prepare(
      `SELECT page, COUNT(*) as hits FROM server_hits WHERE created_at >= ? GROUP BY page ORDER BY hits DESC LIMIT 15`
    ).bind(since).all();
    data.serverHits = serverHits || { total_hits: 0 };
    data.serverTopPages = serverByPage.results || [];
  } catch (e) {
    data.serverHits = { total_hits: 0 };
    data.serverTopPages = [];
  }

  const response = new Response(JSON.stringify(data), {
    headers: { ...ch, 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=600', 'X-Cache': 'MISS' },
  });

  const cacheResponse = new Response(JSON.stringify(data), {
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=600' },
  });
  cache.put(cacheKey, cacheResponse).catch(() => {});

  return response;
}

/* ───────── Decision metrics + insights (Phase 2) ───────── */
async function handleInsights(request, env, url, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;

  // Edge-cache (5 min). These aggregations scan large slices of page_views, so
  // without this every dashboard refresh re-reads them and burns the D1 daily
  // rows-read quota. Auth is checked above, so only authenticated requests
  // reach the cache; the key is URL-only (period/filters live in the query).
  const cacheKey = new Request(request.url, { headers: { 'Authorization': '' } });
  const cache = caches.default;
  const cachedResp = await cache.match(cacheKey);
  if (cachedResp) return new Response(await cachedResp.text(), { headers: { ...ch, 'Content-Type': 'application/json', 'X-Cache': 'HIT' } });

  const period = url.searchParams.get('period') || '7d';
  const days = { '1d': 1, '7d': 7, '30d': 30, '90d': 90, 'all': 3650 }[period] || 7;
  const nowMs = Date.now();
  const since = new Date(nowMs - days * 86400000).toISOString();
  const prevSince = new Date(nowMs - days * 2 * 86400000).toISOString();
  const T = THRESHOLDS;

  const excludeMe = url.searchParams.get('exclude_me') !== '0';
  const excl = excludeMe ? ' AND visitor_id NOT IN (SELECT visitor_id FROM excluded_visitors)' : '';

  const sessRoll = `
    SELECT session_id, MIN(created_at) AS start_at,
      MAX(duration) AS dur, MAX(scroll_depth) AS scr, COUNT(*) AS pc,
      MAX(device_type) AS device,
      MAX(CASE WHEN page_num=1 THEN referrer END) AS referrer,
      MAX(CASE WHEN page_num=1 THEN utm_source END) AS utm_source,
      MAX(CASE WHEN page_num=1 THEN utm_medium END) AS utm_medium,
      MAX(visitor_id) AS visitor_id
    FROM page_views WHERE created_at >= ?${excl} GROUP BY session_id LIMIT 20000`;

  const batchA = await env.DB.batch([
    env.DB.prepare(sessRoll).bind(since),
    env.DB.prepare(`SELECT session_id, MAX(duration) AS dur, MAX(scroll_depth) AS scr, COUNT(*) AS pc FROM page_views WHERE created_at >= ? AND created_at < ?${excl} GROUP BY session_id LIMIT 20000`).bind(prevSince, since),
    env.DB.prepare(`SELECT anonymous_visitor_id AS visitor_id, first_seen AS fs FROM visitors WHERE last_seen >= ?`).bind(since),
    env.DB.prepare(`SELECT page,
        COUNT(DISTINCT session_id) AS readers,
        SUM(CASE WHEN page_num=1 THEN 1 ELSE 0 END) AS entrances,
        COUNT(DISTINCT CASE WHEN scroll_depth>=? OR duration>=? THEN session_id END) AS engaged_readers,
        ROUND(AVG(CASE WHEN duration>0 THEN duration END)) AS avg_time
      FROM page_views WHERE created_at >= ?${excl} AND page LIKE '/articles/%'
      GROUP BY page HAVING readers >= 3 ORDER BY readers DESC LIMIT 100`).bind(T.engagedScrollPct, T.engagedActiveSeconds, since),
    env.DB.prepare(`SELECT DATE(created_at) AS d, COUNT(DISTINCT session_id) AS sessions FROM page_views WHERE created_at >= ?${excl} GROUP BY d ORDER BY d`).bind(since),
  ]);

  const sessions = batchA[0].results || [];
  const prevSessions = batchA[1].results || [];
  const firstSeen = new Map((batchA[2].results || []).map(r => [r.visitor_id, Date.parse(r.fs)]));
  const pageRows = batchA[3].results || [];
  const dailySeries = (batchA[4].results || []).map(r => ({ date: r.d, sessions: r.sessions }));

  const engaged = s => (s.dur >= T.engagedActiveSeconds) || (s.scr >= T.engagedScrollPct) || (s.pc >= T.engagedMinPageViews);
  const meaningfulRow = s => (s.scr >= T.engagedScrollPct) || (s.dur >= T.engagedActiveSeconds);

  const totalSessions = sessions.length;
  const engagedSessions = sessions.filter(engaged).length;
  const engagementRate = totalSessions ? engagedSessions / totalSessions : null;
  const durations = sessions.filter(s => s.dur > 0).map(s => s.dur);
  const scrolls = sessions.filter(s => s.scr > 0).map(s => s.scr);
  const visitorsSet = new Set(sessions.map(s => s.visitor_id));
  const totalVisitors = visitorsSet.size;

  const returningVisitors = new Set();
  for (const s of sessions) {
    const fs = firstSeen.get(s.visitor_id);
    if (fs != null && Math.floor(Date.parse(s.start_at) / 86400000) > Math.floor(fs / 86400000)) returningVisitors.add(s.visitor_id);
  }
  const meaningfulVisitors = new Set(sessions.filter(meaningfulRow).map(s => s.visitor_id));

  const prevEngaged = prevSessions.filter(engaged).length;
  const prevEngagementRate = prevSessions.length ? prevEngaged / prevSessions.length : null;

  const sessionSource = new Map();
  const srcAgg = new Map();
  for (const s of sessions) {
    const src = sourceOf({ referrer: s.referrer || '', utm_source: s.utm_source || '', utm_medium: s.utm_medium || '' });
    sessionSource.set(s.session_id, src);
    if (!srcAgg.has(src)) srcAgg.set(src, { source: src, visitorsSet: new Set(), sessions: 0, engaged: 0, durs: [], pages: 0, returning: new Set() });
    const g = srcAgg.get(src);
    g.visitorsSet.add(s.visitor_id); g.sessions++; g.pages += s.pc;
    if (engaged(s)) g.engaged++;
    if (s.dur > 0) g.durs.push(s.dur);
    if (returningVisitors.has(s.visitor_id)) g.returning.add(s.visitor_id);
  }
  let sources = [...srcAgg.values()].map(g => ({
    source: g.source, visitors: g.visitorsSet.size, sessions: g.sessions,
    engagedSessions: g.engaged, engagementRate: g.sessions ? g.engaged / g.sessions : 0,
    medianActiveS: median(g.durs), pagesPerSession: g.sessions ? +(g.pages / g.sessions).toFixed(1) : 0,
    returningRate: g.visitorsSet.size ? g.returning.size / g.visitorsSet.size : 0,
  }));
  sources = classifySources(sources).sort((a, b) => b.visitors - a.visitors);

  let content = pageRows.map(r => ({
    path: r.page, readers: r.readers, entrances: r.entrances,
    engagedReaders: r.engaged_readers, engagementRate: r.readers ? r.engaged_readers / r.readers : 0,
    avgTime: r.avg_time || 0,
  }));
  content = classifyContent(content);

  const durationCoverage = totalSessions ? durations.length / totalSessions : null;
  const scrollCoverage = totalSessions ? scrolls.length / totalSessions : null;

  const dev = { mobile: { e: 0, n: 0 }, desktop: { e: 0, n: 0 } };
  for (const s of sessions) {
    const k = s.device === 'Mobile' ? 'mobile' : (s.device === 'Desktop' ? 'desktop' : null);
    if (k) { dev[k].n++; if (engaged(s)) dev[k].e++; }
  }

  let goalsCount = 0, conversionVisitors = new Set(), interviewCompletions = 0;
  let studio = { visitors: 0, starts: 0, completions: 0, completionRate: null, prevCompletionRate: null, funnel: {}, tracks: [], abandonStep: '' };
  let dqEvents = { botRate: null, internalRate: null, lastEventAt: null, freshnessMin: null };
  let searchGaps = 0;
  let eventsTableOk = false;
  try {
    const batchB = await env.DB.batch([
      env.DB.prepare(`SELECT session_id, anonymous_visitor_id AS vid, event_name, properties FROM events WHERE occurred_at >= ? AND event_name IN ('question_completed','quiz_completed','simulator_completed','related_click','cta_click') LIMIT 20000`).bind(since),
      env.DB.prepare(`SELECT event_name, COUNT(DISTINCT anonymous_visitor_id) AS v FROM events WHERE occurred_at >= ? AND event_name IN ('interview_studio_opened','track_viewed','track_selected','question_viewed','question_started','answer_submitted','question_completed','quiz_started','quiz_completed','simulator_started','simulator_completed') GROUP BY event_name`).bind(since),
      env.DB.prepare(`SELECT json_extract(properties,'$.track') AS track, COUNT(DISTINCT anonymous_visitor_id) AS visitors, SUM(CASE WHEN event_name IN ('question_started','quiz_started','simulator_started') THEN 1 ELSE 0 END) AS starts, SUM(CASE WHEN event_name IN ('question_completed','quiz_completed','simulator_completed') THEN 1 ELSE 0 END) AS completions, SUM(CASE WHEN event_name='answer_submitted' THEN 1 ELSE 0 END) AS answers, SUM(CASE WHEN event_name='answer_correct' THEN 1 ELSE 0 END) AS correct, SUM(CASE WHEN event_name='hint_requested' THEN 1 ELSE 0 END) AS hints FROM events WHERE occurred_at >= ? AND json_extract(properties,'$.track') IS NOT NULL GROUP BY track ORDER BY visitors DESC`).bind(since),
      env.DB.prepare(`SELECT bot_class, SUM(internal) AS internal, COUNT(*) AS c FROM events WHERE occurred_at >= ? GROUP BY bot_class`).bind(since),
      env.DB.prepare(`SELECT MAX(occurred_at) AS last FROM events`),
      env.DB.prepare(`SELECT COUNT(*) AS c FROM events WHERE occurred_at >= ? AND event_name='no_search_results'`).bind(since),
      env.DB.prepare(`SELECT SUM(CASE WHEN event_name='question_started' THEN 1 ELSE 0 END) AS starts, SUM(CASE WHEN event_name='question_completed' THEN 1 ELSE 0 END) AS completions, COUNT(DISTINCT anonymous_visitor_id) AS visitors FROM events WHERE occurred_at >= ? AND occurred_at < ?`).bind(prevSince, since),
      env.DB.prepare(`SELECT COUNT(DISTINCT anonymous_visitor_id) AS v FROM events WHERE occurred_at >= ? AND (event_name IN ('interview_studio_opened','track_viewed','track_selected','question_viewed','question_started','answer_submitted','answer_correct','answer_incorrect','code_run','explanation_viewed','question_completed','quiz_started','quiz_completed','simulator_started','simulator_completed','flashcard_reviewed') OR json_extract(properties,'$.track') IS NOT NULL)`).bind(since),
    ]);
    eventsTableOk = true;

    for (const g of (batchB[0].results || [])) {
      goalsCount++;
      if (g.vid) conversionVisitors.add(g.vid);
      if (['question_completed', 'quiz_completed', 'simulator_completed'].includes(g.event_name)) interviewCompletions++;
    }
    const funnel = {}; for (const r of (batchB[1].results || [])) funnel[r.event_name] = r.v;
    studio.funnel = funnel;
    studio.visitors = (batchB[7].results && batchB[7].results[0] && batchB[7].results[0].v) || 0;
    studio.starts = (funnel.question_started || 0) + (funnel.quiz_started || 0);
    studio.completions = (funnel.question_completed || 0) + (funnel.quiz_completed || 0);
    studio.completionRate = studio.starts ? studio.completions / studio.starts : null;
    studio.tracks = (batchB[2].results || []).map(t => ({
      track: t.track, visitors: t.visitors, starts: t.starts, completions: t.completions,
      completionRate: t.starts ? t.completions / t.starts : null,
      correctRate: t.answers ? t.correct / t.answers : null,
      hintRate: t.starts ? t.hints / t.starts : null,
    }));
    let totalEv = 0, botEv = 0, internalEv = 0;
    for (const r of (batchB[3].results || [])) { totalEv += r.c; if (r.bot_class !== 'human') botEv += r.c; internalEv += (r.internal || 0); }
    if (totalEv) { dqEvents.botRate = botEv / totalEv; dqEvents.internalRate = internalEv / totalEv; }
    dqEvents.lastEventAt = (batchB[4].results && batchB[4].results[0] && batchB[4].results[0].last) || null;
    if (dqEvents.lastEventAt) dqEvents.freshnessMin = Math.round((nowMs - Date.parse(dqEvents.lastEventAt)) / 60000);
    searchGaps = (batchB[5].results && batchB[5].results[0] && batchB[5].results[0].c) || 0;
    const pv = batchB[6].results && batchB[6].results[0];
    if (pv && pv.starts) studio.prevCompletionRate = pv.completions / pv.starts;
  } catch (e) { /* events table not migrated yet */ }

  for (const v of conversionVisitors) meaningfulVisitors.add(v);

  const overview = {
    sessions: totalSessions, engagedSessions, engagementRate,
    bounceRate: engagementRate == null ? null : 1 - engagementRate,
    visitors: totalVisitors, returningVisitors: returningVisitors.size,
    returningRate: totalVisitors ? returningVisitors.size / totalVisitors : null,
    newVisitors: totalVisitors - returningVisitors.size,
    meaningfulVisitors: meaningfulVisitors.size,
    medianActiveS: median(durations), p75ActiveS: percentile(durations, 75),
    medianScroll: median(scrolls),
    goals: goalsCount, conversionRate: totalVisitors ? conversionVisitors.size / totalVisitors : null,
    interviewCompletions,
    smallSample: totalSessions < T.smallSampleFloor,
  };

  const dataQuality = { durationCoverage, scrollCoverage, ...dqEvents, eventsTableOk };

  const agg = {
    current: { sessions: totalSessions, engagementRate, visitors: totalVisitors, goals: goalsCount, conversionRate: overview.conversionRate, medianActiveS: overview.medianActiveS },
    previous: { sessions: prevSessions.length, engagementRate: prevEngagementRate, studioVisitors: (studio && studio.prevVisitors) || null },
    sources, content, searchGaps, dailySeries,
    byDevice: {
      mobile: { engagementRate: dev.mobile.n ? dev.mobile.e / dev.mobile.n : 0, sessions: dev.mobile.n },
      desktop: { engagementRate: dev.desktop.n ? dev.desktop.e / dev.desktop.n : 0, sessions: dev.desktop.n },
    },
    dataQuality,
    studio: { visitors: studio.visitors, completionRate: studio.completionRate, prevCompletionRate: studio.prevCompletionRate, abandonStep: studio.abandonStep },
  };
  const insights = generateInsights(agg);

  const body = JSON.stringify({
    period, thresholds: T, overview,
    previous: { sessions: prevSessions.length, engagementRate: prevEngagementRate },
    sources, content, studio, dataQuality, searchGaps, insights,
  });
  cache.put(cacheKey, new Response(body, { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=1800' } })).catch(() => {});
  return new Response(body, { headers: { ...ch, 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=1800', 'X-Cache': 'MISS' } });
}

/* ───────── Journeys & Retention (Phase 4) ───────── */
function weekKey(ms) {
  const d = new Date(ms);
  const dow = (d.getUTCDay() + 6) % 7;
  const mon = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - dow));
  return mon.toISOString().slice(0, 10);
}

async function handleJourneys(request, env, url, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;

  // Edge-cache (5 min): the cohort query full-scans page_views, so repeated
  // dashboard loads would otherwise burn the D1 daily rows-read quota.
  const cacheKey = new Request(request.url, { headers: { 'Authorization': '' } });
  const cache = caches.default;
  const cachedResp = await cache.match(cacheKey);
  if (cachedResp) return new Response(await cachedResp.text(), { headers: { ...ch, 'Content-Type': 'application/json', 'X-Cache': 'HIT' } });

  const period = url.searchParams.get('period') || '30d';
  const days = { '1d': 1, '7d': 7, '30d': 30, '90d': 90, 'all': 3650 }[period] || 30;
  const nowMs = Date.now();
  const since = new Date(nowMs - days * 86400000).toISOString();
  const cohortSince = new Date(nowMs - 63 * 86400000).toISOString();
  const excludeMe = url.searchParams.get('exclude_me') !== '0';
  const excl = excludeMe ? ' AND visitor_id NOT IN (SELECT visitor_id FROM excluded_visitors)' : '';

  const batch = await env.DB.batch([
    env.DB.prepare(`SELECT anonymous_visitor_id AS visitor_id, first_seen AS fs FROM visitors WHERE first_seen >= ?`).bind(cohortSince),
    env.DB.prepare(`SELECT DISTINCT visitor_id, DATE(created_at) AS d FROM page_views WHERE created_at >= ? LIMIT 100000`).bind(cohortSince),
    env.DB.prepare(`SELECT session_id, page, id FROM page_views WHERE created_at >= ?${excl} ORDER BY session_id, id LIMIT 50000`).bind(since),
  ]);

  const cohortRows = batch[0].results || [];
  const activityRows = batch[1].results || [];
  const seqRows = batch[2].results || [];
  const DAY = 86400000;

  const activeByVisitorDay = new Set();
  const hasPageView = new Set();
  for (const r of activityRows) {
    activeByVisitorDay.add(`${r.visitor_id}:${Math.floor(Date.parse(r.d + 'T00:00:00Z') / DAY)}`);
    hasPageView.add(r.visitor_id);
  }
  // Build cohorts from visitors with real page-view activity only. A roll-up row
  // with no page view (events-only, a bot on /e/i, or a launch-day first_seen
  // stamp) is not a page-based cohort member — see cohortWeeks(). This both fixed
  // the 2026-10-03 launch-week artifact and keeps a future /e/i flood from
  // inflating a cohort.
  const weeks = cohortWeeks(cohortRows, hasPageView, weekKey);
  const retentionDays = [1, 7, 30];
  const cohorts = [...weeks.entries()].sort((a, b) => b[0].localeCompare(a[0])).map(([wk, cohortMap]) => {
    const r = retention(cohortMap, activeByVisitorDay, nowMs, retentionDays);
    return { week: wk, size: r.size, d1: r.windows[1], d7: r.windows[7], d30: r.windows[30] };
  });

  const bySession = new Map();
  for (const r of seqRows) {
    if (!bySession.has(r.session_id)) bySession.set(r.session_id, []);
    bySession.get(r.session_id).push(r.page);
  }
  const landings = new Map(), exits = new Map(), transitions = new Map(), paths = new Map();
  let crossDomain = 0;
  const isStudio = p => /^\/interview/.test(p || '');
  for (const seq of bySession.values()) {
    if (!seq.length) continue;
    landings.set(seq[0], (landings.get(seq[0]) || 0) + 1);
    exits.set(seq[seq.length - 1], (exits.get(seq[seq.length - 1]) || 0) + 1);
    for (let i = 0; i < seq.length - 1; i++) {
      const key = seq[i] + ' → ' + seq[i + 1];
      transitions.set(key, (transitions.get(key) || 0) + 1);
      if (isStudio(seq[i]) !== isStudio(seq[i + 1])) crossDomain++;
    }
    const pk = seq.slice(0, 3).join(' → ');
    paths.set(pk, (paths.get(pk) || 0) + 1);
  }
  const top = (m, n) => [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => ({ key: k, count: v }));

  const body = JSON.stringify({
    period,
    retention: { days: retentionDays, cohorts },
    landings: top(landings, 15),
    transitions: top(transitions, 20),
    exits: top(exits, 15),
    paths: top(paths, 15),
    crossDomainTransitions: crossDomain,
    sessions: bySession.size,
  });
  cache.put(cacheKey, new Response(body, { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=1800' } })).catch(() => {});
  return new Response(body, { headers: { ...ch, 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=1800', 'X-Cache': 'MISS' } });
}

/* ───────── Realtime ───────── */

async function handleRealtime(request, env, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;

  // Compare in SQLite's own datetime format. page_views.created_at defaults to
  // datetime('now') ("2026-10-02 04:10:55" — a space, no 'T'/'Z'); a JS
  // toISOString() threshold ("...T...Z") sorts AFTER it lexicographically, so
  // the old `created_at >= ?` bind excluded every same-day row and "active now"
  // was always 0. Building the threshold with datetime('now','-5 minutes')
  // keeps both sides in the same format. (Multi-day windows elsewhere only
  // differ by sub-second at the boundary, so this bug is unique to the 5-min
  // realtime window.)
  const result = await env.DB.prepare(`
    SELECT COUNT(DISTINCT session_id) as active_visitors, COUNT(*) as recent_views
    FROM page_views WHERE created_at >= datetime('now', '-5 minutes')
  `).first();

  return new Response(JSON.stringify(result), {
    headers: { ...ch, 'Content-Type': 'application/json' },
  });
}

/* ───────── CSV Export ───────── */

async function handleExport(request, env, url, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;

  const period = url.searchParams.get('period') || '30d';
  const days = { '1d': 1, '7d': 7, '30d': 30, '90d': 90, 'all': 3650 }[period] || 30;
  const since = new Date(Date.now() - days * 86400000).toISOString();

  const result = await env.DB.prepare(`
    SELECT created_at, page, referrer, country, city, region, browser, os, device_type, screen, language, duration, scroll_depth, is_new, utm_source, utm_medium, utm_campaign, as_org, timezone
    FROM page_views WHERE created_at >= ?
    ORDER BY created_at DESC LIMIT 10000
  `).bind(since).all();

  const headers = ['date','page','referrer','country','city','region','browser','os','device','screen','language','duration_sec','scroll_pct','is_new','utm_source','utm_medium','utm_campaign','organization','timezone'];
  let csv = headers.join(',') + '\n';
  for (const r of result.results) {
    csv += [r.created_at, '"'+r.page+'"', '"'+r.referrer+'"', r.country, '"'+r.city+'"', '"'+r.region+'"', r.browser, r.os, r.device_type, r.screen, r.language, r.duration, r.scroll_depth, r.is_new, r.utm_source, r.utm_medium, r.utm_campaign, '"'+r.as_org+'"', r.timezone].join(',') + '\n';
  }

  return new Response(csv, {
    headers: { ...ch, 'Content-Type': 'text/csv', 'Content-Disposition': 'attachment; filename="paddyspeaks-analytics-' + period + '.csv"' },
  });
}

/* ───────── Exclude Visitors ───────── */

async function handleExcludeAdd(request, env, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;
  try {
    const data = await request.json();
    const vid = data.visitor_id;
    const label = data.label || '';
    if (!vid) return new Response(JSON.stringify({ error: 'Missing visitor_id' }), { status: 400, headers: { ...ch, 'Content-Type': 'application/json' } });
    await env.DB.prepare('INSERT OR IGNORE INTO excluded_visitors (visitor_id, label) VALUES (?, ?)').bind(vid, label).run();
    return new Response(JSON.stringify({ ok: true }), { headers: { ...ch, 'Content-Type': 'application/json' } });
  } catch (e) {
    return new Response(JSON.stringify({ error: e.message }), { status: 500, headers: { ...ch, 'Content-Type': 'application/json' } });
  }
}

async function handleExcludeRemove(request, env, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;
  try {
    const data = await request.json();
    await env.DB.prepare('DELETE FROM excluded_visitors WHERE visitor_id = ?').bind(data.visitor_id).run();
    return new Response(JSON.stringify({ ok: true }), { headers: { ...ch, 'Content-Type': 'application/json' } });
  } catch (e) {
    return new Response(JSON.stringify({ error: e.message }), { status: 500, headers: { ...ch, 'Content-Type': 'application/json' } });
  }
}

async function handleExcludeList(request, env, ch) {
  const authError = authenticate(request, env, ch);
  if (authError) return authError;
  const result = await env.DB.prepare('SELECT visitor_id, label, created_at FROM excluded_visitors ORDER BY created_at DESC').all();
  return new Response(JSON.stringify(result.results), { headers: { ...ch, 'Content-Type': 'application/json' } });
}

/* ───────── Helpers ───────── */

function authenticate(request, env, ch) {
  if (!isAdmin(request, env)) {
    return new Response(JSON.stringify({ error: 'Unauthorized' }), {
      status: 401,
      headers: { ...ch, 'Content-Type': 'application/json' },
    });
  }
  return null;
}

function sanitize(str) { return String(str).slice(0, 500); }

function parseBrowser(ua) {
  if (/Edg\//.test(ua)) return 'Edge';
  if (/OPR\/|Opera/.test(ua)) return 'Opera';
  if (/Chrome\//.test(ua) && !/Chromium/.test(ua)) return 'Chrome';
  if (/Safari\//.test(ua) && !/Chrome/.test(ua)) return 'Safari';
  if (/Firefox\//.test(ua)) return 'Firefox';
  if (/MSIE|Trident/.test(ua)) return 'IE';
  if (/bot|crawl|spider/i.test(ua)) return 'Bot';
  return 'Other';
}

function parseOS(ua) {
  if (/Windows/.test(ua)) return 'Windows';
  if (/Mac OS X/.test(ua)) return 'macOS';
  if (/Android/.test(ua)) return 'Android';
  if (/iPhone|iPad|iPod/.test(ua)) return 'iOS';
  if (/Linux/.test(ua)) return 'Linux';
  if (/CrOS/.test(ua)) return 'ChromeOS';
  return 'Other';
}

function parseDevice(ua) {
  if (/Mobi|Android.*Mobile|iPhone|iPod/.test(ua)) return 'Mobile';
  if (/iPad|Android(?!.*Mobile)|Tablet/.test(ua)) return 'Tablet';
  return 'Desktop';
}
