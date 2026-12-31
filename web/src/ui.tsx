import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const PATHS = {
  check: "M20 6 9 17l-5-5",
  flag: "M5 21V4h13l-3 4 3 4H5",
  list: "M4 7h16M4 12h16M4 17h10",
  call: "M5 12h14M13 6l6 6-6 6",
  result: "M19 12H5M11 6l-6 6 6 6",
  shield: "M12 3l7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6z",
  memory: "M6 4h12v16l-6-4-6 4z",
  alert: "M12 8v5M12 17h.01M12 3l10 18H2z",
  message: "M4 5h16v11H9l-5 4z",
};

export function Icon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

/** Model output is untrusted: no raw HTML, no images and no clickable links, so nothing
 *  it writes can run or load anything. */
export function Markdown({ text }: { text: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ children, href }) => <span className="deadlink">{children} ({href})</span>,
          img: ({ alt, src }) => <span className="deadlink">[image {alt}: {String(src)}]</span>,
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}

export function Progress({ value, max }: { value: number; max: number }) {
  return (
    <span className="bar" role="progressbar" aria-label="Challenges captured" aria-valuenow={value} aria-valuemin={0} aria-valuemax={max}>
      <i style={{ width: `${max ? (100 * value) / max : 0}%` }} />
    </span>
  );
}
