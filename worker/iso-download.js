// SPDX-License-Identifier: AGPL-3.0-or-later  (a network service: changed versions must offer their source to its users)
// Cloudflare Worker: serves the newest Sunshine OS ISO as ONE file.
// GitHub Releases refuse files of 2 GiB or more, so the ISO is stored there in parts. This Worker looks up the newest
// ISO of the asked edition and channel (default: Sol, Release) in the website's release.json and streams its parts back to back as a single download
// (nothing is stored or buffered here; the join costs no extra time). Range requests work, so downloads can be resumed.
//
// release.json entry: { "file": "SunshineOS_1.0_Release_2026-11-12.iso", "date": "...", "version": "...", "size": N,
//                       "parts": [ { "url": "https://github.com/.../releases/download/<tag>/<file>.part1", "size": N }, ... ] }
const RELEASES = "https://tak0dan.github.io/sunshineos-site/release.json";
// The default is the main edition (Sol), newest Release. Other editions are asked for explicitly:  ?edition=Sirius&channel=Testing
// (names are letters only; an entry without "edition" belongs to Sol). The main download button never carries these parameters.
async function newest(ctx, edition, channel, compression) {
  const r = await fetch(RELEASES, { cf: { cacheTtl: 120, cacheEverything: true } });
  if (!r.ok) throw new Error("release.json: HTTP " + r.status);
  const list = ((await r.json()).releases || []).filter(x => (x.parts || []).length && /\.iso$/.test(x.file || "") &&
    (x.edition || "Sol") === edition && x.channel === channel &&
    (!compression || (x.compression || "standard") === compression));
  list.sort((a, b) => String(b.date).localeCompare(String(a.date)) ||
    String(b.version).localeCompare(String(a.version), undefined, { numeric: true }) ||
    ((a.compression || "standard") === "standard" ? -1 : 0) - ((b.compression || "standard") === "standard" ? -1 : 0));
  if (!list.length) throw new Error("no release with parts");
  return list[0];
}

// GitHub's answer to a request from Cloudflare's shared network is sometimes an error or an empty body (it never happens from a normal
// connection). Check status, declared length and that the first chunk is not empty, and retry before any byte has been sent on.
async function openSlice(s) {
  const expected = s.to - s.from + 1;
  let last;
  for (let attempt = 1; attempt <= 6; attempt++) {
    try {
      const r = await fetch(s.url, { headers: s.whole ? {} : { Range: "bytes=" + s.from + "-" + s.to }, redirect: "follow" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const len = Number(r.headers.get("content-length"));
      if (len && len !== expected) throw new Error("length " + len + " instead of " + expected);
      const reader = r.body.getReader();
      const first = await reader.read();
      if (first.done || !first.value || !first.value.byteLength) throw new Error("empty body");
      reader.releaseLock();
      return { body: r.body, first: first.value };
    } catch (e) {
      last = e; console.error("part request failed (attempt " + attempt + "): " + e.message);
      await new Promise(res => setTimeout(res, 200 * attempt));
    }
  }
  throw last;
}

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
    // never stream the ISO into a frame (the Cloudflare dashboard preview does that and freezes the editor)
    if (request.headers.get("Sec-Fetch-Dest") === "iframe") return new Response("Sunshine OS download endpoint: open this address directly to download the ISO.\n", { status: 200 });
    const q = new URL(request.url).searchParams;
    const edition = q.get("edition") || "Sol", channel = q.get("channel") || "Release", compression = q.get("compression");
    if (!/^[A-Za-z]{1,20}$/.test(edition) || !/^(Release|Beta|Testing)$/.test(channel) || (compression && !/^(standard|compact|performance|alpha)$/.test(compression))) return new Response("Unknown edition, channel or compression profile", { status: 400 });
    let rel;
    try { rel = await newest(ctx, edition, channel, compression); } catch (e) { return new Response("No ISO is published yet (" + e.message + ")", { status: 503 }); }
    const partArg = q.get("part");
    if (partArg !== null) {
      const index = Number(partArg) - 1;
      if (!Number.isInteger(index) || index < 0 || index >= rel.parts.length) return new Response("Unknown ISO part", { status: 404 });
      const p = rel.parts[index], headers = {
        "Content-Type": "application/octet-stream",
        "Content-Length": String(p.size),
        "Cache-Control": "no-store",
        "Access-Control-Allow-Origin": "*",
      };
      if (request.method === "HEAD") return new Response(null, { status: 200, headers });
      const failed = message => new Response(message, { status: 502, headers: { "Content-Type": "text/plain", "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*" } });
      try {
        const upstream = await fetch(p.url, { redirect: "follow" });
        if (!upstream.ok || !upstream.body) return failed("Part host returned HTTP " + upstream.status);
        const upstreamLength = Number(upstream.headers.get("content-length"));
        if (upstreamLength && upstreamLength !== p.size) return failed("Part size does not match release metadata");
        return new Response(upstream.body, { status: 200, headers });
      } catch (e) { return failed("Part download failed"); }
    }
    const total = rel.parts.reduce((n, p) => n + p.size, 0);
    const headers = {
      "Content-Type": "application/octet-stream",
      "Content-Disposition": 'attachment; filename="' + rel.file + '"',
      "Accept-Ranges": "bytes",
      "Cache-Control": "no-store",
      "Access-Control-Allow-Origin": "*",
    };
    // Range: only a single "bytes=a-b" range is supported (what browsers and curl use to resume)
    let start = 0, end = total - 1, status = 200;
    const m = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("Range") || "");
    if (m && (m[1] !== "" || m[2] !== "")) {
      if (m[1] === "") { start = Math.max(0, total - Number(m[2])); }
      else { start = Number(m[1]); if (m[2] !== "") end = Math.min(end, Number(m[2])); }
      if (start > end || start >= total) return new Response("Range not satisfiable", { status: 416, headers: { "Content-Range": "bytes */" + total } });
      status = 206; headers["Content-Range"] = "bytes " + start + "-" + end + "/" + total;
    }
    headers["Content-Length"] = String(end - start + 1);
    if (request.method === "HEAD") return new Response(null, { status, headers });

    // which slices of which parts make up [start, end]
    const slices = []; let off = 0;
    for (const p of rel.parts) {
      const a = Math.max(start, off), b = Math.min(end, off + p.size - 1);
      if (a <= b) slices.push({ url: p.url, from: a - off, to: b - off, whole: a === off && b === off + p.size - 1 });
      off += p.size;
    }
    // The parts are piped into one IdentityTransformStream with pipeTo(): the runtime moves the bytes natively, so no JavaScript runs per
    // chunk (a JS read/enqueue loop exhausts the free plan's CPU budget and the download is cut off after a few MB or a few hundred MB).
    const { readable, writable } = new IdentityTransformStream();
    ctx.waitUntil((async () => {
      try {
        for (const s of slices) {
          const part = await openSlice(s);
          const w = writable.getWriter(); await w.write(part.first); w.releaseLock();
          await part.body.pipeTo(writable, { preventClose: true });
        }
        await writable.close();
      } catch (e) { try { await writable.abort(e); } catch (_) {} }
    })());
    return new Response(readable, { status, headers });
  },
};
