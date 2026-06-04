import React, { useEffect, useRef, useState } from "react";
import { streamChat, getSession, getOrder, fmt } from "./api.js";

const THREAD_ID = "web-" + Math.random().toString(36).slice(2, 9);

const TOOL_META = {
  search_products: ["discovery", "🔍", "Search catalog"],
  get_merchant_profile: ["discovery", "📇", "Read UCP profile"],
  set_identity: ["identity", "🪪", "Establish identity"],
  create_checkout_session: ["checkout", "🛒", "Open checkout session"],
  get_checkout_session: ["checkout", "🛒", "Read session"],
  update_cart: ["checkout", "✏️", "Update cart"],
  set_shipping_address: ["fulfillment", "📦", "Set shipping address"],
  select_shipping_option: ["fulfillment", "🚚", "Select shipping"],
  apply_discount: ["discount", "🏷️", "Apply discount"],
  authorize_payment: ["payment", "🔐", "Sign AP2 mandate"],
  complete_checkout: ["checkout", "✅", "Place order"],
  cancel_checkout: ["checkout", "✖️", "Cancel session"],
  get_order: ["orders", "📍", "Track order"],
  request_adjustment: ["orders", "↩️", "Adjustment"],
};

const STAGES = [
  ["discovery", "Discovery"],
  ["cart", "Cart"],
  ["fulfillment", "Shipping"],
  ["payment", "Payment"],
  ["orders", "Order"],
];

function deriveStage(session, order) {
  if (order || session?.order) return "orders";
  if (!session) return "discovery";
  if (session.status === "ready_for_complete" || session.payment?.instruments?.length)
    return "payment";
  if (session.fulfillment?.methods?.some((m) => m.destinations?.length))
    return "fulfillment";
  if (session.line_items?.length) return "cart";
  return "discovery";
}

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm the **Alpine Outfitters** shopping agent, running on Google's UCP + AP2. " +
        "Tell me what you're shopping for — try *“waterproof trail running shoes”* or *“a 45L backpack and a headlamp”*.",
      tools: [],
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [products, setProducts] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [orderId, setOrderId] = useState(null);
  const [session, setSession] = useState(null);
  const [order, setOrder] = useState(null);
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 1e9, behavior: "smooth" });
  }, [messages]);

  // Poll the merchant for live session state.
  useEffect(() => {
    if (!sessionId) return;
    let alive = true;
    const tick = async () => {
      const s = await getSession(sessionId);
      if (alive && s) setSession(s);
    };
    tick();
    const iv = setInterval(tick, 1500);
    return () => {
      alive = false;
      clearInterval(iv);
    };
  }, [sessionId]);

  // Poll the order so tracking advances live (shipped → delivered).
  useEffect(() => {
    if (!orderId) return;
    let alive = true;
    const tick = async () => {
      const o = await getOrder(orderId);
      if (alive && o && !o.error) setOrder(o);
    };
    tick();
    const iv = setInterval(tick, 2500);
    return () => {
      alive = false;
      clearInterval(iv);
    };
  }, [orderId]);

  async function send(text) {
    const msg = (text ?? input).trim();
    if (!msg || busy) return;
    setInput("");
    setBusy(true);
    setMessages((m) => [
      ...m,
      { role: "user", content: msg, tools: [] },
      { role: "assistant", content: "", tools: [] },
    ]);

    const patchLast = (fn) =>
      setMessages((m) => {
        const copy = [...m];
        copy[copy.length - 1] = fn(copy[copy.length - 1]);
        return copy;
      });

    try {
      await streamChat(THREAD_ID, msg, {
        token: (ev) =>
          patchLast((a) => ({ ...a, content: a.content + ev.content })),
        tool_start: (ev) =>
          patchLast((a) => ({
            ...a,
            tools: [...a.tools, { name: ev.name, args: ev.args }],
          })),
        tool_end: (ev) => {
          if (ev.name === "search_products" && ev.result?.results)
            setProducts(ev.result.results);
        },
        state_ref: (ev) => {
          if (ev.session_id) setSessionId(ev.session_id);
          if (ev.order_id) setOrderId(ev.order_id);
        },
        error: (ev) =>
          patchLast((a) => ({
            ...a,
            content: a.content + `\n\n⚠️ ${ev.message}`,
          })),
      });
    } catch (e) {
      patchLast((a) => ({ ...a, content: a.content + `\n\n⚠️ ${e.message}` }));
    } finally {
      setBusy(false);
    }
  }

  const stage = deriveStage(session, order);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">⛰</span>
          <div>
            <div className="brand-name">Alpine Outfitters</div>
            <div className="brand-sub">UCP Shopping Agent · LangGraph × 智谱 GLM</div>
          </div>
        </div>
        <div className="badges">
          <span className="badge">Google UCP</span>
          <span className="badge">AP2 · Ed25519</span>
          <span className="badge">{messages.length > 1 ? "live" : "ready"}</span>
        </div>
      </header>

      <main className="layout">
        <section className="chat-pane">
          <div className="messages" ref={scrollRef}>
            {messages.map((m, i) => (
              <Message key={i} m={m} />
            ))}
            {busy && <div className="typing">agent is working…</div>}
          </div>
          <div className="composer">
            <input
              value={input}
              placeholder="Message the shopping agent…"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && send()}
              disabled={busy}
            />
            <button onClick={() => send()} disabled={busy || !input.trim()}>
              Send
            </button>
          </div>
          <div className="suggestions">
            {[
              "Waterproof trail running shoes",
              "Add a 45L backpack and a headlamp",
              "Ship to Berlin, 10115, DE — Ada, ada@example.com",
              "Apply code ALPINE20 and checkout with Google Pay",
              "Where is my order?",
            ].map((s) => (
              <button key={s} onClick={() => send(s)} disabled={busy}>
                {s}
              </button>
            ))}
          </div>
        </section>

        <aside className="inspector">
          <Stepper stage={stage} />
          {products.length > 0 && <ProductGrid products={products} />}
          {session && <SessionCard session={session} />}
          {order && <OrderCard order={order} />}
          {!session && products.length === 0 && !order && <EmptyState />}
        </aside>
      </main>
    </div>
  );
}

