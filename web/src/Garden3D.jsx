import { useEffect, useRef, useState } from "react";

// Kebun 3D (three.js) yang sama dengan versi Streamlit, dimuat dalam iframe.
// Kode kebunnya bicara lewat protokol komponen Streamlit; di sini kita meniru sisi Streamlit-nya.
export default function Garden3D({ tiles, layout, selected = null, focus = null, inset, bar = true, labels = "auto", time = null,
  full = false, onEvent, style, className }) {
  const frame = useRef(null);
  const ready = useRef(false);
  const handler = useRef(onEvent);
  const args = { tiles, layout, selected, focus, inset, bar, labels, time };
  const argsRef = useRef(args);
  const [height, setHeight] = useState(560);
  handler.current = onEvent;
  argsRef.current = args;

  const post = () => frame.current?.contentWindow?.postMessage({ type: "streamlit:render", args: argsRef.current }, "*");

  useEffect(() => {
    const listen = (ev) => {
      if (ev.source !== frame.current?.contentWindow || !ev.data?.isStreamlitMessage) return;
      const { type } = ev.data;
      if (type === "streamlit:componentReady") { ready.current = true; post(); }
      else if (type === "streamlit:setFrameHeight" && !full) setHeight(ev.data.height);
      else if (type === "streamlit:setComponentValue") handler.current?.(ev.data.value);
    };
    window.addEventListener("message", listen);
    return () => window.removeEventListener("message", listen);
  }, [full]);

  const key = JSON.stringify(args);
  useEffect(() => { if (ready.current && tiles && layout) post(); }, [key]);

  return (
    <iframe ref={frame} title="Kebun 3D" src={`/kebun3d/index.html${full ? "?full" : ""}`} className={className}
      style={full ? style : { width: "100%", height, border: 0, display: "block", ...style }} />
  );
}
