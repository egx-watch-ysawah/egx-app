// A lazily loaded chunk can fail to arrive: a deploy deletes the chunk names an older cached app.js still asks for,
// or the connection drops mid-load. React drops the whole route when that happens, so every lazy piece sits inside
// this guard: the failed area says so in its own place and offers a retry that clears the stale caches first.
import React from 'react';
// Two different faults land in this guard and they need different words: a chunk that never arrived (a reload can fix
// it) and a render that threw (a reload cannot). SCTS's الخلاصة tab threw and the reader was told the download had
// failed and offered a retry, which is an instruction that could not work. The error text is the only thing that tells
// them apart, so the guard reads it and says which one happened.
const LOAD_FAIL = /Loading chunk|dynamically imported module|Importing a module script failed|ChunkLoadError|error loading dynamically imported module/i;
export class LazyGuard extends React.Component<any, { failed: boolean; loadFailed: boolean }> {
  state = { failed: false, loadFailed: false };
  static getDerivedStateFromError(err: any) {
    const m = String((err && (err.message || err.name)) || err || '');
    return { failed: true, loadFailed: LOAD_FAIL.test(m) };
  }
  retry = () => {
    const reload = () => { try { location.reload(); } catch (e) {} };
    try {
      const c: any = (window as any).caches;
      if (c && c.keys) { c.keys().then((ks: string[]) => Promise.all(ks.map(k => c.delete(k)))).then(reload).catch(reload); return; }
    } catch (e) {}
    reload();
  };
  render() {
    if (this.state.failed) return this.state.loadFailed
      ? <div className="gd-sum" role="alert" data-lazyfail="1">
          <p>الجزء ده من الصفحة ما نزلش.</p>
          <button type="button" className="btn" onClick={this.retry}>حمّل تاني</button>
        </div>
      : <div className="gd-sum" role="alert" data-renderfail="1">
          <p>الجزء ده وقع وهو بيتعرض، مش وهو بينزل. إعادة التحميل مش هتصلحه، وبنصلحه من عندنا.</p>
        </div>;
    return this.props.children;
  }
}
