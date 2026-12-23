async function hashKey(key) {
  const data = new TextEncoder().encode(key);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map(b => b.toString(16).padStart(2, "0"))
    .join("");
}

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname !== "/verify") {
      return json({ error: "Not found" }, 404);
    }

    if (request.method !== "POST") {
      return json({ error: "Method not allowed" }, 405);
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: "Invalid JSON" }, 400);
    }

    if (typeof body.key !== "string" ||
        body.key.length < 1 ||
        body.key.length > 512) {
      return json({ error: "Invalid key" }, 400);
    }

    const keyHash = await hashKey(body.key);

    const record = await env.DB.prepare(
      "SELECT active, expires_at FROM api_keys WHERE key_hash = ? LIMIT 1"
    ).bind(keyHash).first();

    if (!record || record.active !== 1) {
      return json({ valid: false }, 401);
    }

    const now = Math.floor(Date.now() / 1000);

    if (record.expires_at !== null && record.expires_at <= now) {
      return json({ valid: false, reason: "expired" }, 401);
    }

    return json({ valid: true });
  }
};
