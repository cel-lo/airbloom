import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown } from "lucide-react";

// Pengganti <select>: tombol seperti isian + daftar kaca dengan ikon, keterangan, dan tanda centang.
// options: [{ value, label, icon?: Komponen lucide, hint?, color? }]. Bisa dipakai dengan papan ketik.
export default function Select({ value, onChange, options, placeholder = "Pilih…", label, filled = false, className = "", style }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [pos, setPos] = useState(null);
  const btn = useRef(null);
  const list = useRef(null);
  const id = useId();
  const cur = options.find((o) => o.value === value);

  const place = () => {
    const r = btn.current.getBoundingClientRect();
    const h = Math.min(320, options.length * 52 + 12);
    const up = r.bottom + h + 12 > innerHeight && r.top - h - 12 > 0;
    setPos({ left: r.left, width: Math.max(r.width, 270), top: up ? r.top - h - 6 : r.bottom + 6, up });
  };
  const show = () => { place(); setActive(Math.max(0, options.findIndex((o) => o.value === value))); setOpen(true); };
  const choose = (o) => { onChange(o.value); setOpen(false); btn.current.focus(); };

  useLayoutEffect(() => { if (open) list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" }); }, [open]);
  useEffect(() => {
    if (!open) return;
    const away = (e) => !btn.current.contains(e.target) && !list.current?.contains(e.target) && setOpen(false);
    const scroll = (e) => !list.current?.contains(e.target) && setOpen(false);
    addEventListener("pointerdown", away); addEventListener("scroll", scroll, true); addEventListener("resize", place);
    return () => { removeEventListener("pointerdown", away); removeEventListener("scroll", scroll, true); removeEventListener("resize", place); };
  }, [open]);

  const key = (e) => {
    if (!open && ["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); return show(); }
    if (!open) return;
    if (e.key === "Escape" || e.key === "Tab") return setOpen(false);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = (active + (e.key === "ArrowDown" ? 1 : -1) + options.length) % options.length;
      setActive(n); list.current?.children[n]?.scrollIntoView({ block: "nearest" });
    }
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(options[active]); }
  };
  const Icon = cur?.icon;

  return (
    <>
      <button ref={btn} type="button" className={`pick${open ? " open" : ""}${filled ? " filled" : ""}${cur ? "" : " empty"} ${className}`} style={style}
        onClick={() => (open ? setOpen(false) : show())} onKeyDown={key} aria-haspopup="listbox" aria-expanded={open} aria-controls={id} aria-label={label}>
        {Icon ? <span className="pick-ic" style={cur.color ? { background: cur.color + "22", color: cur.color } : undefined}><Icon size={15} /></span>
          : cur?.color ? <i className="dotc" style={{ background: cur.color }} /> : null}
        <span className="pick-text">{cur ? cur.label : placeholder}</span>
        {filled && <span className="pick-ai" title="Diisi dari ceritamu">AI</span>}
        <ChevronDown size={16} className="pick-chev" />
      </button>
      {open && pos && createPortal(
        <div ref={list} id={id} role="listbox" className={`pick-list${pos.up ? " up" : ""}`} style={{ left: pos.left, top: pos.top, width: pos.width }}>
          {options.map((o, i) => {
            const I = o.icon, on = o.value === value;
            return (
              <div key={String(o.value)} role="option" aria-selected={on} className={`pick-opt${on ? " on" : ""}${i === active ? " act" : ""}`}
                onPointerEnter={() => setActive(i)} onClick={() => choose(o)}>
                <span className="pick-ic" style={o.color ? { background: o.color + "22", color: o.color } : undefined}>{I ? <I size={16} /> : <i className="dotc" style={{ background: o.color || "#9fb4a6" }} />}</span>
                <span className="pick-body"><b>{o.label}</b>{o.hint && <small>{o.hint}</small>}</span>
                {on && <Check size={16} className="pick-check" />}
              </div>
            );
          })}
        </div>, document.body)}
    </>
  );
}
