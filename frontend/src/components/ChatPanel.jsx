import { useEffect, useRef, useState } from "react";
import { askAssistant } from "../lib/api.js";

/**
 * Floating AI design-assistant chat. Talks to /api/assistant; when the
 * assistant returns a parameter set, onApply(mode, params) updates the
 * dashboard and kicks off a render.
 */
export default function ChatPanel({ mode, params, onApply, isLoading }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [needsToken, setNeedsToken] = useState(false);
  const [token, setToken] = useState(
    () => localStorage.getItem("qvg_chat_token") || ""
  );
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, busy, open]);

  const send = async () => {
    const text = input.trim();
    if (!text || busy) return;
    const history = [...messages, { role: "user", content: text }];
    setMessages(history);
    setInput("");
    setBusy(true);
    try {
      const res = await askAssistant(history, mode, params, token || undefined);
      setNeedsToken(false);
      setMessages((prev) => [...prev, { role: "assistant", content: res.reply }]);
      if (res.params && res.mode) {
        onApply(res.mode, res.params);
      }
    } catch (err) {
      if (err.status === 401) {
        setNeedsToken(true);
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: "Unesi pristupni token ispod pa pokušaj ponovo." },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: `Greška: ${err.message}` },
        ]);
      }
    } finally {
      setBusy(false);
    }
  };

  const saveToken = (value) => {
    setToken(value);
    localStorage.setItem("qvg_chat_token", value);
  };

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="absolute bottom-4 right-5 z-20 border border-[var(--accent)] bg-[var(--panel)] px-4 py-2 font-[family-name:var(--font-display)] text-[11px] font-bold uppercase tracking-[0.22em] text-[var(--accent)] shadow-[0_0_18px_rgba(69,184,255,0.2)] transition-all hover:bg-[var(--accent-deep)]/30"
      >
        AI asistent
      </button>
    );
  }

  return (
    <div className="absolute bottom-4 right-5 z-20 flex h-[440px] w-[360px] flex-col border border-[var(--line)] bg-[var(--panel)] shadow-[0_8px_40px_rgba(0,0,0,0.5)]">
      <div className="flex shrink-0 items-center justify-between border-b border-[var(--line)] px-4 py-2.5">
        <span className="font-[family-name:var(--font-display)] text-[11px] font-bold uppercase tracking-[0.22em] text-[var(--ink-bright)]">
          AI<span className="text-[var(--accent)]">‖</span>asistent
        </span>
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="px-2 text-[13px] text-[var(--ink-dim)] transition-colors hover:text-[var(--ink-bright)]"
        >
          ✕
        </button>
      </div>

      <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {messages.length === 0 && (
          <p className="text-[11px] leading-relaxed text-[var(--ink-dim)]">
            Opiši izmenu dizajna svojim rečima — npr. „daj više trbuha na
            napadnoj ivici" ili „prebaci na trokraku sa pitch 170". Asistent
            postavlja parametre i pokreće render.
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={`max-w-[90%] whitespace-pre-wrap px-3 py-2 text-[11.5px] leading-relaxed ${
              m.role === "user"
                ? "ml-auto border border-[var(--accent)]/40 bg-[var(--accent-deep)]/15 text-[var(--ink-bright)]"
                : "border border-[var(--line)] bg-[var(--panel-2)] text-[var(--ink)]"
            }`}
          >
            {m.content}
          </div>
        ))}
        {busy && (
          <p className="text-[11px] uppercase tracking-[0.15em] text-[var(--ink-dim)]">
            razmišljam…
          </p>
        )}
        {isLoading && !busy && (
          <p className="text-[11px] uppercase tracking-[0.15em] text-[var(--accent)]">
            render u toku…
          </p>
        )}
      </div>

      {needsToken && (
        <div className="shrink-0 border-t border-[var(--line)] px-4 py-2">
          <input
            type="password"
            value={token}
            onChange={(e) => saveToken(e.target.value)}
            placeholder="pristupni token"
            className="w-full border border-[var(--danger)]/50 bg-[var(--panel-2)] px-3 py-1.5 text-[11px] text-[var(--ink-bright)] outline-none"
          />
        </div>
      )}

      <div className="flex shrink-0 gap-2 border-t border-[var(--line)] px-4 py-3">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="npr. smanji pitch na 140…"
          disabled={busy}
          className="min-w-0 flex-1 border border-[var(--line)] bg-[var(--panel-2)] px-3 py-2 text-[12px] text-[var(--ink-bright)] outline-none transition-colors focus:border-[var(--line-bright)] disabled:opacity-50"
        />
        <button
          type="button"
          onClick={send}
          disabled={busy || !input.trim()}
          className="shrink-0 border border-[var(--accent)] bg-[var(--accent-deep)]/20 px-3 py-2 text-[11px] font-bold uppercase tracking-[0.15em] text-[var(--accent)] transition-all hover:bg-[var(--accent-deep)]/40 disabled:cursor-not-allowed disabled:opacity-40"
        >
          →
        </button>
      </div>
    </div>
  );
}
