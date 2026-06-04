// Streaming chat client + merchant polling helpers.

export async function streamChat(threadId, message, handlers) {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message }),
  });
  if (!res.ok || !res.body) throw new Error(`chat failed: ${res.status}`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let nl;
    while ((nl = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (!line) continue;
      let ev;
      try {
        ev = JSON.parse(line);
      } catch {
        continue;
      }
      handlers[ev.type]?.(ev);
    }
  }
}

export async function getSession(id) {
  const r = await fetch(`/ucp/v1/checkout-sessions/${id}`);
  return r.ok ? r.json() : null;
}

export async function getOrder(id) {
  const r = await fetch(`/ucp/v1/orders/${id}`);
  return r.ok ? r.json() : null;
}

export async function getSkills() {
  const r = await fetch("/api/skills");
  return r.ok ? (await r.json()).skills : [];
}

export const fmt = (minor, currency = "EUR") =>
  new Intl.NumberFormat("en-IE", { style: "currency", currency }).format(
    (minor || 0) / 100
  );
