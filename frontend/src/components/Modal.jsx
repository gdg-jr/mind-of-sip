import { useEffect } from 'react';

// The shared frame of the pop-up windows: a dark layer over the page and a centred card with a title and a red cross (X) button that closes it (V78; it was a text 'Close' button; the accessible name is still 'Close').
// Clicking the dark layer or pressing Escape closes it (as on the old classic page (retired in V69)). 'id' keeps the ids the shared CSS expects
// lockBackdrop (V91.3): a click on the dark layer does NOT close the window; used by the notices that must be answered (saved, unsaved changes, import differs).
// (#holmodal, #guidemodal, #projmodal in styles.css).
export default function Modal({ id, label, title, titleId, maxWidth, maxHeight, onClose, lockBackdrop, children }) {
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div id={id} style={{ display: 'flex' }} onClick={(e) => { if (e.target === e.currentTarget && !lockBackdrop) onClose(); }}>
      {/* 'modalcard' + the --mh variable: the height limit is the smaller of this window's own limit and the room left between the
          browser's top and bottom bars (see --bar-gap in styles.css). Edge on a phone floats its bars OVER the page, so a plain 90vh put the
          title and Close button behind the address bar and the end of the window behind the bottom bar. */}
      <div className="card modalcard" role="dialog" aria-label={label}
        style={{ background: 'var(--surface)', boxShadow: '0 10px 30px rgba(0,0,0,.35)', maxWidth, width: 'calc(100% - 24px)', '--mh': maxHeight || '90vh', overflow: 'auto', margin: 0 }}>
        <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'baseline', marginTop: 0 }}>
          <h2 style={{ margin: 0 }} id={titleId}>{title}</h2>
          <button className="xclose" aria-label="Close" title="Close" onClick={onClose}>✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}