function Message({ m }) {
  return (
    <div className={`msg ${m.role}`}>
      {m.tools.length > 0 && (
        <div className="tool-strip">
          {m.tools.map((t, i) => {
            const [stage, emoji, label] = TOOL_META[t.name] || [
              "tool",
              "⚙️",
              t.name,
            ];
            return (
              <span className={`tool-chip ${stage}`} key={i} title={t.name}>
                {emoji} {label}
              </span>
            );
          })}
        </div>
      )}
      {m.content && (
        <div className="bubble" dangerouslySetInnerHTML={{ __html: md(m.content) }} />
      )}
    </div>
  );
}

function Stepper({ stage }) {
  const idx = STAGES.findIndex(([k]) => k === stage);
  return (
    <div className="stepper">
      {STAGES.map(([k, label], i) => (
        <div
          key={k}
          className={`step ${i < idx ? "done" : ""} ${i === idx ? "active" : ""}`}
        >
          <span className="dot">{i < idx ? "✓" : i + 1}</span>
          <span className="step-label">{label}</span>
        </div>
      ))}
    </div>
  );
}

function ProductGrid({ products }) {
  return (
    <div className="card">
      <div className="card-head">
        <span className="kicker">discovery · ucp feed</span>
        <h3>Found {products.length} item{products.length > 1 ? "s" : ""}</h3>
      </div>
      <div className="product-grid">
        {products.map((p) => (
          <div className="product" key={p.item_id}>
            <div className="product-img">{p.image || "📦"}</div>
            <div className="product-body">
              <div className="product-title">{p.title}</div>
              <div className="product-desc">{p.description}</div>
              <div className="product-row">
                <span className="price">{p.price}</span>
                <span className={`avail ${p.availability}`}>
                  {p.availability?.replace("_", " ")}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function SessionCard({ session }) {
  const currency = session.currency || "EUR";
  const totals = session.totals || [];
  const statusClass =
    {
      ready_for_complete: "ok",
      completed: "ok",
      requires_escalation: "warn",
      canceled: "warn",
    }[session.status] || "neutral";

  const shipGroups =
    session.fulfillment?.methods?.flatMap((m) => m.groups || []) || [];

  return (
    <div className="card">
      <div className="card-head">
        <span className="kicker">dev.ucp.shopping.checkout</span>
        <h3>Checkout session</h3>
        <code className="sid">{session.id}</code>
        <span className={`status ${statusClass}`}>
          {session.status?.replace(/_/g, " ")}
        </span>
      </div>

      <div className="lines">
        {(session.line_items || []).map((li) => (
          <div className="line" key={li.id}>
            <span className="li-img">{li.item?.image || "📦"}</span>
            <span className="li-title">
              {li.item?.title || li.item?.id}
              <em> × {li.quantity}</em>
            </span>
            <span className="li-amt">
              {fmt(li.totals?.[0]?.amount, currency)}
            </span>
          </div>
        ))}
      </div>

      {shipGroups.some((g) => g.options?.length) && (
        <div className="ship-opts">
          <div className="kicker">fulfillment options</div>
          {shipGroups[0].options.map((o) => (
            <div
              className={`ship-opt ${
                shipGroups[0].selected_option_id === o.id ? "sel" : ""
              }`}
              key={o.id}
            >
              <span>
                {shipGroups[0].selected_option_id === o.id ? "◉" : "○"} {o.title}
                <em> · {o.description}</em>
              </span>
              <span>{fmt(o.totals?.[0]?.amount, currency)}</span>
            </div>
          ))}
        </div>
      )}

      <div className="totals">
        {totals.map((t, i) => (
          <div className={`total-row ${t.type}`} key={i}>
            <span>{t.display_text || t.type}</span>
            <span>{fmt(t.amount, currency)}</span>
          </div>
        ))}
      </div>

      {(session.messages || []).map((msg, i) => (
        <div className={`msg-note ${msg.severity}`} key={i}>
          {msg.severity === "unrecoverable" ? "⛔" : "⚠️"} {msg.content}
        </div>
      ))}

      {session.payment?.instruments?.length > 0 && (
        <div className="pay-note">
          🔐 AP2 PaymentMandate signed · {session.payment.instruments[0].handler_id} ·
          Ed25519 consent bound to total
        </div>
      )}
    </div>
  );
}

function OrderCard({ order }) {
  const currency = order.currency || "EUR";
  const events = order.fulfillment?.events || [];
  const types = events.map((e) => e.type);
  const steps = [
    ["created", "Order placed"],
    ["shipped", "Shipped"],
    ["delivered", "Delivered"],
  ];
  return (
    <div className="card order-card">
      <div className="card-head">
        <span className="kicker">dev.ucp.shopping.order</span>
        <h3>
          Order {order.label}{" "}
          <span className={`status ${order.fully_delivered ? "ok" : "neutral"}`}>
            {order.latest_status}
          </span>
        </h3>
        <code className="sid">{order.id}</code>
      </div>

      <div className="timeline">
        {steps.map(([key, label]) => {
          const ev = events.find((e) => e.type === key);
          const reached = types.includes(key);
          return (
            <div className={`tl-step ${reached ? "reached" : ""}`} key={key}>
              <span className="tl-dot" />
              <div className="tl-body">
                <div className="tl-label">{label}</div>
                {ev?.tracking_number && (
                  <a className="tl-track" href={ev.tracking_url} target="_blank" rel="noreferrer">
                    {ev.tracking_number}
                  </a>
                )}
                {ev?.occurred_at && <div className="tl-time">{ev.occurred_at}</div>}
              </div>
            </div>
          );
        })}
      </div>

      <div className="totals">
        <div className="total-row total">
          <span>Total charged</span>
          <span>{fmt(order.totals?.[0]?.amount, currency)}</span>
        </div>
      </div>

      {(order.adjustments || []).map((a) => (
        <div className="msg-note recoverable" key={a.id}>
          ↩️ {a.type} · {a.status}
          {a.amount ? ` · ${fmt(a.amount, currency)}` : ""} — {a.description}
        </div>
      ))}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="empty">
      <div className="empty-mark">⛰</div>
      <p>
        The live <strong>UCP commerce state</strong> shows up here as the agent works —
        discovered products, your checkout session with authoritative totals, the signed
        AP2 payment, and order tracking.
      </p>
    </div>
  );
}

// Tiny markdown: bold, italics, tables, line breaks, links.
function md(src) {
  const esc = (s) =>
    s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  let t = esc(src);
  // tables
  t = t.replace(/((?:^\|.*\|\s*\n?)+)/gm, (block) => {
    const rows = block.trim().split("\n").map((r) => r.trim());
    const cells = rows.map((r) => r.slice(1, -1).split("|").map((c) => c.trim()));
    const body = cells.filter((r) => !r.every((c) => /^-+$/.test(c)));
    const [head, ...rest] = body;
    if (!head) return block;
    const th = head.map((c) => `<th>${c}</th>`).join("");
    const trs = rest
      .map((r) => "<tr>" + r.map((c) => `<td>${c}</td>`).join("") + "</tr>")
      .join("");
    return `<table><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table>`;
  });
  t = t
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, "<code>$1</code>")
    .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
    .replace(/\n/g, "<br/>");
  return t;
}
